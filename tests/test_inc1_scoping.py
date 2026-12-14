"""Increment 1, slice 7: conservative scoping of network-scoped checks (AC-1.22)."""
import os
import unittest
from unittest.mock import patch

from cyberforge.model import entities as E
from cyberforge.twin import verdict as V
from cyberforge.validation import profiles, runner, scoping


def model(*items):
    out = {}
    for it in items:
        e = E.normalize(it)
        out[E.key(e["kind"], e["id"])] = e
    E.validate(out)
    return out


def asset(i, kind="server", **attrs):
    return {"kind": "asset", "id": i, "attrs": {"type": kind, "hostname": i, "zone": "z", "criticality": 3, **attrs}}


def rel(s, t, kind="depends_on"):
    return {"kind": "relationship", "id": E.relationship_id(s, t, kind), "attrs": {}}


BASE = [asset("h1", software="openssl", software_version="3.0.1"), asset("db", "database"), asset("fw", "firewall"),
        rel("h1", "db"), rel("h1", "fw", "connects_to")]


def with_(*changes, drop=()):
    items = {(i["kind"], i["id"]): i for i in BASE}
    for c in changes:
        items[(c["kind"], c["id"])] = c
    for d in drop:
        items.pop(d)
    return model(*items.values())


class AC_1_22(unittest.TestCase):
    def setUp(self):
        self.base = model(*BASE)

    def test_a_host_package_change_makes_network_checks_not_applicable_with_the_reason(self):
        cand = with_(asset("h1", software="openssl", software_version="3.0.15"))
        total, proof = scoping.network_scope(self.base, cand)
        self.assertEqual(total, 0)
        self.assertIn("asset:h1 (software_version)", proof)
        r = runner.validate(self.base, cand, "network-change", 1, allow_incomplete=True)
        check = r["checks"]["reachability.declared_flows"]
        self.assertEqual(check["verdict"], "NOT_APPLICABLE")
        self.assertIn("software_version", check["reason"])

    def test_any_network_relevant_change_makes_them_applicable(self):
        cases = {
            "firewall config": with_(asset("fw", "firewall", firmware_version="9.1")),
            "host zone": with_(asset("h1", zone="dmz", software="openssl", software_version="3.0.1")),
            "host address": with_(asset("h1", ip_address="10.0.0.5", software="openssl", software_version="3.0.1")),
            "host vlan": with_(asset("h1", vlan="20", software="openssl", software_version="3.0.1")),
            "new segment": with_(asset("seg", "network_segment")),
            "removed host": with_(drop=[("asset", "h1"), ("relationship", E.relationship_id("h1", "db", "depends_on")),
                                        ("relationship", E.relationship_id("h1", "fw", "connects_to"))]),
            "link": with_(rel("db", "fw", "connects_to")),
            "dependency on a network asset": with_(rel("db", "fw")),
        }
        for name, cand in cases.items():
            total, proof = scoping.network_scope(self.base, cand)
            self.assertGreater(total, 0, name)
            self.assertIsNone(proof, name)
            r = runner.validate(self.base, cand, "network-change", 1, allow_incomplete=True)
            self.assertEqual(r["checks"]["reachability.declared_flows"]["verdict"], "NOT_EVALUATED", name)
            self.assertEqual(r["aggregate"], "INCOMPLETE", name)

    def test_preflight_needs_no_engine_for_a_check_whose_scope_is_proven_empty(self):
        cand = with_(asset("h1", software="openssl", software_version="3.0.15"))
        r = runner.validate(self.base, cand, "network-change", 1)   # no allow_incomplete
        self.assertEqual(r["checks"]["reachability.declared_flows"]["verdict"], "NOT_APPLICABLE")
        self.assertEqual(r["envelope"]["missing"], [])
        with self.assertRaises(runner.ProfileNotRunnable) as e:
            runner.validate(self.base, with_(asset("fw", "firewall", firmware_version="9.1")), "network-change", 1)
        self.assertEqual([m["capability"] for m in e.exception.missing], ["reachability.declared_flows"])

    def test_without_a_baseline_the_check_applies(self):
        self.assertIsNone(scoping.network_scope(None, self.base)[1])

    def test_a_profile_whose_gating_checks_are_all_not_applicable_is_incomplete(self):
        cand = with_(asset("h1", software="openssl", software_version="3.0.15"))
        only_network = {("network-only", 1): [{"id": "reachability.declared_flows", "gating": True, "min_fidelity": "F2"},
                                              {"id": "spof.delta", "gating": False}]}
        with patch.dict(profiles.PROFILES, only_network):
            r = runner.validate(self.base, cand, "network-only", 1, allow_incomplete=True)
        self.assertEqual(r["checks"]["reachability.declared_flows"]["verdict"], "NOT_APPLICABLE")
        self.assertEqual((r["aggregate"], r["exit_code"]), ("INCOMPLETE", 3))
        plan = [{"id": "a", "gating": True, "questions": [{"id": "a", "total": 0, "scope_proof": "x"}]}]
        self.assertEqual(V.aggregate(plan, "COMPLETED", {"a": {"verdict": "NOT_APPLICABLE", "evaluated": 0, "total": 0, "scope_proof": "x"}}, set())["aggregate"],
                         "INCOMPLETE")


OWNER = os.environ.get("CYBERFORGE_DATABASE_URL")


@unittest.skipUnless(OWNER, "PostgreSQL service not configured")
class AC_1_22_Jobs(unittest.TestCase):
    def test_the_job_path_records_not_applicable_with_its_reason(self):
        import uuid
        from cyberforge.model import store as M
        from cyberforge.twin import authz
        from cyberforge.twin import store as T
        from cyberforge.validation import jobs
        owner, model_app, model_pw = M.default_dsns()
        _, twin_app, twin_pw = T.default_dsns()
        M.migrate(owner, model_pw); T.migrate(owner, twin_pw)
        admin, models, twin = T.owner_admin(owner), M.ModelStore(model_app), T.Twin(twin_app)
        try:
            ws = "sc" + uuid.uuid4().hex[:10]
            M.create_workspace(owner, ws, "t1"); authz.create_workspace(admin, ws, "t1"); authz.grant(admin, "ed", ws, "editor")
            ops = lambda items: [{"op": "put", "entity": i} for i in items]
            base = models.commit(ws, ops(BASE), author="ed", expected_head=None)["revision"]
            cand = models.commit(ws, ops([asset("h1", software="openssl", software_version="3.0.15")]), author="ed", expected_head=base)["revision"]
            run = jobs.submit(twin, models, ws, "ed", cand, baseline=base, profile_id="network-change")   # runnable: scope proven empty
            jobs.drain(twin, models, ws, "w")
            rep = jobs.report(twin, ws, run)
            self.assertEqual(rep["checks"]["reachability.declared_flows"]["verdict"], "NOT_APPLICABLE")
            self.assertIn("software_version", rep["checks"]["reachability.declared_flows"]["reason"])
        finally:
            models.close(); twin.close(); admin.close()


if __name__ == "__main__":
    unittest.main()
