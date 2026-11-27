import hashlib
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from cyberforge.api import app
from cyberforge import correlation

def record(user,tenant,role,token):
    return {"user":user,"tenant":tenant,"role":role,"sha256":hashlib.sha256(token.encode()).hexdigest()}

class AccessTest(unittest.TestCase):
    def test_tenants_and_read_only(self):
        principals=[record("alice","a","editor","a"*32),record("bob","b","editor","b"*32),record("viewer","a","viewer","v"*32)]
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"CYBERFORGE_DB":d+"/db","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_PRINCIPALS_JSON":json.dumps(principals),"CYBERFORGE_TOKEN":"x"*32}):
            c=TestClient(app)
            def login(t): c.headers["Authorization"]="Bearer "+t*32
            login("a")
            p=c.post("/api/projects",json={"name":"A"}).json()["id"]
            base="/api/projects/"+p
            self.assertEqual(c.get(base+"/audit").json()[0]["actor"],"alice")
            login("b")
            self.assertEqual(c.get("/api/projects").json(),[])
            self.assertEqual(c.get(base).status_code,404)
            self.assertEqual(c.post(base+"/snapshots").status_code,404)
            login("v")
            self.assertEqual(c.get(base).status_code,200)
            self.assertNotIn("audit",c.get(base).json())
            self.assertEqual(c.post(base+"/snapshots").status_code,403)
            self.assertEqual(c.get(base+"/audit").status_code,403)
            login("x")
            self.assertEqual(c.get("/api/projects").status_code,401)

class CorrelationTest(unittest.TestCase):
    def test_only_public_and_candidates(self):
        p={"assets":[{"asset_id":"a","criticality":5,"os":"","model":"","os_version":"","firmware_version":""}],"advisories":[]}
        csv="asset_id,ecosystem,name,version,public\na,PyPI,public-demo,1,true\na,PyPI,private-demo,1,false\n"
        rows,errors=correlation.parse_components(csv,p["assets"])
        self.assertFalse(errors)
        p["components"]=rows
        def lookup(ecosystem,name,version):
            self.assertEqual(name,"public-demo")
            from datetime import datetime, timezone
            return {"checked_at":datetime.now(timezone.utc).isoformat(),"findings":[{"id":"DEMO","aliases":[]}]}
        p["package_evidence"]=correlation.refresh(p,lookup)["cache"]
        self.assertEqual(correlation.findings(p)[0]["status"],"package_candidate")
        self.assertEqual(correlation.refresh(p,lookup)["queried"],0)
