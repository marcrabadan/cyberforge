import os
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from cyberforge.api import app

class ApiTest(unittest.TestCase):
    def test_workflow(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{"CYBERFORGE_DB":d+"/db","CYBERFORGE_TOKEN":"x"*32,"CYBERFORGE_LAB_MODE":"local","CYBERFORGE_DATABASE_URL":""}):
            client=TestClient(app)
            self.assertEqual(client.get("/api/projects").status_code,401)
            client.headers["Authorization"]="Bearer "+"x"*32
            p=client.post("/api/projects",json={"name":"Test"}).json()["id"]
            base="/api/projects/"+p
            csv="asset_id,type,hostname,zone,criticality\na,server,app,dmz,5\nb,server,db,data,4\n"
            r=client.post(base+"/assets/import",json={"text":csv,"commit":True})
            self.assertTrue(r.json()["committed"])
            self.assertTrue(client.post(base+"/relationships/import",json={"text":"source_id,target_id,relation_type\na,b,depends_on\n","commit":True,"revision":client.get(base).json()["revision"]}).json()["committed"])
            snap=client.post(base+"/snapshots").json()["id"]
            sim=client.post(base+"/simulations",json={"snapshot_id":snap,"failed":["b"]}).json()
            self.assertEqual(sim["affected"],["a","b"])
            lab=client.post(base+"/labs",json={"template":"dmz-outage","snapshot_id":snap,"target":"b"}).json()
            self.assertEqual(lab["scenario"]["simulated_affected"],2)
            result=client.post(base+"/labs/"+lab["id"]+"/answer",json={"choice":1}).json()
            self.assertEqual(result["score"],100)
            self.assertEqual(len(client.get(base+"/report").json()["labs"]),1)
