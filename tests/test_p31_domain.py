"""Project Phase 3.1 diagnostics for DOM-01 (identity), DOM-02 (import completeness) and DOM-03
(installed versus active kernel). Fixtures 7, 8, 9 and 10 of the remediation brief.

Expected values come from tests/fixtures/phase3_1/inventory_cases.json (hand-written).
"""
from copy import deepcopy
import json
import unittest
from pathlib import Path

from diagnostics.phase3_1 import inventory as I

FIX = json.loads((Path(__file__).resolve().parent / "fixtures" / "phase3_1" / "inventory_cases.json").read_text())


class IdentityTest(unittest.TestCase):
    def setUp(self):
        self.reg = I.Registry()
        for r in FIX["identity"]["records"]:
            self.reg.observe(r, r["t"])
        self.exp = FIX["identity"]["expect"]

    def test_identical_names_from_different_sources_remain_distinct(self):  # fixture 8
        self.assertEqual(len(self.reg.assets), self.exp["asset_count"])
        self.assertEqual(self.reg.name_collisions(), self.exp["name_collisions"])
        self.assertEqual([r["reason"] for r in self.reg.review], self.exp["review_reasons"])
        before = {k: vars(v).copy() for k, v in self.reg.assets.items()}
        for r in FIX["identity"]["records"]:
            self.reg.observe(r, r["t"])
        self.assertEqual(len(self.reg.assets), self.exp["asset_count"])
        self.assertEqual({k: vars(v) for k, v in self.reg.assets.items()}, before)

    def test_rename_and_hardware_replacement_preserve_identity_and_history(self):  # fixture 9
        lc, exp = FIX["identity"]["lifecycle"], FIX["identity"]["lifecycle"]["expect"]
        aid = self.reg.index[tuple(lc["subject"])]
        self.reg.link(aid, lc["link"]["interface"], lc["link"]["peer"], lc["link"]["t"])
        self.reg.attach_evidence(aid, lc["evidence"]["t"], lc["evidence"]["what"])
        rec = dict(FIX["identity"]["records"][0])
        self.reg.observe(dict(rec, name=lc["rename"]["name"]), lc["rename"]["t"])
        self.assertEqual(self.reg.index[tuple(lc["subject"])], aid)
        self.reg.observe(dict(rec, name=lc["rename"]["name"], serial=lc["serial_observed_without_operation"]["serial"]),
                         lc["serial_observed_without_operation"]["t"])
        self.assertEqual([r["reason"] for r in self.reg.review], exp["review_after_serial_observation"])
        self.assertEqual(self.reg.at(aid, 7)["serial"], "SN-A1")         # not applied automatically
        bad = lc["incomplete_replacement"]
        self.assertEqual(self.reg.replace_hardware(aid, bad["serial"], bad["port_map"], bad["t"]),
                         {"accepted": False, "reason": exp["incomplete_replacement_reason"]})
        self.assertEqual(self.reg.at(aid, 9)["serial"], "SN-A1")         # rejected op changed nothing
        ok = lc["replacement"]
        self.assertTrue(self.reg.replace_hardware(aid, ok["serial"], ok["port_map"], ok["t"])["accepted"])
        for t in (4, 7, 9):
            snap = self.reg.at(aid, t)
            want = exp[f"at_{t}"]
            self.assertEqual(snap["name"], want["name"])
            self.assertEqual(snap["serial"], want["serial"])
            self.assertEqual(snap["interfaces"], want["interfaces"])
            self.assertEqual([list(x) for x in snap["links"]], want["links"])
            self.assertEqual(snap["asset_id"], aid)
        self.assertEqual(self.reg.assets[aid].evidence[0]["serial"], exp["evidence_serial"])
        self.assertEqual([r["reason"] for r in self.reg.review], ["no-native-identity"])


