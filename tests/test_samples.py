"""The ten example environments: generated files are current, load through the API like the console does,
and the failures their exercises describe behave as described."""
import json, os, re, subprocess, sys, tempfile, unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from cyberforge import core, correlation, designer, training
from cyberforge.api import app

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "cyberforge" / "static" / "samples"
CATALOG = json.loads((SAMPLES / "catalog.json").read_text())

def dated(text):
    return re.sub(r"\{\{days_ago:(\d+)\}\}", lambda m: (date.today() - timedelta(days=int(m.group(1)))).isoformat(), text)

def model(entry):
    s = json.loads((SAMPLES / entry["file"]).read_text())
    assets, errors = core.assets_csv(dated(s["assets_csv"]))
    rels, rel_errors = core.relations_csv(s["relationships_csv"], assets)
    comps, comp_errors = correlation.parse_components(s.get("components_csv", ""), assets)
    return s, assets, rels, comps, errors + rel_errors + comp_errors

class CatalogTest(unittest.TestCase):
    def test_generated_files_are_current(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_samples.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_ten_examples_from_simple_to_complex(self):
        examples = CATALOG["examples"]
        self.assertEqual([x["number"] for x in examples], list(range(1, 11)))
        self.assertIn(CATALOG["default"], {x["id"] for x in examples})
        self.assertLess(examples[0]["assets"], examples[-1]["assets"])
        for x in examples:
            s, assets, rels, comps, errors = model(x)
            self.assertEqual(errors, [], x["id"])
            self.assertEqual((len(assets), len(rels), len(comps), len(s["advisories"])), (x["assets"], x["relationships"], x["components"], x["advisories"]), x["id"])
            self.assertTrue(x["practice"] and x["summary"] and x["level"])
            for a in s["advisories"]:
                # Real CVEs cite where they were checked; internal advisories say so; known exploited means listed by CISA KEV.
                if re.fullmatch(r"CVE-\d{4}-\d{4,}", a["id"]): self.assertIn("NVD", a["source"], a["id"]); self.assertIn("checked", a["source"], a["id"])
                else: self.assertTrue(a["source"].startswith("Internal security advisory"), a["id"])
                self.assertEqual(a["known_exploited"], "CISA KEV" in a["source"], a["id"])
            designer.validate({"assets": assets, "relationships": rels, "controls": {}, "advisories": s["advisories"], "components": comps})

    def test_examples_load_through_the_api(self):
        env = {"CYBERFORGE_DB": "", "CYBERFORGE_DATABASE_URL": "", "CYBERFORGE_ENV": "development", "CYBERFORGE_PRINCIPALS_JSON": "",
               "CYBERFORGE_OIDC_ISSUER": "", "CYBERFORGE_TOKEN": "x" * 32}
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {**env, "CYBERFORGE_DB": d + "/db"}):
            c = TestClient(app, headers={"Authorization": "Bearer " + "x" * 32})
            for x in CATALOG["examples"]:
                s = json.loads((SAMPLES / x["file"]).read_text())
                base = "/api/projects/" + c.post("/api/projects", json={"name": "Example " + str(x["number"])}).json()["id"]
                self.assertTrue(c.post(base + "/assets/import", json={"text": dated(s["assets_csv"]), "commit": True}).json()["committed"], x["id"])
                self.assertTrue(c.post(base + "/relationships/import", json={"text": s["relationships_csv"], "commit": True, "revision": c.get(base).json()["revision"]}).json()["committed"], x["id"])
                self.assertTrue(c.post(base + "/components/import", json={"text": s["components_csv"], "commit": True}).json()["committed"], x["id"])
                self.assertEqual(c.put(base + "/advisories", json={"items": s["advisories"]}).status_code, 200, x["id"])
                self.assertEqual(c.get(base + "/architecture-review").status_code, 200, x["id"])

# (example, failed assets, assets that go down, assets that stay up) as the exercises describe them.
EXERCISES = [
    ("single-server", ["web-01"], {"website", "site-db"}, set()),
    ("small-office", ["office-sw"], {"isp-rtr", "pc-owner", "nas-01", "printer", "wifi-ap"}, set()),
    ("three-tier", ["web-01"], set(), {"shop-web"}),
    ("three-tier", ["web-01", "web-02"], {"shop-web"}, set()),
    ("three-tier", ["core-sw"], {"shop-web", "shop-api", "shop-db"}, set()),
    ("docker-hosts", ["docker-01"], {"proxy", "web"}, {"api"}),
    ("virtualized-dc", ["hv-01"], set(), {"vm-dc-01", "erp", "directory"}),
    ("virtualized-dc", ["san-01"], {"directory", "erp", "file-shares"}, {"backup"}),
    ("multi-site", ["net-mpls"], {"sales-south"}, {"sales-north", "orders"}),
    ("multi-site", ["srv-hq-01"], set(), {"directory", "orders"}),
    ("isp-edge", ["net-transit-a"], set(), {"br-01", "net-ftth"}),
    ("isp-edge", ["br-01", "br-02"], {"net-ftth", "net-biz"}, {"net-core"}),
    ("isp-edge", ["rr-01", "rr-02"], {"net-ftth", "net-biz"}, set()),
    ("ot-plant", ["plc-1"], {"line-1"}, {"line-2"}),
    ("ot-plant", ["scada-01"], set(), {"scada", "hmi-01", "hmi-02"}),
    ("ot-plant", ["ot-sw-01", "ot-sw-02"], {"hmi-01", "plc-1", "line-1", "line-2"}, set()),
    ("multi-region", ["net-eu1-private"], {"accounts", "billing", "api-gateway", "web-app"}, {"search", "notifications"}),
    ("multi-region", ["net-eu2-private"], {"search"}, {"web-app", "accounts"}),
    ("multi-region", ["idp"], {"api-gateway", "web-app"}, set()),
    ("order-platform", ["k8s-node-1"], set(), {"k8s-prod"}),
]

