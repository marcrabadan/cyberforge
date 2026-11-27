import os,tempfile,unittest,hashlib,json
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
from fastapi.testclient import TestClient
from cyberforge.api import app
from cyberforge import iac,incidents,regression,regression_gate,organization,settings,range_runtime

DRAFT={"title":"Fictional exercise","topic":"Defensive response","initial":"Synthetic alert requires review.","events":["The team receives an evidence update.","The service owner requests verification."],"goal":"Preserve evidence and recover safely.","protect":"Validate recovery prerequisites.","pressure":"Simulated exposure increases."}
def rec(user,tenant,role,t):
    return {"user":user,"tenant":tenant,"role":role,"sha256":hashlib.sha256((t*32).encode()).hexdigest()}

class ImportAndEngineTest(unittest.TestCase):
    def test_metadata_only(self):
        source="services:\n  db:\n    environment:\n      SECRET: never-store-this\n  app:\n    depends_on: [db]\n"
        p=iac.parse("compose",source)
        self.assertEqual(len(p["assets"]),2);self.assertEqual(len(p["relationships"]),1)
        self.assertNotIn("never-store-this",json.dumps(p))
        self.assertNotEqual(p["assets"][0]["asset_id"],iac.parse("ansible","all:\n  hosts:\n    db: {}")["assets"][0]["asset_id"])
        with self.assertRaises(ValueError): iac.parse("compose","services: &x {app: *x}")
        kube="apiVersion: v1\nkind: Secret\nmetadata: {name: hidden}\ndata: {password: secret}\n---\nkind: Deployment\nmetadata: {name: app}\nspec: {template: {metadata: {labels: {app: demo}}}}\n---\nkind: Service\nmetadata: {name: svc}\nspec: {selector: {app: demo}}"
        p=iac.parse("kubernetes",kube)
        self.assertEqual(len(p["assets"]),2);self.assertEqual(len(p["relationships"]),1);self.assertNotIn("secret",json.dumps(p))
        self.assertEqual(iac.parse("helm",kube)["assets"],p["assets"])
        self.assertEqual(len(iac.parse("terraform",json.dumps({"resource_changes":[{"mode":"managed","address":"aws_instance.app","change":{"actions":["create"],"after":{"password":"secret"}}}]}))["assets"]),1)
    def test_four_labs(self):
        for name in ("sovereign-shield","human-factor","broken-update","zero-trust-migration"):
            r=incidents.start(name,"id","alice","now")
            for n,a in enumerate(("isolate","preserve","protect","coordinate","restore","communicate")): incidents.decide(r,n,a)
            self.assertEqual(r["state"],"completed",name)
            self.assertEqual(incidents.metrics(r)["availability"],100)
    def test_range_policy_scope(self):
        s,p,e=range_runtime.manifests({"id":"a"*32})
        self.assertEqual(s["spec"]["type"],"ClusterIP")
        self.assertEqual(s["spec"]["selector"]["cyberforge.io/run"],"a"*32)
        self.assertEqual(p["spec"]["ingress"][0]["from"][0]["podSelector"]["matchLabels"]["cyberforge.io/slot"],"1")
        self.assertEqual(e["spec"]["egress"][0]["to"][0]["podSelector"]["matchLabels"]["cyberforge.io/slot"],"0")
    def test_browser_config(self):
        env={"CYBERFORGE_ENV":"development","CYBERFORGE_OIDC_ISSUER":"https://id.example/realm","CYBERFORGE_OIDC_AUDIENCE":"cf","CYBERFORGE_OIDC_JWKS_URL":"https://id.example/keys","CYBERFORGE_BROWSER_CLIENT_ID":"cf","CYBERFORGE_BROWSER_AUTH_URL":"https://id.example/auth","CYBERFORGE_BROWSER_TOKEN_URL":"https://id.example/token","CYBERFORGE_BROWSER_REDIRECT":"http://127.0.0.1:8000/"}
        with patch.dict(os.environ,env):
            self.assertEqual(settings.browser_oidc()["origin"],"https://id.example")
            with patch.dict(os.environ,{"CYBERFORGE_BROWSER_TOKEN_URL":"https://evil.example/token"}):
                with self.assertRaises(ValueError): settings.browser_oidc()
            with patch.dict(os.environ,{"CYBERFORGE_ENV":"production"}):
                with self.assertRaises(ValueError): settings.browser_oidc()

