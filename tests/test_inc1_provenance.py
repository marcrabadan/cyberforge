"""Increment 1, slice 10: per-attribute-group provenance through change sets, diffs and exports (AC-1.24)."""
import json
import unittest
import uuid

from cyberforge.model import entities as E
from cyberforge.model import provenance as P
from cyberforge.model import store as M

import test_inc1_changes as C
from test_inc1_changes import OWNER, asset

CMDB, SCANNER = "cmdb/prod", "scanner/eu1"


def imported(i, **attrs):
    return {"op": "put", "via": CMDB, "entity": {"kind": "asset", "id": i, "attrs": {"type": "server", "hostname": i, "zone": "dc1",
                                                                                     "criticality": 3, **attrs}}}


def update(i, via=None, **attrs):
    return {"op": "update", "kind": "asset", "id": i, "attrs": attrs, **({"via": via} if via else {})}


class Groups(unittest.TestCase):
    def test_every_asset_attribute_is_in_exactly_one_group(self):
        from cyberforge import core
        names = [a for g in P.ASSET_GROUPS.values() for a in g]
        self.assertEqual(sorted(names), sorted(set(names)))
        self.assertEqual(set(names), set(core.ASSET_FIELDS) - {"asset_id"})

    def test_via_must_name_an_adapter(self):
        for bad in ("", "cmdb", "a/b/c", "../x", 7, "x" * 101 + "/y"):
            with self.assertRaises(E.ValidationFailed, msg=bad):
                P.validate_via([{"op": "put", "via": bad, "entity": {}}])
        P.validate_via([{"op": "put", "via": "cmdb/prod-1", "entity": {}}, {"op": "remove", "kind": "asset", "id": "a"}])