class ImportCompletenessTest(unittest.TestCase):  # fixture 7
    def test_batches(self):
        existing = FIX["imports"]["existing"]
        for b in FIX["imports"]["batches"]:
            with self.subTest(batch=b["id"], why=b["why"]):
                got = I.import_batch(existing, b)
                self.assertEqual(got, b["expect"])

    def test_no_partial_batch_ever_proposes_an_absence_based_deletion(self):
        for b in FIX["imports"]["batches"]:
            got = I.import_batch(FIX["imports"]["existing"], b)
            if got["completeness"] != "COMPLETE":
                self.assertTrue(all(d["rule"] == "explicit-tombstone" for d in got["proposed_deletions"]))

    def test_only_unique_records_from_one_complete_snapshot_can_propose_removal(self):
        existing = {"A": "site", "B": "site", "C": "site"}
        first = {"number": 1, "source_instance": "source", "snapshot_id": "snap", "in_scope_ids": ["A"]}
        second = dict(first, number=2, in_scope_ids=["B"])
        batch = {"id": "test", "source_instance": "source", "snapshot_id": "snap", "authority_scope": ["site"],
                 "items": [{"id": "A", "scope": "site"}, {"id": "B", "scope": "site"}],
                 "completeness": {"scope": ["site"], "declared_total": 2, "pages_expected": 2,
                                  "terminal_marker": True, "pages_received": [first, second]}}
        positive = I.import_batch(existing, batch)
        self.assertEqual([p["id"] for p in positive["proposed_deletions"]], ["C"])
        for last_page, item_id in [(dict(second, in_scope_ids=["A"]), "A"),
                                   (second, "A"), (dict(second, number=1), "B"),
                                   (dict(second, snapshot_id="next"), "B"),
                                   (dict(second, source_instance="unrelated"), "B"), (2, "B")]:
            with self.subTest(page=last_page, item=item_id):
                partial = deepcopy(batch)
                partial["completeness"]["pages_received"][1] = last_page
                partial["items"][1]["id"] = item_id
                result = I.import_batch(existing, partial)
                self.assertEqual(result["completeness"], "PARTIAL")
                self.assertEqual(result["proposed_deletions"], [])
                self.assertIn("C", result["unobserved"])
        self.assertEqual(existing, {"A": "site", "B": "site", "C": "site"})

    def test_tombstones_are_bound_to_source_and_authorized_scope(self):
        batch = next(b for b in FIX["imports"]["batches"] if b["id"] == "I4")
        for tombstone, authority in [({"id": "R4", "scope": "madrid", "source_instance": "synthetic-inventory"}, ["bilbao"]),
                                     ({"id": "R4", "scope": "bilbao", "source_instance": "other"}, ["bilbao"]),
                                     (batch["tombstones"][0], ["madrid"]), ("R4", ["bilbao"])]:
            result = I.import_batch(FIX["imports"]["existing"], dict(batch, tombstones=[tombstone], authority_scope=authority))
            self.assertEqual(result["proposed_deletions"], [])


class KernelLifecycleTest(unittest.TestCase):  # fixture 10
    def test_installed_is_not_active(self):
        k = FIX["kernels"]
        states = {}
        for host, spec in k["hosts"].items():
            with self.subTest(host=host, why=spec["why"]):
                st = I.software_state(k["common"] + spec["extra"])
                states[host] = st
                want = spec["expect"]
                self.assertEqual((st["active"], st["health"], st["rollback"]), (want["active"], want["health"], want["rollback"]))
                self.assertEqual(I.exposure(st, k["fixed_version"], k["order"]), want["exposure"])
                self.assertEqual(I.naive_package_exposure(st, k["fixed_version"]), k["expect"]["naive_package_exposure_all"])
        self.assertEqual(len({tuple(s["installed"]) for s in states.values()}) == 1, k["expect"]["installed_identical"])
        for n, want in k["expect"]["quorum"].items():
            self.assertEqual(I.quorum(list(states.values()), int(n)), want)
        counts = {}
        for s in states.values():
            e = I.exposure(s, k["fixed_version"], k["order"])
            counts[e] = counts.get(e, 0) + 1
        self.assertEqual(counts, k["expect"]["counts"])


if __name__ == "__main__":
    unittest.main()