class GovernanceAPITest(unittest.TestCase):
    def test_sdk_permissions_and_retention(self):
        users=[rec("admin","one","admin","a"),rec("editor","one","editor","e"),rec("peer","one","editor","p"),rec("other","two","editor","o"),rec("viewer","one","viewer","v")]
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"CYBERFORGE_DB":d+"/db","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_ENV":"development","CYBERFORGE_PRINCIPALS_JSON":json.dumps(users),"CYBERFORGE_OIDC_ISSUER":"","CYBERFORGE_LAB_MODE":"local"}):
            c=TestClient(app)
            def login(t): c.headers["Authorization"]="Bearer "+t*32
            login("a");pid=c.post("/api/projects",json={"name":"Test"}).json()["id"];b="/api/projects/"+pid
            source="services: {db: {}, app: {depends_on: [db]}}"
            preview=c.post(b+"/iac",json={"format":"compose","text":source}).json()
            r=c.post(b+"/iac",json={"format":"compose","text":source,"commit":True,"revision":preview["revision"]})
            self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(c.post(b+"/iac",json={"format":"compose","text":source,"commit":True,"revision":preview["revision"]}).status_code,422)
            db=next(x["asset_id"] for x in preview["assets"] if x["hostname"]=="db")
            sid=c.post(b+"/snapshots").json()["id"]
            r=c.post(b+"/regression",json={"baseline":sid,"candidate":sid,"failures":[db]})
            self.assertEqual(r.status_code,200,r.text);plan=r.json()
            self.assertTrue(plan["history"][0]["passed"])
            report=c.get(b+"/integration-export").json()
            latest=plan["history"][0]
            self.assertEqual(regression_gate.check(report,plan["id"],120,project=pid,candidate=sid,candidate_sha256=latest["candidate_sha256"],baseline_sha256=latest["baseline_sha256"]),1)
            self.assertEqual(c.put(b+"/controls/access",json={"status":"reviewed"}).status_code,422)
            self.assertEqual(c.put(b+"/controls/access",json={"status":"reviewed","evidence":"Training evidence reference"}).status_code,200)
            self.assertEqual(c.get(b+"/controls?framework=NIS2").json()["reviewed"],1)
            spec={"apiVersion":"cyberforge/v1","kind":"IncidentLab","name":"training-lab","version":"1.0.0","scenario":DRAFT,"snapshot_id":sid,"target":db,"evidence":["Fictional evidence fixture"],"authorization_label":"Obtain approval","score_weights":dict.fromkeys(incidents.DIMENSIONS,0)|{"recovery":100}}
            self.assertEqual(c.post(b+"/sdk",json={"text":json.dumps(spec|{"command":"invalid"})}).status_code,422)
            self.assertFalse(c.post(b+"/sdk",json={"text":json.dumps(spec)}).json()["published"])
            published=c.post(b+"/sdk",json={"text":json.dumps(spec),"reviewed":True})
            self.assertEqual(published.status_code,200,published.text)
            sdk=published.json()["id"]
            self.assertEqual(c.post(b+"/sdk",json={"text":json.dumps(spec),"reviewed":True}).status_code,422)
            self.assertEqual(c.put(b+"/administration",json={"restricted":True,"members":{"editor":"viewer","viewer":"editor"},"retention_days":30}).status_code,200)
            login("p");self.assertEqual(c.get(b).status_code,404);self.assertEqual(c.get("/api/projects").json(),[])
            login("o");self.assertEqual(c.get(b).status_code,404)
            login("e");self.assertEqual(c.get(b).status_code,200);self.assertEqual(c.post(b+"/incidents",json={"template":sdk}).status_code,403)
            login("v");self.assertEqual(c.post(b+"/incidents",json={"template":sdk}).status_code,403)
            login("a");r=c.post(b+"/incidents",json={"template":sdk})
            self.assertEqual(r.status_code,200,r.text);run=r.json()
            self.assertIn("Fictional evidence fixture",[x["event"] for x in run["timeline"]])
            self.assertIn("coordinate",[x["id"] for x in run["choices"]])
            for n,action in enumerate(("isolate","preserve","protect","coordinate","restore","communicate")):
                r=c.post(b+"/incidents/"+run["id"]+"/decision",json={"revision":n,"action":action})
                self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(r.json()["sdk_weighted_score"],100)
            recovery=c.post(b+"/recovery",json={"template":"connected-range"}).json()
            url=b+"/recovery/"+recovery["id"]
            ck=c.post(url+"/checkpoints",json={"label":"Original"}).json()["checkpoints"][0]
            self.assertEqual(c.post(url+"/change",json={"failed":[]}).json()["assessment"]["score"],100)
            self.assertEqual(c.post(url+"/checkpoints/"+ck["id"]+"/restore").json()["failed"],["backend"])
            from cyberforge import store
            now=datetime.now(timezone.utc)
            def tick(p):
                regression.tick(p,now+timedelta(hours=2));self.assertEqual(len(p["regression_plans"][0]["history"]),2)
                organization.retain(p,now+timedelta(days=31))
            store.change(pid,tick)
            self.assertEqual(c.get(b+"/incidents").json(),[])
