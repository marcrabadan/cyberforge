import os,tempfile,unittest,hashlib,json
from unittest.mock import patch
from fastapi.testclient import TestClient
from cyberforge.api import app
from cyberforge import incidents,authoring,sectors

DRAFT={"title":"Fictional exercise","topic":"Defensive response","initial":"Synthetic alert requires review.","events":["The team receives an evidence update.","The service owner requests verification."],"goal":"Preserve evidence and recover safely.","protect":"Validate recovery prerequisites.","pressure":"Simulated exposure increases."}
def record(user,tenant,role,token):
    return {"user":user,"tenant":tenant,"role":role,"sha256":hashlib.sha256(token.encode()).hexdigest()}

class SectorTest(unittest.TestCase):
    def test_all_sector_gates(self):
        for name,spec in sectors.CATALOG.items():
            r=incidents.start(name,"id","alice","now")
            gate=spec["gate"]
            incidents.decide(r,0,gate)
            self.assertNotIn(gate,r["flags"])
            for index,a in enumerate(("isolate","preserve","protect","restore"),1): incidents.decide(r,index,a)
            self.assertTrue(r["failed"])
            for index,a in enumerate((gate,"restore","communicate"),5): incidents.decide(r,index,a)
            self.assertEqual(r["state"],"completed")
            self.assertEqual(incidents.metrics(r)["availability"],100)
    def test_ai_validation(self):
        with patch.dict(os.environ,{"CYBERFORGE_ENV":"development"}):
            result=authoring.generate("Training","financial",ask=lambda q:{"answer":json.dumps(DRAFT),"model":"mock"})
            self.assertTrue(result["review_required"])
            with self.assertRaises(ValueError): authoring.generate("Training","financial",ask=lambda q:{"answer":json.dumps(DRAFT|{"command":"invalid"}),"model":"mock"})
        with patch.dict(os.environ,{"CYBERFORGE_ENV":"production"}):
            with self.assertRaises(ValueError): authoring.generate("Training","financial",ask=lambda q:None)

class CollaborationTest(unittest.TestCase):
    def test_team_and_authoring(self):
        users=[record("alice","one","editor","a"*32),record("bob","one","editor","b"*32),record("other","two","editor","o"*32),record("viewer","one","viewer","v"*32)]
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"CYBERFORGE_DB":d+"/db","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_ENV":"development","CYBERFORGE_PRINCIPALS_JSON":json.dumps(users),"CYBERFORGE_OIDC_ISSUER":""}):
            c=TestClient(app)
            def login(t): c.headers["Authorization"]="Bearer "+t*32
            login("a")
            pid=c.post("/api/projects",json={"name":"Test"}).json()["id"];base="/api/projects/"+pid
            self.assertEqual(c.post(base+"/scenarios",json={"draft":DRAFT}).status_code,422)
            s=c.post(base+"/scenarios",json={"draft":DRAFT,"reviewed":True}).json()["id"]
            self.assertEqual(c.post(base+"/incidents",json={"template":s}).status_code,422)
            csv="asset_id,type,hostname,zone,criticality\na,server,app,dmz,5\n"
            self.assertTrue(c.post(base+"/assets/import",json={"text":csv,"commit":True}).json()["committed"])
            snap=c.post(base+"/snapshots").json()["id"]
            self.assertEqual(c.post(base+"/incidents",json={"template":s,"snapshot_id":snap,"target":"a"}).status_code,200)
            run=c.post(base+"/incidents",json={"template":"critical-grid","team":True}).json()
            url=base+"/incidents/"+run["id"]
            self.assertEqual(c.put(url+"/members",json={"user":"bob","role":"analyst"}).status_code,200)
            self.assertEqual(c.put(url+"/members",json={"user":"other","role":"analyst"}).status_code,200)
            self.assertEqual(c.put(url+"/members",json={"user":"viewer","role":"analyst"}).status_code,200)
            login("b")
            self.assertEqual(c.get(base+"/scenarios").json(),[])
            self.assertEqual(c.post(base+"/incidents",json={"template":s,"snapshot_id":snap,"target":"a"}).status_code,404)
            self.assertEqual([x["id"] for x in c.get(url).json()["choices"]],["preserve"])
            self.assertEqual(c.post(url+"/decision",json={"revision":0,"action":"isolate"}).status_code,403)
            self.assertEqual(c.put(url+"/members",json={"user":"viewer","role":"commander"}).status_code,403)
            r=c.post(url+"/decision",json={"revision":0,"action":"preserve","reason":"Preserve trace 917"}).json()
            self.assertEqual(r["timeline"][1]["actor"],"bob")
            self.assertEqual(r["timeline"][1]["role"],"analyst")
            self.assertEqual(r["timeline"][1]["reason"],"Preserve trace 917")
            team = next(row for row in c.get(base + "/report").json()["incidents"] if row["id"] == run["id"])
            self.assertEqual(team["assessment_scope"],"team")
            self.assertNotIn("scores", team)
            self.assertEqual(team["timeline"][1], r["timeline"][1])
            login("o");self.assertEqual(c.get(url).status_code,404)
            login("v");self.assertEqual(c.post(url+"/decision",json={"revision":1,"action":"preserve"}).status_code,403)
            login("a")
            self.assertEqual(c.post(url+"/decision",json={"revision":0,"action":"isolate"}).status_code,422)
            self.assertEqual(c.put(url+"/members",json={"user":"bob","role":None}).status_code,200)
            for revision,action in enumerate(("isolate","protect","safety","restore","communicate"),1):
                r=c.post(url+"/decision",json={"revision":revision,"action":action})
                self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(r.json()["state"],"completed")
            self.assertEqual(c.get(base+"/competency").json()["completed"],0)
            team = next(row for row in c.get(base + "/report").json()["incidents"] if row["id"] == run["id"])
            self.assertEqual(team["timeline"][1]["role"], "analyst")
            login("b");self.assertEqual(c.get(url).status_code,404)
            self.assertNotIn("Preserve trace 917", c.get(base + "/report").text)

    def test_production_provider_opt_in(self):
        env={"CYBERFORGE_ENV":"production","CYBERFORGE_AUTHORING_URL":"https://model.example/api/chat","CYBERFORGE_AUTHORING_MODEL":"approved","CYBERFORGE_AUTHORING_TOKEN":"test-only"}
        with patch.dict(os.environ,env):
            with self.assertRaises(ValueError): authoring.generate("Training","financial",ask=lambda q:None)
            result=authoring.generate("Training","financial",ask=lambda q:{"answer":json.dumps(DRAFT),"model":"approved"},consent=True)
            self.assertTrue(result["review_required"])
            with patch.dict(os.environ,{"CYBERFORGE_AUTHORING_URL":"http://model.example/api/chat"}):
                with self.assertRaises(ValueError): authoring.generate("Training","financial",consent=True)
