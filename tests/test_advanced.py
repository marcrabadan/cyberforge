import os,tempfile,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from cyberforge.api import app
from cyberforge import incidents,designer

class AdvancedTest(unittest.TestCase):
    def test_scenarios_and_conditional_effects(self):
        for template in ("black-horizon","dark-cluster","zero-hour","last-backup"):
            r=incidents.start(template,"id","alice","now")
            initial=incidents.metrics(r)
            incidents.decide(r,0,"restore")
            self.assertTrue(r["failed"])
            for i,a in enumerate(("isolate","preserve","protect","restore","communicate"),1): incidents.decide(r,i,a)
            self.assertEqual(r["state"],"completed")
            self.assertEqual(incidents.metrics(r)["availability"],100)
            self.assertLess(initial["availability"],100)
            self.assertEqual(incidents.competency([r],"alice")["completed"],1)
            self.assertIsNone(incidents.competency([r],"bob")["dimensions"]["recovery"])
    def test_api_design_custom_incident(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"CYBERFORGE_DB":d+"/db","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_ENV":"development","CYBERFORGE_PRINCIPALS_JSON":"","CYBERFORGE_OIDC_ISSUER":"","CYBERFORGE_TOKEN":"x"*32}):
            c=TestClient(app,headers={"Authorization":"Bearer "+"x"*32})
            p=c.post("/api/projects",json={"name":"Test"}).json()["id"];base="/api/projects/"+p
            design=c.get(base+"/design").json()
            design["assets"]=[{"asset_id":"db","type":"server","hostname":"Database","zone":"Data","criticality":5},{"asset_id":"app","type":"service","hostname":"App","zone":"DMZ","criticality":5}]
            design["relationships"]=[{"source_id":"app","target_id":"db","relation_type":"depends_on"}]
            design["controls"]={"db":{"backup":"no"}}
            saved=c.put(base+"/design",json=design)
            self.assertEqual(saved.status_code,200)
            self.assertEqual(c.put(base+"/design",json=design).status_code,422)
            self.assertTrue(any(x["rule"]=="mandatory-dependency" for x in c.get(base+"/architecture-review").json()["findings"]))
            snap=c.post(base+"/snapshots").json()["id"]
            r=c.post(base+"/incidents",json={"template":"custom","snapshot_id":snap,"target":"db"}).json()
            self.assertEqual(r["metrics"]["affected"],["app","db"])
            url=base+"/incidents/"+r["id"]+"/decision"
            self.assertEqual(c.post(url,json={"revision":0,"action":"isolate"}).status_code,200)
            self.assertEqual(c.post(url,json={"revision":0,"action":"wait"}).status_code,422)
            self.assertEqual(c.get(base+"/competency").json()["completed"],0)
