import os,tempfile,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from cyberforge.api import app
from cyberforge import investigation,resilience

RECORD={"timestamp":"2026-01-01T10:00:00+00:00","asset":"database","category":"context","message":"Authorized fictional protocol observation","outcome":"success"}

class ImportTest(unittest.TestCase):
    def test_api_import_and_filter(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"CYBERFORGE_DB":d+"/db","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_ENV":"development","CYBERFORGE_PRINCIPALS_JSON":"","CYBERFORGE_OIDC_ISSUER":"","CYBERFORGE_TOKEN":"x"*32}):
            c=TestClient(app,headers={"Authorization":"Bearer "+"x"*32})
            p=c.post("/api/projects",json={"name":"Test"}).json()["id"]
            base="/api/projects/"+p
            rid=c.post(base+"/incidents",json={"template":"black-horizon"}).json()["id"]
            url=base+"/incidents/"+rid+"/investigation"
            self.assertEqual(c.post(url+"/import",json={"records":[RECORD]}).status_code,422)
            self.assertEqual(c.post(url+"/import",json={"records":[RECORD|{"timestamp":"2026-01-01T10:00:00"}],"authorized":True}).status_code,422)
            self.assertEqual(c.post(url+"/import",json={"records":[RECORD|{"source":"trusted"}],"authorized":True}).status_code,422)
            r=c.post(url+"/import",json={"records":[RECORD,RECORD],"authorized":True})
            self.assertEqual(r.json()["added"],1,r.text)
            self.assertEqual(c.post(url+"/import",json={"records":[RECORD],"authorized":True}).json()["duplicates"],1)
            rows=c.get(url,params={"source":"imported-unverified"}).json()["events"]
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["source"],"imported-unverified")
            self.assertIsNone(rows[0]["synthetic"])
            self.assertEqual(len(rows[0]["sha256"]),64)
            self.assertEqual(c.get(url,params={"source":"simulation"}).json()["matched"],1)
            self.assertEqual(c.post(url,json={"event_ids":[rows[0]["id"]],"conclusion":"Review"}).status_code,200)
    def test_exhaustive_single_failure_analysis(self):
        assets=[{"asset_id":str(i),"hostname":str(i),"type":"server","zone":"Test","criticality":1} for i in range(101)]
        r=resilience.assess({"assets":assets,"relationships":[],"controls":{}})
        self.assertEqual(r["sampled"],101)
