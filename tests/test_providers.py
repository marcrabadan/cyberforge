import unittest
from unittest.mock import patch
from cyberforge.providers import osv_lookup
from cyberforge.runtime import manifest

class ProviderTests(unittest.TestCase):
    @patch("cyberforge.providers.request_json")
    def test_osv(self,request):
        request.return_value={"vulns":[{"id":"OSV-DEMO"},{"id":"OLD","withdrawn":"2025-01-01"}]}
        result=osv_lookup([{"id":"a","name":"A","type":"package","purl":"pkg:pypi/example","version":"1"}])
        self.assertEqual(len(result["findings"]),1)
        self.assertEqual(request.call_args.args[1]["version"],"1")
    def test_manifest(self):
        s={"assets":[{"id":"a","name":"A","type":"router"},{"id":"b","name":"B","type":"server"}],"initial_failures":["a"]}
        deployments=[i for i in manifest(s,"test")["items"] if i["kind"]=="Deployment"]
        self.assertEqual([i["spec"]["replicas"] for i in deployments],[0,1])
        self.assertFalse(deployments[0]["spec"]["template"]["spec"]["automountServiceAccountToken"])
