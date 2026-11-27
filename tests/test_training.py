import os,tempfile,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from cyberforge.api import app
from cyberforge import training

class TrainingTest(unittest.TestCase):
    def test_catalog_and_all_scenarios(self):
        self.assertEqual(len(training.catalog()["missions"]),3)
        self.assertEqual(len(training.catalog()["recovery"]),8)
        for ident in training.SCENARIOS:
            spec=training.scenario(ident)
            self.assertEqual(training.evaluate(spec,[])["score"],100)
            self.assertLess(training.evaluate(spec,spec["initial_failures"])["score"],100)
    def test_persistent_mission_recovery(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"CYBERFORGE_DB":d+"/db","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_PRINCIPALS_JSON":"","CYBERFORGE_TOKEN":"x"*32,"CYBERFORGE_LAB_MODE":"local"}):
            c=TestClient(app,headers={"Authorization":"Bearer "+"x"*32})
            p=c.post("/api/projects",json={"name":"Training"}).json()["id"];base="/api/projects/"+p
            r=c.post(base+"/missions",json={"template":"black-ledger"}).json()
            self.assertNotIn("points",r["choices"][0])
            url=base+"/missions/"+r["id"]
            self.assertEqual(c.get(url).json()["step"],0)
            r=c.post(url+"/decision",json={"step":0,"choice":"choice-1"}).json()
            self.assertEqual(r["step"],1)
            self.assertEqual(c.post(url+"/decision",json={"step":0,"choice":"choice-1"}).status_code,422)
            r=c.post(base+"/recovery",json={"template":"silent-grid"}).json()
            url=base+"/recovery/"+r["id"]
            self.assertEqual(c.post(url+"/change",json={"failed":["unknown"]}).status_code,422)
            self.assertEqual(c.post(url+"/change",json={"failed":[]}).json()["assessment"]["score"],100)
            self.assertEqual(c.post(url+"/finish").json()["score"],100)
            self.assertEqual(len(c.get(base+"/report").json()["missions"]),1)
