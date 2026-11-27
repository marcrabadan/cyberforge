import unittest
from cyberforge.core import assets_csv, relations_csv, impact, findings, evidence

CSV = "asset_id,type,hostname,zone,criticality,os,os_version\na,server,app,dmz,5,Demo,1\nb,server,db,data,5,Demo,2\nc,pc,pc,office,2,Demo,\n"
class CoreTest(unittest.TestCase):
    def setUp(self):
        self.assets,errors=assets_csv(CSV)
        self.assertEqual(errors,[])
    def test_duplicates(self):
        _,errors=assets_csv(CSV+"a,server,again,dmz,1,Demo,1\n")
        self.assertTrue(errors)
    def test_cycles_and_connectivity(self):
        rows,errors=relations_csv("source_id,target_id,relation_type\na,b,depends_on\nb,a,depends_on\nc,b,connects_to\n",self.assets)
        self.assertFalse(errors)
        result=impact(self.assets,rows,["b"])
        self.assertEqual(result["affected"],["a","b"])
        self.assertEqual(result["paths"]["a"],["b","a"])
    def test_invalid_relationship(self):
        _,errors=relations_csv("source_id,target_id,relation_type\na,missing,depends_on\n",self.assets)
        self.assertTrue(errors)
    def test_advisory(self):
        v={"id":"demo","component":"os","product":"Demo","affected_version":"1","fixed_version":"2","severity":7,"known_exploited":False,"source":"fixture"}
        r=findings(self.assets,[v])
        self.assertEqual({x["asset_id"]:x["status"] for x in r},{"a":"candidate","c":"unknown_version"})
    def test_evidence(self):
        r=evidence(b"Subject: Test\r\nFrom: a@example.test\r\n\r\nHello","email")
        self.assertEqual(r["subject"],"Test")
        self.assertEqual(len(r["sha256"]),64)
