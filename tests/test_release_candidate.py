import os,tempfile,sqlite3,unittest,json
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
from fastapi.testclient import TestClient
from cyberforge.api import app
from cyberforge import store,migrations,oidc,scheduler,regression_gate

class ReleaseCandidateTest(unittest.TestCase):
    def test_upgrade_legacy_sqlite_and_metrics(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"CYBERFORGE_DB":d+"/db","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_ENV":"development","CYBERFORGE_METRICS_TOKEN":"m"*32,"CYBERFORGE_TOKEN":"x"*32,"CYBERFORGE_OIDC_ISSUER":"","CYBERFORGE_PRINCIPALS_JSON":""}):
            with sqlite3.connect(d+"/db") as db:
                db.execute("CREATE TABLE projects (id TEXT PRIMARY KEY,data TEXT NOT NULL)")
                db.execute("INSERT INTO projects VALUES (?,?)",("legacy",json.dumps({"id":"legacy","name":"Legacy"})))
            store.initialize();store.initialize();store.ready()
            self.assertEqual(store.get("legacy")["name"],"Legacy")
            with store.connection() as db:
                self.assertEqual([x[0] for x in db.execute("SELECT version FROM schema_versions ORDER BY version")],list(range(1,migrations.LATEST+1)))
            c=TestClient(app)
            self.assertEqual(c.get("/metrics").status_code,401)
            self.assertEqual(c.get("/health").status_code,200)
            result=c.get("/metrics",headers={"Authorization":"Bearer "+"m"*32})
            self.assertEqual(result.status_code,200)
            self.assertIn("cyberforge_http_requests_total",result.text)
            self.assertIn('route="/health"',result.text)
            self.assertNotIn("m"*32,result.text)
    def test_jwks_fetch_bound(self):
        c=oidc.BoundedJWKClient("https://issuer.example/jwks")
        with patch("jwt.PyJWKClient.fetch_data",return_value={"keys":[]}) as upstream:
            self.assertEqual(c.fetch_data(),{"keys":[]})
            for _ in range(10): c.fetch_data()
            self.assertEqual(upstream.call_count,1)
    def test_gate_rejects_mismatch_and_stale(self):
        now=datetime.now(timezone.utc)
        d="a"*64; b="b"*64
        latest={"project":"p","plan":"r","candidate":"s","candidate_sha256":d,"baseline_sha256":b,"passed":True,"cases":[{"passed":True}],"at":now.isoformat()}
        report={"schema":"cyberforge/report/v1","project":"p","regression":[{"id":"r","latest":latest}]}
        kwargs={"project":"p","candidate":"s","candidate_sha256":d,"baseline_sha256":b}
        self.assertEqual(regression_gate.check(report,"r",60,now,**kwargs),1)
        with self.assertRaises(ValueError): regression_gate.check(report,"r",60,now,**(kwargs|{"candidate_sha256":"c"*64}))
        with self.assertRaises(ValueError): regression_gate.check(report,"r",60,now+timedelta(hours=2),**kwargs)
    def test_scheduler_continues_and_audits(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"CYBERFORGE_DB":d+"/db","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_ENV":"development","CYBERFORGE_WEBHOOKS_JSON":""}):
            store.create("a","Invalid","one");store.create("b","Valid","one")
            now=datetime.now(timezone.utc)
            store.change("a",lambda p:p.update(regression_plans=[{"enabled":True,"next_at":"invalid"}]))
            store.change("b",lambda p:p.update(retention_days=1,incidents=[{"state":"completed","completed_at":(now-timedelta(days=2)).isoformat()}]))
            self.assertEqual(scheduler.cycle(now),1)
            self.assertEqual(store.get("b")["incidents"],[])
            self.assertIn("retention",store.audit_events("b")[0]["operation"])