@unittest.skipUnless(OWNER, "PostgreSQL service not configured")
class Provenance(unittest.TestCase):
    """Two adapters and a user write one asset; each attribute group keeps who last set it."""
    setUpClass = classmethod(C.ChangesApi.setUpClass.__func__)
    tearDownClass = classmethod(C.ChangesApi.tearDownClass.__func__)
    setUp = C.ChangesApi.setUp
    call = C.ChangesApi.call

    def seed_two_adapters(self):
        svc = self.v2.service()
        head = svc.models.head(self.ws)
        r1 = svc.models.commit(self.ws, [imported("web", owner="team-a")], author="svc-cmdb", expected_head=head)["revision"]
        r2 = svc.models.commit(self.ws, [update("web", SCANNER, software="nginx", software_version="1.27", os="linux")],
                               author="svc-scanner", expected_head=r1)["revision"]
        r3 = svc.models.commit(self.ws, [update("web", criticality=5)], author="ann", expected_head=r2)["revision"]
        return svc, r1, r2, r3

    def test_ac_1_24_two_adapters_and_a_user_keep_their_groups(self):
        svc, r1, r2, r3 = self.seed_two_adapters()
        p = svc.models.provenance(self.ws, r3)["asset:web"]
        self.assertEqual({g: (s["author"], s["via"]) for g, s in p.items()},
                         {"identity": ("svc-cmdb", CMDB), "placement": ("svc-cmdb", CMDB),
                          "platform": ("svc-scanner", SCANNER), "software": ("svc-scanner", SCANNER), "ownership": ("ann", None)})
        self.assertEqual(p["software"]["revision"], r2)
        self.assertEqual(p["ownership"]["revision"], r3)
        self.assertEqual(p["ownership"]["change_set"], svc.models.revision(self.ws, r3)["change_set"])
        self.assertNotIn("network", p)   # nobody set an address: no one claims it
        # History is not rewritten: at r1 the CMDB holds every group it set, including ownership.
        self.assertEqual({g: s["author"] for g, s in svc.models.provenance(self.ws, r1)["asset:web"].items()},
                         {"identity": "svc-cmdb", "placement": "svc-cmdb", "ownership": "svc-cmdb"})
        # Entities seeded without an adapter are the seeding actor's.
        base = svc.models.revision(self.ws, self.base)
        self.assertEqual(svc.models.provenance(self.ws, r3)["asset:app"]["identity"],
                         {"author": "ann", "via": None, "change_set": base["change_set"], "revision": self.base, "at": base["created_at"]})

    def test_ac_1_24_through_a_change_set_diff_and_export(self):
        svc, r1, r2, r3 = self.seed_two_adapters()
        r = self.call("POST", "/changes", "ed", {"ops": [update("web", zone="dc2"), update("db", owner="team-db")]})
        self.assertEqual(r.status_code, 201, r.text)
        ch = r.json()
        cand = ch["candidate_revision"]
        p = svc.models.provenance(self.ws, cand)
        self.assertEqual((p["asset:web"]["placement"]["author"], p["asset:web"]["placement"]["via"]), ("ed", None))
        self.assertEqual(p["asset:web"]["software"]["via"], SCANNER)   # untouched groups keep their adapter
        self.assertEqual(p["asset:web"]["ownership"]["author"], "ann")
        self.assertEqual(p["asset:db"]["ownership"]["author"], "ed")
        # The base is not affected by the change branch.
        self.assertEqual(svc.models.provenance(self.ws, r3)["asset:web"]["placement"]["author"], "svc-cmdb")

        d = self.call("GET", "/diff?base=" + r3 + "&candidate=" + cand, "vic")
        self.assertEqual(d.status_code, 200, d.text)
        d = d.json()
        self.assertEqual(d["changed"], ["asset:db", "asset:web"])
        self.assertEqual(sorted(d["groups"]["asset:web"]), ["placement"])
        g = d["groups"]["asset:web"]["placement"]
        self.assertEqual(g["attrs"], {"zone": ["dc1", "dc2"]})
        self.assertEqual((g["before"]["author"], g["before"]["via"], g["after"]["author"]), ("svc-cmdb", CMDB, "ed"))
        self.assertEqual(g["after"]["revision"], cand)

        before = self.admin.execute("SELECT count(*) FROM twin.audit WHERE workspace=%s AND action='model.export:ok'", (self.ws,)).fetchone()[0]
        x1 = self.call("GET", "/revisions/" + cand + "/export", "vic")
        x2 = self.call("GET", "/revisions/" + cand + "/export", "vic")
        self.assertEqual(x1.status_code, 200, x1.text)
        self.assertEqual(x1.content, x2.content)
        doc = x1.json()
        self.assertEqual((doc["schema"], doc["revision"]), ("cyberforge/model-export/v1", cand))
        web = next(e for e in doc["entities"] if e["kind"] == "asset" and e["id"] == "web")
        self.assertEqual(web["attrs"]["software"], "nginx")
        self.assertEqual(web["attribute_provenance"], p["asset:web"])
        self.assertEqual(self.admin.execute("SELECT count(*) FROM twin.audit WHERE workspace=%s AND action='model.export:ok' AND actor='vic'",
                                            (self.ws,)).fetchone()[0], before + 2)
        # The export round-trips as content: re-importing its entities yields the same manifest.
        w2 = "ws" + uuid.uuid4().hex[:10]
        M.create_workspace(OWNER, w2, "t1")
        ops = [{"op": "put", "entity": {k: e[k] for k in ("kind", "id", "attrs", "provenance")}} for e in doc["entities"]]
        self.assertEqual(svc.models.commit(w2, ops, author="ann", expected_head=None)["manifest_id"], doc["manifest_id"])

    def test_several_adapters_in_one_change_set_keep_their_own_groups(self):
        # Review follow-up: the adapter is resolved per group from the operation that changed it, not per entity.
        svc, r1, r2, r3 = self.seed_two_adapters()
        r4 = svc.models.commit(self.ws, [update("web", CMDB, zone="dc9"), update("web", SCANNER, software="caddy"),
                                         update("web", owner="team-z")], author="svc-sync", expected_head=r3)["revision"]
        p = svc.models.provenance(self.ws, r4)["asset:web"]
        self.assertEqual({g: (p[g]["author"], p[g]["via"]) for g in ("placement", "software", "ownership")},
                         {"placement": ("svc-sync", CMDB), "software": ("svc-sync", SCANNER), "ownership": ("svc-sync", None)})
        self.assertEqual((p["identity"]["via"], p["platform"]["via"]), (CMDB, SCANNER))   # untouched groups keep theirs
        # A later operation in the same change set that rewrites a group takes it over.
        r5 = svc.models.commit(self.ws, [update("web", CMDB, zone="dc1"), update("web", SCANNER, zone="dc2")],
                               author="svc-sync", expected_head=r4)["revision"]
        self.assertEqual(svc.models.provenance(self.ws, r5)["asset:web"]["placement"]["via"], SCANNER)

    def test_provenance_cannot_be_forged_by_an_operation(self):
        svc, r1, r2, r3 = self.seed_two_adapters()
        forged = {"op": "update", "kind": "asset", "id": "web", "via": CMDB, "attrs": {"owner": "team-x"},
                  "provenance": {"groups": {"ownership": {"author": "svc-cmdb"}}}, "author": "svc-cmdb"}
        r4 = svc.models.commit(self.ws, [forged], author="mallory-in-t1", expected_head=r3)["revision"]
        s = svc.models.provenance(self.ws, r4)["asset:web"]["ownership"]
        self.assertEqual((s["author"], s["via"]), ("mallory-in-t1", CMDB))   # the label is the op's, the author never is
        r = self.call("POST", "/changes", "ed", {"ops": [update("web", "not an adapter", zone="dc3")]})
        self.assertEqual(r.status_code, 422, r.text)
        self.assertEqual(r.json()["detail"]["errors"][0]["entity"], "op[0]")
        self.assertEqual(svc.models.head(self.ws), r4)

    def test_equal_content_shares_a_manifest_while_provenance_follows_history(self):
        svc, r1, r2, r3 = self.seed_two_adapters()
        r4 = svc.models.commit(self.ws, [update("web", hostname="web-old")], author="ed", expected_head=r3)
        r5 = svc.models.commit(self.ws, [update("web", hostname="web")], author="vic", expected_head=r4["revision"])
        self.assertEqual(r5["manifest_id"], svc.models.revision(self.ws, r3)["manifest_id"])
        self.assertEqual(svc.models.provenance(self.ws, r5["revision"])["asset:web"]["identity"]["author"], "vic")
        d = svc.models.diff(self.ws, r3, r5["revision"], groups=True)
        self.assertEqual((d["changed"], sorted(d["groups"]["asset:web"])), ([], ["identity"]))
        self.assertEqual(d["groups"]["asset:web"]["identity"]["attrs"], {})
        # Removing an entity drops its provenance; adding it again starts from the new writer.
        r6 = svc.models.commit(self.ws, [{"op": "remove", "kind": "asset", "id": "web"}], author="ann", expected_head=r5["revision"])
        self.assertNotIn("asset:web", svc.models.provenance(self.ws, r6["revision"]))
        r7 = svc.models.commit(self.ws, [asset("web")], author="ed", expected_head=r6["revision"])
        self.assertEqual({s["author"] for s in svc.models.provenance(self.ws, r7["revision"])["asset:web"].values()}, {"ed"})

    def test_relationships_and_invariants_have_a_definition_group(self):
        svc = self.v2.service()
        p = svc.models.provenance(self.ws, self.base)
        rel = E.key("relationship", E.relationship_id("app", "h1", "runs_on"))
        self.assertEqual(sorted(p[rel]), ["definition"])
        self.assertEqual(p[rel]["definition"]["author"], "ann")
        self.assertNotIn(E.key("relationship", E.relationship_id("app", "db", "depends_on")), {k for k, v in p.items() if v})


if __name__ == "__main__":
    unittest.main()
