"""Increment 1, slice 4: legacy project migration, source identity and import completeness on the versioned
model (AC-1.4, AC-1.5, AC-1.50, AC-1.51)."""
import copy
import json
import re
import unittest
import uuid
from datetime import date, timedelta
from pathlib import Path

from cyberforge import core, iac
from cyberforge.model import entities as E
from cyberforge.model import inventory as I
from cyberforge.model import legacy as L
from cyberforge.model import store as M
from tests.test_reference_f1 import graphs

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "cyberforge" / "static" / "samples"
CATALOG = json.loads((SAMPLES / "catalog.json").read_text())
FIX = json.loads((ROOT / "tests" / "fixtures" / "phase3_1" / "inventory_cases.json").read_text())
OWNER, APP, PASSWORD = M.default_dsns()


def dated(text):
    return re.sub(r"\{\{days_ago:(\d+)\}\}", lambda m: (date.today() - timedelta(days=int(m.group(1)))).isoformat(), text)


def example(entry):
    s = json.loads((SAMPLES / entry["file"]).read_text())
    assets, errors = core.assets_csv(dated(s["assets_csv"]))
    rels, rel_errors = core.relations_csv(s["relationships_csv"], assets)
    assert not errors and not rel_errors, (entry["file"], errors[:2], rel_errors[:2])
    return assets, rels


def reference_graph(rules):
    """A reference graph from the F1 suite as legacy records (one redundancy group per clause of width 2)."""
    ids = sorted(rules)
    assets = [{"asset_id": i, "type": "server", "hostname": i, "zone": "demo", "criticality": 1} for i in ids]
    rels = []
    for node, clauses in rules.items():
        for n, clause in enumerate(clauses):
            group = "g" + str(n) if len(clause) > 1 else ""
            rels += [core.relation(node, t, "depends_on", group) for t in clause]
    return [core.validate_asset(a) for a in assets], core.normalize_relations(rels, {a["asset_id"] for a in assets})


class Equivalence(unittest.TestCase):
    def test_ac_1_5_ten_examples_zero_mismatches_over_all_single_failures(self):
        failures = 0
        for entry in CATALOG["examples"]:
            assets, rels = example(entry)
            self.assertEqual(L.equivalence(assets, rels, L.entities_from_legacy(assets, rels)), [], entry["file"])
            failures += len(assets)
        self.assertEqual(len(CATALOG["examples"]), 10)
        self.assertGreater(failures, 150)

    def test_ac_1_5_reference_graphs_zero_mismatches(self):
        n = 0
        for rules, _, _ in graphs():
            assets, rels = reference_graph(rules)
            self.assertEqual(L.equivalence(assets, rels, L.entities_from_legacy(assets, rels)), [])
            n += 1
        self.assertEqual(n, 48)

    def test_equivalence_detects_a_difference(self):
        assets, rels = example(CATALOG["examples"][2])
        migrated = L.entities_from_legacy(assets, rels)
        victim = next(k for k, e in migrated.items() if e["kind"] == "relationship" and not e["attrs"].get("group")
                      and e["id"].split("|")[2] in core.PROPAGATING)
        del migrated[victim]
        self.assertNotEqual(L.equivalence(assets, rels, migrated), [])


