import unittest
from cyberforge.intelligence import lookup_cve, lookup_package

class IntelligenceTest(unittest.TestCase):
    def test_partial_sources(self):
        def fetch(url):
            if "nist.gov" in url: return {"vulnerabilities":[{"cve":{"id":"CVE-2024-1234","descriptions":[{"lang":"en","value":"demo"}]}}]}
            if "first.org" in url: raise OSError("offline")
            return {"vulnerabilities":[]}
        r=lookup_cve("CVE-2024-1234",fetch)
        self.assertEqual(r["sources"]["nvd"]["status"],"found")
        self.assertEqual(r["sources"]["epss"]["status"],"unavailable")
        self.assertEqual(r["sources"]["kev"]["status"],"not_listed")
    def test_invalid_id(self):
        with self.assertRaises(ValueError): lookup_cve("https://example.test")
    def test_package(self):
        def fetch(url,payload):
            self.assertEqual(payload["version"],"1.0")
            return {"vulns":[{"id":"OSV-DEMO"}]}
        self.assertEqual(lookup_package("PyPI","demo","1.0",fetch)["findings"][0]["id"],"OSV-DEMO")
