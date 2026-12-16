"""Regression cases for data loss, tenant and participant boundaries, and reports."""
import hashlib
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from cyberforge.api import app
from cyberforge import sbom


class ReleaseJourneys(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        principals = [{"user": user, "tenant": tenant, "role": role,
                       "sha256": hashlib.sha256((user * 32).encode()).hexdigest()}
                      for user, tenant, role in (("a","one","admin"), ("b","two","admin"),
                                                 ("c","one","editor"), ("d","one","viewer"))]
        env = patch.dict(os.environ, CYBERFORGE_DB=directory.name+"/db", CYBERFORGE_DATABASE_URL="",
                         CYBERFORGE_ENV="development", CYBERFORGE_OIDC_ISSUER="",
                         CYBERFORGE_PRINCIPALS_JSON=json.dumps(principals), CYBERFORGE_LAB_MODE="local")
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app)
        self.login("a")
        self.base = "/api/projects/"+self.client.post("/api/projects", json={"name":"Shop"}).json()["id"]

    def login(self, user):
        self.client.headers["Authorization"] = "Bearer " + user * 32

    def test_isolated_export(self):
        c, base = self.client, self.base
        for team in (False, True):
            run = c.post(base+"/incidents", json={"template":"black-horizon","team":team}).json()
            url = base+"/incidents/"+run["id"]
            event = c.get(url+"/investigation").json()["events"][0]["id"]
            c.post(url+"/investigation", json={"event_ids":[event],"conclusion":"Shared" if team else "Private"})
        self.assertEqual(c.put(url+"/members", json={"user":"c","role":"analyst"}).status_code, 200)
        self.login("c")
        report = c.get(base+"/report?printable=true").json()
        self.assertEqual([r["id"] for r in report["incidents"]], [run["id"]])
        self.assertEqual(report["incidents"][0]["investigation"]["notes"][0]["conclusion"], "Shared")
        self.assertNotIn("Private", json.dumps(report))
        self.assertNotIn("scores", report["incidents"][0])
        self.login("d")
        self.assertEqual(c.get(base+"/report").json()["incidents"], [])
        self.assertEqual(c.post(base+"/examples/single-server").status_code, 403)
        self.login("b")
        self.assertEqual(c.get("/api/projects").json(), [])
        for path in ("", "/report", "/report?printable=true", "/export", "/audit"):
            self.assertEqual(c.get(base+path).status_code, 404)
        self.assertEqual(c.post(base+"/examples/single-server").status_code, 404)

    def test_example_transaction_and_stale_imports(self):
        c, base = self.client, self.base
        url = base+"/examples/single-server"
        with patch("cyberforge.api.save_snapshot", side_effect=ValueError("interrupted")):
            self.assertEqual(c.post(url).status_code, 422)
        self.assertEqual(c.get(base).json()["assets"], [])
        self.assertEqual(c.post(url).status_code, 200)
        before = c.get(base).json()
        self.assertEqual(c.post(url).status_code, 409)
        aid = before["components"][0]["asset_id"]
        url = base+"/assets/"+aid+"/software"
        body = {"format":"sbom","commit":True,"revision":before["revision"]}
        def upload(purl):
            return c.post(url, json={**body,"text":json.dumps({"bomFormat":"CycloneDX",
                           "components":[{"type":"library","purl":purl}]})})
        skipped = upload("pkg:generic/unknown@1").json()
        self.assertFalse(skipped["committed"])
        self.assertEqual(skipped["skipped"], 1)
        self.assertEqual(c.get(base).json()["components"], before["components"])
        self.assertTrue(upload("pkg:npm/sample@1").json()["committed"])
        self.assertEqual(upload("pkg:npm/stale@1").status_code, 409)
        self.assertEqual(c.post(base+"/components/import",json={**body,"text":"invalid"}).status_code,409)
        self.assertEqual(c.get(base).json()["components"][-1]["name"], "sample")

    def test_first_party_scoped_packages(self):
        purl = "pkg:npm/%40shop/private@1"
        for doc in ({"bomFormat":"CycloneDX","metadata":{"component":{"name":"private","purl":purl}},
                     "components":[{"purl":purl}]},
                    {"spdxVersion":"SPDX-2.3","documentDescribes":["app"],
                     "packages":[{"SPDXID":"app","name":"private",
                                  "externalRefs":[{"referenceType":"purl","referenceLocator":purl}]}]}):
            result = sbom.parse(json.dumps(doc), public=True)
            self.assertEqual((result["public"], result["private_kept"]), (0,1))