class Identity(unittest.TestCase):
    """AC-1.50 on model entities, with the hand-written expectations of the Phase 3.1 fixture."""
    def setUp(self):
        self.model, self.review = {}, []
        self.apply(I.observe(self.model, FIX["identity"]["records"])[0])
        _, self.review, self.collisions = I.observe({}, FIX["identity"]["records"])
        self.exp = FIX["identity"]["expect"]

    def apply(self, ops):
        self.model = M.apply(self.model, ops)
        E.validate(self.model)

    def test_identical_names_stay_distinct_and_reimport_changes_nothing(self):
        assets = [e for e in self.model.values() if e["kind"] == "asset"]
        self.assertEqual(len(assets), self.exp["asset_count"])
        self.assertEqual(self.collisions, self.exp["name_collisions"])
        self.assertEqual([r["reason"] for r in self.review], self.exp["review_reasons"])
        ops, _, _ = I.observe(self.model, FIX["identity"]["records"])
        self.assertEqual(ops, [])

    def test_an_older_observation_never_rewrites_history(self):
        rec = dict(FIX["identity"]["records"][0])
        key = E.key("asset", I.source_asset_id(rec["system"], rec["instance"], rec["native_id"]))
        ops, review, _ = I.observe(self.model, [dict(rec, name="new", t=5)])
        self.apply(ops)
        ops, review, _ = I.observe(self.model, [dict(rec, t=0)], review=review)
        self.assertEqual(ops, [])
        self.assertEqual(review[-1]["reason"], "stale-observation")
        self.assertEqual(I.at(self.model[key], 7)["name"], "new")
        self.assertEqual(self.model[key]["attrs"]["hostname"], "new")
        again, _, _ = I.observe(self.model, [dict(rec, name="new", t=5)])
        self.assertEqual(again, [])

    def test_rename_and_replacement_keep_identity_and_history(self):
        lc, exp = FIX["identity"]["lifecycle"], FIX["identity"]["lifecycle"]["expect"]
        aid = I.source_asset_id(*lc["subject"])
        key = E.key("asset", aid)
        self.apply(I.link(self.model, aid, lc["link"]["interface"], lc["link"]["peer"], lc["link"]["t"]))
        self.apply(I.attach_evidence(self.model, aid, lc["evidence"]["t"], lc["evidence"]["what"]))
        rec = dict(FIX["identity"]["records"][0])
        ops, review, _ = I.observe(self.model, [dict(rec, name=lc["rename"]["name"], t=lc["rename"]["t"])], review=self.review)
        self.apply(ops)
        self.assertIn(key, self.model)
        ops, review, _ = I.observe(self.model, [dict(rec, name=lc["rename"]["name"], serial=lc["serial_observed_without_operation"]["serial"],
                                                     t=lc["serial_observed_without_operation"]["t"])], review=review)
        self.apply(ops)
        self.assertEqual([r["reason"] for r in review], exp["review_after_serial_observation"])
        self.assertEqual(I.at(self.model[key], 7)["serial"], "SN-A1")
        bad = lc["incomplete_replacement"]
        ops, result, review = I.replace_hardware(self.model, aid, bad["serial"], bad["port_map"], bad["t"], review)
        self.assertEqual((ops, result), ([], {"accepted": False, "reason": exp["incomplete_replacement_reason"]}))
        ok = lc["replacement"]
        ops, result, review = I.replace_hardware(self.model, aid, ok["serial"], ok["port_map"], ok["t"], review)
        self.assertTrue(result["accepted"])
        self.apply(ops)
        for t in (4, 7, 9):
            snap, want = I.at(self.model[key], t), exp["at_" + str(t)]
            self.assertEqual((snap["name"], snap["serial"], snap["interfaces"], snap["links"]),
                             (want["name"], want["serial"], want["interfaces"], want["links"]), t)
            self.assertEqual(snap["asset_id"], aid)
        self.assertEqual(self.model[key]["provenance"]["evidence"][0]["serial"], exp["evidence_serial"])
        self.assertEqual([r["reason"] for r in review], ["no-native-identity"])


def scoped(existing):
    return {E.key("asset", i): E.normalize({"kind": "asset", "id": i, "attrs": {"type": "server", "hostname": i, "zone": s, "criticality": 3},
                                            "provenance": {"scope": s}}) for i, s in existing.items()}