class ExerciseTest(unittest.TestCase):
    def test_exercises_match_the_simulation(self):
        entries = {x["id"]: x for x in CATALOG["examples"]}
        for ident, failed, down, up in EXERCISES:
            _, assets, rels, _, _ = model(entries[ident])
            affected = set(core.impact(assets, rels, failed)["affected"])
            self.assertLessEqual(down, affected, (ident, failed))
            self.assertFalse(up & affected, (ident, failed))

    def test_exercise_findings_exist(self):
        entries = {x["id"]: x for x in CATALOG["examples"]}
        def found(ident):
            s, assets, rels, comps, _ = model(entries[ident])
            p = {"assets": assets, "relationships": rels, "controls": {}, "advisories": s["advisories"], "components": comps}
            return {(f["rule"], f["asset_id"]) for f in designer.validate(p)["findings"]}, {(f["asset_id"], f["advisory_id"]) for f in correlation.findings(p)}
        for ident, first in (("single-server", "website"), ("small-office", "isp-rtr")):
            s, assets, rels, comps, _ = model(entries[ident])
            plan = training.patch_plan({"assets": assets, "relationships": rels, "advisories": s["advisories"], "components": comps})["items"]
            self.assertEqual(plan[0]["asset_id"], first, ident)  # "ranks first" in the exercise text
        rules, vulns = found("small-office")
        self.assertIn(("management-exposed", "isp-rtr"), rules); self.assertIn(("pc-accounts", "CVE-2025-62215"), vulns)
        self.assertIn(("pc-reception", "CVE-2024-38063"), vulns)
        rules, _ = found("three-tier")
        self.assertIn(("shared-prerequisite", "shop-web"), rules)
        rules, vulns = found("virtualized-dc")
        self.assertIn(("shared-prerequisite", "directory"), rules)
        # Same Windows release: the February 2024 build is affected, the current build is not.
        self.assertIn(("vm-dc-02", "CVE-2024-38063"), vulns); self.assertNotIn(("vm-dc-01", "CVE-2024-38063"), vulns)
        self.assertTrue({("hv-03", "CVE-2024-37085"), ("hv-03", "CVE-2025-22224"), ("hv-01", "CVE-2025-22224"), ("backup", "CVE-2024-40711")} <= vulns)
        rules, vulns = found("multi-site")
        self.assertIn(("br-n-srv", "CVE-2024-38063"), vulns); self.assertNotIn(("srv-hq-01", "CVE-2024-38063"), vulns)
        self.assertTrue({("br-s-rtr", "CVE-2023-20198"), ("br-s-sw", "CVE-2018-0171"), ("intranet", "CVE-2023-22515")} <= vulns)
        rules, vulns = found("isp-edge")
        for rule, asset in (("bgp-no-filter", "br-01"), ("bgp-no-auth", "br-02"), ("bgp-no-rov", "br-02"), ("cleartext-management", "agg-biz")):
            self.assertIn((rule, asset), rules)
        self.assertTrue({("agg-biz", "CVE-2023-20198"), ("tacacs", "CVE-2025-20281"), ("resolver", "CVE-2023-50387")} <= vulns)
        rules, vulns = found("ot-plant")
        self.assertIn(("exposed-vulnerable", "remote-access"), rules); self.assertIn(("cleartext-management", "plc-1"), rules)
        self.assertTrue({("hmi-01", "CVE-2017-0144"), ("plc-1", "CVE-2020-15782"), ("remote-access", "CVE-2024-21887"), ("scada-02", "CVE-2024-38063")} <= vulns)
        self.assertNotIn(("scada-01", "CVE-2024-38063"), vulns)
        rules, vulns = found("multi-region")
        self.assertIn(("image-unpinned", "search"), rules)
        self.assertTrue({("web-app", "CLOUDLY-SA-2026-011"), ("notifications", "CLOUDLY-SA-2026-011"), ("eu1-k8s", "CVE-2025-1974")} <= vulns)

if __name__ == "__main__":
    unittest.main()
