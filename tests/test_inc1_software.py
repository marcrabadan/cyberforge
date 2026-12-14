"""Increment 1, slice 11: running versus installed software on the versioned model (AC-1.52, DOM-03).

Expected values come from tests/fixtures/phase3_1/inventory_cases.json (hand-written before the reference model ran)."""
import json
import unittest
from pathlib import Path

from cyberforge.model import entities as E
from cyberforge.model import inventory as I

import test_inc1_changes as C
from test_inc1_changes import OWNER

FIX = json.loads((Path(__file__).resolve().parent / "fixtures" / "phase3_1" / "inventory_cases.json").read_text())["kernels"]


def host(i):
    return E.normalize({"kind": "asset", "id": i, "attrs": {"type": "server", "hostname": i, "zone": "z", "criticality": 3, "os_version": "5.15.0-100"}})


def fleet():
    model = {E.key("asset", h): host(h) for h in FIX["hosts"]}
    for h, spec in FIX["hosts"].items():
        ops, review = I.observe_software(model, h, FIX["common"] + spec["extra"])
        assert review == []
        for op in ops:
            model[E.key("asset", h)] = E.normalize(op["entity"])
    return model


class AC_1_52(unittest.TestCase):
    def test_exposure_is_computed_on_the_active_kernel(self):
        model = fleet()
        for h, spec in FIX["hosts"].items():
            with self.subTest(host=h, why=spec["why"]):
                e = model[E.key("asset", h)]
                st = I.software_state(e)
                want = spec["expect"]
                self.assertEqual((st["active"], st["health"], st["rollback"]), (want["active"], want["health"], want["rollback"]))
                self.assertEqual(I.exposure(st, FIX["fixed_version"], FIX["order"]), want["exposure"])
                self.assertEqual(I.exposure(st, FIX["fixed_version"]), want["exposure"])   # numeric ordering agrees
                self.assertEqual(st["installed"], sorted(FIX["order"]))                    # installed is identical everywhere
                # os_version follows the active version; with nothing observed since the reboot it is left alone.
                self.assertEqual(e["attrs"]["os_version"], want["active"] or "5.15.0-100")
        rep = I.exposure_report(model, FIX["fixed_version"], FIX["order"])
        self.assertEqual(rep["counts"], FIX["expect"]["counts"])
        for n, want in FIX["expect"]["quorum"].items():
            self.assertEqual(I.quorum([r for r in rep["assets"].values()], int(n)), want)

    def test_a_fallback_records_rollback_and_the_previous_active_version(self):
        st = I.software_state(fleet()[E.key("asset", "H3")])
        self.assertEqual((st["rollback"], st["previous_active"], st["active"], st["boot_target"]), (True, "5.15.0-100", "5.15.0-100", "5.15.0-105"))
        self.assertIsNone(I.software_state(fleet()[E.key("asset", "H1")])["previous_active"])

    def test_installed_or_staged_is_never_active(self):
        # The naive reading (fixed package installed = remediated) would call every host REMEDIATED.
        self.assertEqual(FIX["expect"]["naive_package_exposure_all"], "REMEDIATED")
        self.assertEqual(I.exposure_report(fleet(), FIX["fixed_version"], FIX["order"])["assets"]["H1"]["exposure"], "VULNERABLE")

    def test_reobserving_changes_nothing_and_bad_observations_are_reviewed(self):
        model = fleet()
        ops, review = I.observe_software(model, "H2", FIX["common"] + FIX["hosts"]["H2"]["extra"])
        self.assertEqual((ops, review), ([], []))
        ops, review = I.observe_software(model, "H2", [{"t": 9, "kind": "health", "status": "GREAT"}, {"t": 9, "kind": "booted"}, "x"])
        self.assertEqual(ops, [])
        self.assertEqual([r["reason"] for r in review], ["invalid-software-observation"] * 3)
        with self.assertRaises(ValueError):
            I.observe_software(model, "nope", [])
        # Review follow-up: wrong types are review items, not exceptions, and do not sink the valid observations.
        bad = [{"t": 9, "kind": "health", "status": {}}, {"t": 9, "kind": ["health"]}, {"t": 9, "kind": {}, "status": "OK"},
               {"t": [], "kind": "reboot"}, {"t": 9, "kind": "booted", "version": []}]
        ops, review = I.observe_software(model, "H4", bad + [{"t": 10, "kind": "reboot", "version": []}, {"t": 11, "kind": "booted", "version": "5.15.0-105"}])
        self.assertEqual([r["reason"] for r in review], ["invalid-software-observation"] * len(bad))
        e = E.normalize(ops[0]["entity"])
        self.assertEqual(I.software_state(e)["active"], "5.15.0-105")
        self.assertNotIn("version", [o for o in e["provenance"]["software"] if o["kind"] == "reboot"][-1])   # irrelevant field dropped

    def test_unknown_versions_are_unknown_not_guessed(self):
        st = {"active": "6.1.0-1", "health": "OK"}
        self.assertEqual(I.exposure(st, FIX["fixed_version"], FIX["order"]), "UNKNOWN")
        self.assertEqual(I.exposure(st, FIX["fixed_version"]), "REMEDIATED")
        self.assertEqual(I.exposure({"active": "5.15.0-99"}, "5.15.0-105"), "VULNERABLE")   # numeric, not lexical


@unittest.skipUnless(OWNER, "PostgreSQL service not configured")
class ExposureApi(unittest.TestCase):
    setUpClass = classmethod(C.ChangesApi.setUpClass.__func__)
    tearDownClass = classmethod(C.ChangesApi.tearDownClass.__func__)
    setUp = C.ChangesApi.setUp
    call = C.ChangesApi.call

    def test_exposure_route_on_a_committed_revision(self):
        svc = self.v2.service()
        head = svc.models.head(self.ws)
        model = svc.models.read(self.ws, head)
        ops = []
        for h in FIX["hosts"]:
            ops.append({"op": "put", "via": "agent/fleet", "entity": {k: v for k, v in host(h).items()}})
        r = svc.models.commit(self.ws, ops, author="ann", expected_head=head)["revision"]
        model = svc.models.read(self.ws, r)
        obs = []
        for h, spec in FIX["hosts"].items():
            o, _ = I.observe_software(model, h, FIX["common"] + spec["extra"])
            obs += [{**x, "via": "agent/fleet"} for x in o]
        r = svc.models.commit(self.ws, obs, author="svc-agent", expected_head=r)["revision"]
        q = "/revisions/" + r + "/exposure?fixed_version=" + FIX["fixed_version"] + "&order=" + ",".join(FIX["order"])
        out = self.call("GET", q, "vic")
        self.assertEqual(out.status_code, 200, out.text)
        body = out.json()
        self.assertEqual(body["counts"], FIX["expect"]["counts"])
        self.assertEqual((body["assets"]["H3"]["rollback"], body["assets"]["H3"]["previous_active"]), (True, "5.15.0-100"))
        self.assertEqual(sorted(self.call("GET", q + "&asset=H1&asset=app", "vic").json()["assets"]), ["H1", "app"])
        # The platform group's provenance names the agent that observed the running version.
        p = svc.models.provenance(self.ws, r)["asset:H2"]["platform"]
        self.assertEqual((p["author"], p["via"]), ("svc-agent", "agent/fleet"))


if __name__ == "__main__":
    unittest.main()