class Completeness(unittest.TestCase):
    """AC-1.51: batches I1 – I6 of the Phase 3.1 fixture on model entities."""
    def test_batches(self):
        model = scoped(FIX["imports"]["existing"])
        for b in FIX["imports"]["batches"]:
            with self.subTest(batch=b["id"], why=b["why"]):
                got = I.plan_batch(model, b)
                want = b["expect"]
                self.assertEqual(got["completeness"], want["completeness"])
                self.assertEqual([{k: p[k] for k in ("id", "rule", "batch")} for p in got["proposed_deletions"]], want["proposed_deletions"])
                self.assertTrue(all(p["op"] == "delete_entity" and p["needs_approval"] for p in got["proposed_deletions"]))
                self.assertEqual(got["unobserved"], want["unobserved"])
                self.assertEqual(got["warnings"], want["warnings"])
                # The import's own operations never remove anything.
                self.assertTrue(all(op["op"] == "update" for op in got["ops"]))

    def test_repeated_partial_batches_never_accumulate_into_a_deletion(self):
        model = scoped(FIX["imports"]["existing"])
        partial = next(b for b in FIX["imports"]["batches"] if b["id"] == "I1")
        for _ in range(5):
            got = I.plan_batch(model, partial)
            self.assertEqual(got["proposed_deletions"], [])
            model = M.apply(model, got["ops"])
        self.assertEqual(len(model), 4)
        self.assertEqual({e["id"]: e["provenance"]["observation"] for e in model.values() if "observation" in e["provenance"]},
                         {"R3": "unobserved", "R4": "unobserved"})
        self.assertEqual(I.plan_batch(model, partial)["ops"], [])

    def test_tombstone_bound_to_source_and_scope(self):
        model = scoped(FIX["imports"]["existing"])
        batch = next(b for b in FIX["imports"]["batches"] if b["id"] == "I4")
        for tombstone, authority in [({"id": "R4", "scope": "madrid", "source_instance": "synthetic-inventory"}, ["bilbao"]),
                                     ({"id": "R4", "scope": "bilbao", "source_instance": "other"}, ["bilbao"]),
                                     (batch["tombstones"][0], ["madrid"]), ("R4", ["bilbao"])]:
            got = I.plan_batch(model, dict(batch, tombstones=[tombstone], authority_scope=authority))
            self.assertEqual(got["proposed_deletions"], [])

    def test_approval_turns_a_proposal_into_a_removal(self):
        model = scoped(FIX["imports"]["existing"])
        got = I.plan_batch(model, next(b for b in FIX["imports"]["batches"] if b["id"] == "I3"))
        self.assertEqual(I.approve(got["proposed_deletions"], ["R2"]), [{"op": "remove", "kind": "asset", "id": "R2"}])
        with self.assertRaises(ValueError):
            I.approve(got["proposed_deletions"], ["R1"])


COMPOSE = (ROOT / "examples" / "iac" / "compose.yaml").read_text()


class ComposeReimport(unittest.TestCase):
    def setUp(self):
        self.first = iac.parse("compose", COMPOSE)
        plan = I.plan_iac({}, self.first, source="compose:shop", authoritative=True)
        self.model = M.apply({}, plan["ops"])
        E.validate(self.model)
        # The worker no longer declares depends_on: redis.
        self.second = iac.parse("compose", COMPOSE.replace("      - postgres\n      - redis\n", "      - postgres\n", 1))
        self.assertLess(len(self.second["relationships"]), len(self.first["relationships"]))

    def test_ac_1_4_authoritative_source_proposes_remove_requirement(self):
        plan = I.plan_iac(self.model, self.second, source="compose:shop", authoritative=True)
        self.assertEqual(plan["ops"], [])
        self.assertEqual(len(plan["proposals"]), 1)
        p = plan["proposals"][0]
        self.assertEqual((p["op"], p["authority"], p["needs_approval"]), ("remove_requirement", "compose:shop", True))
        removed = M.apply(self.model, I.approve(plan["proposals"], [p["id"]]))
        self.assertNotIn(E.key("relationship", p["id"]), removed)

    def test_ac_1_4_without_authority_only_a_warning(self):
        plan = I.plan_iac(self.model, self.second, source="compose:shop", authoritative=False)
        self.assertEqual(plan["proposals"], [])
        self.assertTrue(any("not authoritative" in w for w in plan["warnings"]))

    def test_two_sources_with_identical_names_stay_distinct(self):
        other = I.plan_iac(self.model, self.first, source="compose:site-b", authoritative=True)
        self.assertEqual(len([o for o in other["ops"] if o["entity"]["kind"] == "asset"]), len(self.first["assets"]))
        both = M.apply(self.model, other["ops"])
        E.validate(both)
        # Site A drops a requirement; site B still declares its own copy, which is not proposed for removal.
        plan = I.plan_iac(both, self.second, source="compose:shop", authoritative=True)
        self.assertEqual(len(plan["proposals"]), 1)
        self.assertEqual(I.plan_iac(both, self.first, source="compose:site-b", authoritative=True)["proposals"], [])

    def test_other_sources_requirements_are_untouched(self):
        a = I.iac_asset_id("compose:shop", self.first["assets"][0]["asset_id"])
        b = I.iac_asset_id("compose:shop", self.first["assets"][1]["asset_id"])
        manual = M.apply(self.model, [{"op": "put", "entity": {"kind": "relationship", "id": E.relationship_id(a, b, "connects_to"), "attrs": {}}}])
        plan = I.plan_iac(manual, self.second, source="compose:shop", authoritative=True)
        self.assertEqual(len(plan["proposals"]), 1)


