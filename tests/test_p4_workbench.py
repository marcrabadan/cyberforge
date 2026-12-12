"""E08 Workbench API (Project Phase 4). The browser repeat is spikes/phase4/run_e08.py.
Expected states come from tests/reference/phase4/estate/EXPECTED.json (E05/E06)."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXP = json.loads((ROOT / "tests/reference/phase4/estate/EXPECTED.json").read_text())

try:
    from fastapi.testclient import TestClient
    from cyberforge.twin.workbench import app
except ImportError:  # pragma: no cover
    TestClient = None


@unittest.skipUnless(TestClient, "needs fastapi")
class E08Workbench(unittest.TestCase):
    def setUp(self):
        self.c = TestClient(app)
        self.p = self.c.post("/api/projects").json()["id"]
        self.assertEqual(self.c.post(f"/api/projects/{self.p}/import").json()["import"]["status"], "COMPLETE")

    def run_(self, **kw):
        r = self.c.post(f"/api/projects/{self.p}/runs", json=kw)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def edit(self, **kw):
        r = self.c.post(f"/api/projects/{self.p}/edit", json=kw)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["revision"]

    def test_task_flow_matches_oracle_and_history_is_kept(self):
        base = self.run_()
        self.assertEqual(base["served_final"], "UP")
        self.edit(fw1="fw-rule-removed")
        fw = self.run_()
        self.assertEqual(fw["served_final"], EXP["E06"]["fw-rule-removed"]["served_c1"])
        cause = self.c.get(f"/api/projects/{self.p}/runs/{fw['id']}/cause", params={"client": "c1", "service": "served", "t": 0}).json()
        facts = [x["fact"] for ch in cause["chain"] for x in ch["causes"]]
        self.assertTrue(any(f.startswith("L3 c1->a1 tcp/443: DENY") for f in facts))
        self.assertTrue(any(f.startswith("L3 c1->a2 tcp/443: DENY") for f in facts))
        self.assertEqual({x["injected_by"]["type"] for ch in cause["chain"] for x in ch["causes"]}, {"revision"})
        cmp = self.c.get(f"/api/projects/{self.p}/compare", params={"a": base["id"], "b": fw["id"]}).json()
        served = [r for r in cmp["rows"] if r["service"] == "served"][0]
        self.assertEqual((served["a_final"], served["b_final"], served["first_difference_t"]), ("UP", "DOWN", 0))
        self.edit(revert=True)
        self.assertEqual(self.run_()["served_final"], "UP")
        self.edit(fw1="app-id")
        appid = self.run_()
        self.assertEqual(appid["served_final"], EXP["E06"]["app-id"]["served_c1"])
        self.assertTrue(any("App-ID" in n for n in appid["coverage"]))
        # A new edit does not change what the historical run shows.
        self.edit(fw1="baseline")
        again = self.c.get(f"/api/projects/{self.p}/runs/{fw['id']}").json()
        self.assertEqual((again["revision_n"], again["served_final"]), (2, "DOWN"))

    def test_trunk_prune_is_down_by_l2(self):
        self.edit(s1="vlan120-pruned")
        r = self.run_()
        self.assertEqual(EXP["E05"]["vlan120-pruned"]["a1_reaches_gateway"], "NO")
        self.assertEqual(r["served_final"], "DOWN")
        cause = self.c.get(f"/api/projects/{self.p}/runs/{r['id']}/cause", params={"client": "c1", "service": "app", "t": 0}).json()
        self.assertTrue(any("gateway vlan 120: NO" in x["fact"] for ch in cause["chain"] for x in ch["causes"]))

    def test_reboot_and_budget(self):
        r = self.run_(events=[[2, "node_down", "a1"], [3, "node_up", "a1"]])
        self.assertTrue(all(i[4] == EXP["E06"]["a1_down_only"]["served_c1"] for i in r["intervals"] if i[1] == "served"))
        b = self.run_(events=[[1, "node_down", "d1"], [2, "node_down", "d2"], [3, "node_up", "d1"]], event_budget=1)
        self.assertEqual(b["status"], "BUDGET_EXCEEDED")
        self.assertEqual(b["evaluated_until"], 2)
        self.assertTrue(all(i[3] <= 2 for i in b["intervals"]))

    def test_unrecorded_configuration_is_unknown_not_guessed(self):
        self.edit(fw1="return-route-removed", s1="vlan120-pruned")
        r = self.run_()
        self.assertTrue(any("no evaluated answers" in n for n in r["coverage"]))
        self.assertNotEqual(r["served_final"], "UP")


if __name__ == "__main__":
    unittest.main()
