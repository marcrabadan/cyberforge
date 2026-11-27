import os,tempfile,unittest,hashlib,json,threading,socketserver,struct
from urllib.request import urlopen
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from fastapi.testclient import TestClient
from cyberforge.api import app
from cyberforge import incidents,resilience,service_lab,recovery_runtime,extended_catalog,investigation

def sample():
    return {"assets":[{"asset_id":i,"hostname":i,"type":"server","zone":"Internal","criticality":5} for i in ("app","db1","db2")],"relationships":[{"source_id":"app","target_id":i,"relation_type":"depends_on"} for i in ("db1","db2")],"controls":{"app":{"backup":"yes"}}}

class EngineTest(unittest.TestCase):
    def test_redundancy_and_unknown(self):
        s=sample();groups=[{"dependent":"app","alternatives":["db1","db2"]}]
        r=resilience.compare(s,s,["db1"],groups)
        self.assertEqual(r["baseline"]["affected"],["app","db1"])
        self.assertEqual(r["candidate"]["affected"],["db1"])
        self.assertGreater(r["availability_delta"],0)
        self.assertEqual(resilience.impact(s,["db1","db2"],groups)["availability"],0)
        with self.assertRaises(ValueError): resilience.impact(s,["db1"],groups+groups)
        score=resilience.assess(s)
        self.assertEqual(score["controls"]["backup"]["unknown"],2)
        self.assertEqual(score["sampled"],3)
    def test_adaptive_containment_and_catalog(self):
        for name in extended_catalog.CATALOG:
            r=incidents.start(name,"id","alice","now")
            for n,a in enumerate(("isolate","preserve","protect","coordinate","restore","communicate")): incidents.decide(r,n,a)
            self.assertEqual(r["state"],"completed",name)
            self.assertEqual(incidents.metrics(r)["availability"],100)
        s=sample()
        late=incidents.start("custom","late","alice","now",s,"db1")
        early=incidents.start("custom","early","alice","now",s,"db1")
        for r,seq in ((late,["wait","wait"]),(early,["isolate","wait"])):
            for n,a in enumerate(seq): incidents.decide(r,n,a)
        self.assertIn("app",late["compromised"]);self.assertNotIn("app",early["compromised"])
        s["controls"]["app"]["segmentation"]="yes"
        protected=incidents.start("custom","protected","alice","now",s,"db1")
        for n in range(2): incidents.decide(protected,n,"wait")
        self.assertNotIn("app",protected["compromised"])
        self.assertTrue(any(x["category"]=="control" for x in investigation.events(protected)))
    def test_service_fixtures(self):
        dns=socketserver.UDPServer(("127.0.0.1",0),service_lab.DNSHandler)
        thread=threading.Thread(target=dns.serve_forever,daemon=True);thread.start()
        try:
            self.assertTrue(service_lab.check("dns",dns.server_address[1]))
            self.assertEqual(service_lab.dns_answer(b"bad"),b"")
            for kind in service_lab.PROFILES:
                server=ThreadingHTTPServer(("127.0.0.1",0),service_lab.handler(kind,dns.server_address[1]))
                worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
                try:
                    with urlopen("http://127.0.0.1:"+str(server.server_port)+"/health",timeout=3) as response:
                        self.assertTrue(json.load(response)["ok"])
                finally: server.shutdown();server.server_close();worker.join()
        finally: dns.shutdown();dns.server_close();thread.join()
        with patch.dict(os.environ,{"CYBERFORGE_LAB_IMAGE":"cyberforge:test"}):
            manifest=recovery_runtime.manifest({"id":"a"*32,"failed":[]},0,{"asset_id":"dns"})
            c=manifest["spec"]["template"]["spec"]["containers"][0]
            self.assertEqual(c["readinessProbe"]["httpGet"]["path"],"/health")
            self.assertIn("cyberforge.service_lab",c["command"])

class EnterpriseAPITest(unittest.TestCase):
    def test_workflow_and_permissions(self):
        def user(name,tenant,role,t): return {"user":name,"tenant":tenant,"role":role,"sha256":hashlib.sha256((t*32).encode()).hexdigest()}
        users=[user("admin","one","admin","a"),user("learner","one","editor","l"),user("other","two","editor","o"),user("peer","one","editor","p")]
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"CYBERFORGE_DB":d+"/db","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_ENV":"development","CYBERFORGE_PRINCIPALS_JSON":json.dumps(users),"CYBERFORGE_OIDC_ISSUER":""}):
            c=TestClient(app)
            def login(t): c.headers["Authorization"]="Bearer "+t*32
            login("a")
            p=c.post("/api/projects",json={"name":"Test"}).json()["id"];base="/api/projects/"+p
            design=c.get(base+"/design").json();design.update(sample())
            self.assertEqual(c.put(base+"/design",json=design).status_code,200)
            sid=c.post(base+"/snapshots").json()["id"]
            self.assertEqual(c.get(base+"/resilience/"+sid).json()["sampled"],3)
            compare={"baseline":sid,"candidate":sid,"failed":["db1"],"alternates":[{"dependent":"app","alternatives":["db1","db2"]}]}
            self.assertGreater(c.post(base+"/architecture-compare",json=compare).json()["availability_delta"],0)
            self.assertEqual(c.post(base+"/learning/assign",json={"user":"learner","path":"soc"}).status_code,200)
            login("l")
            self.assertEqual(c.get(base+"/learning/instructor").status_code,403)
            self.assertEqual(c.get(base+"/learning").json()["assignments"][0]["completed"],0)
            r=c.post(base+"/incidents",json={"template":"blind-sentinel"}).json()
            url=base+"/incidents/"+r["id"]
            log=c.get(url+"/investigation",params={"category":"alert"}).json()
            self.assertEqual(log["matched"],1)
            evidence=log["events"][0]["id"]
            self.assertEqual(c.post(url+"/investigation",json={"event_ids":["bad"],"conclusion":"Review"}).status_code,422)
            self.assertEqual(c.post(url+"/investigation",json={"event_ids":[evidence],"conclusion":"Review synthetic alert"}).status_code,200)
            login("p");self.assertEqual(c.get(url+"/investigation").status_code,404)
            login("l")
            for n,a in enumerate(("isolate","preserve","protect","coordinate","restore","communicate")):
                resp=c.post(url+"/decision",json={"revision":n,"action":a})
                self.assertEqual(resp.status_code,200,resp.text)
            self.assertEqual(c.get(base+"/learning").json()["assignments"][0]["completed"],1)
            login("o");self.assertEqual(c.get(base+"/resilience/"+sid).status_code,404)
            login("a");self.assertEqual(c.get(base+"/learning/instructor").json()["assignments"][0]["completed"],1)