@unittest.skipUnless(OWNER, "PostgreSQL service not configured")
class MigrationOnPostgres(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        M.migrate(OWNER, PASSWORD)
        cls.db = M.ModelStore(APP, pool_size=4)

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def ws(self):
        w = "mig-" + uuid.uuid4().hex[:10]
        M.create_workspace(OWNER, w, "t1")
        return w

    def project(self, entry):
        assets, rels = example(entry)
        later = copy.deepcopy(assets)
        later[0]["criticality"] = 5 if later[0]["criticality"] != 5 else 4
        return {"id": "p-" + entry["id"], "assets": assets, "relationships": rels, "snapshots": {
            "s1": {"created": "2026-01-01T00:00:00Z", "assets": assets, "relationships": rels},
            "s2": {"created": "2026-01-02T00:00:00Z", "assets": assets, "relationships": rels},          # identical to s1
            "s3": {"created": "2026-01-03T00:00:00Z", "assets": later, "relationships": rels},
        }}

    def test_ac_1_5_snapshots_become_a_linear_chain_sharing_manifests(self):
        entry = CATALOG["examples"][2]
        w, p = self.ws(), self.project(entry)
        out = L.migrate_project(self.db, w, p)
        s = out["snapshots"]
        self.assertEqual(s["s1"], s["s2"])                       # identical content: no new revision
        self.assertNotEqual(s["s2"], s["s3"])
        self.assertEqual(len(out["revisions"]), 3)               # s1, s3, current (back to s1's content)
        self.assertEqual(self.db.ancestry(w, out["current"]), [out["current"], s["s3"], s["s1"]])
        m1, m3, mc = (self.db.revision(w, s["s1"])["manifest_id"], self.db.revision(w, s["s3"])["manifest_id"],
                      self.db.revision(w, out["current"])["manifest_id"])
        self.assertEqual(m1, mc)
        self.assertNotEqual(m1, m3)
        assets, rels = example(entry)
        self.assertEqual(L.equivalence(assets, rels, self.db.read(w, out["current"])), [])
        # Re-running the migration replays: no new revision.
        again = L.migrate_project(self.db, w, p)
        self.assertEqual(again["revisions"], [])
        self.assertEqual(again["current"], out["current"])
        self.assertEqual(again["snapshots"], s)
        self.assertIsNone(self.db.verify_chain(w, out["current"]))
        # A branch that already holds other content is not overwritten.
        with self.assertRaises(M.HeadMoved):
            L.migrate_project(self.db, w, dict(p, id="another-project"))

    def test_ac_1_50_reimport_on_the_store_creates_no_revision(self):
        w = self.ws()
        ops, _, _ = I.observe({}, FIX["identity"]["records"])
        r1 = self.db.commit(w, ops, author="netbox-sync", expected_head=None)
        again, _, _ = I.observe(self.db.read(w, r1["revision"]), FIX["identity"]["records"])
        self.assertEqual(again, [])
        self.assertEqual(self.db.head(w), r1["revision"])


if __name__ == "__main__":
    unittest.main()
