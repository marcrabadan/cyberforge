import os,tempfile,unittest,time
from unittest.mock import patch
from fastapi.testclient import TestClient
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from cyberforge import access,settings,store
from cyberforge.api import app

class ProductionTest(unittest.TestCase):
    def test_fail_closed(self):
        with patch.dict(os.environ,{"CYBERFORGE_ENV":"production","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_TOKEN":""}):
            with self.assertRaises(ValueError): settings.validate()
    def test_oidc_signature_and_tenant_admin(self):
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        now=int(time.time())
        payload={"sub":"user-a","iss":"https://issuer.example","aud":"cyberforge","iat":now,"exp":now+60,"token_use":"access","cf_tenant":"a","cf_role":"admin"}
        class Key:
            def get_signing_key_from_jwt(self,token):
                from types import SimpleNamespace
                return SimpleNamespace(key=key.public_key())
        with patch.dict(os.environ,{"CYBERFORGE_OIDC_ISSUER":payload["iss"],"CYBERFORGE_OIDC_AUDIENCE":"cyberforge","CYBERFORGE_OIDC_JWKS_URL":"https://issuer.example/jwks","CYBERFORGE_TOKEN":"x"*32}),patch("cyberforge.oidc.client",return_value=Key()):
            def sign(p): return "Bearer "+jwt.encode(p,key,algorithm="RS256",headers={"kid":"one"})
            principal=access.authenticate(sign(payload))
            self.assertTrue(access.permits(principal,{"tenant":"a"}))
            self.assertFalse(access.permits(principal,{"tenant":"b"}))
            self.assertIsNone(access.authenticate(sign(payload|{"aud":"wrong"})))
            self.assertIsNone(access.authenticate(sign(payload|{"token_use":"id"})))
            self.assertIsNone(access.authenticate(sign(payload|{"exp":now-120})))
            self.assertIsNone(access.authenticate("Bearer "+"x"*32))
    def test_body_limit_and_audit(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"CYBERFORGE_DB":d+"/db","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_ENV":"development","CYBERFORGE_OIDC_ISSUER":"","CYBERFORGE_PRINCIPALS_JSON":"","CYBERFORGE_TOKEN":"x"*32}):
            c=TestClient(app,headers={"Authorization":"Bearer "+"x"*32})
            self.assertEqual(c.get("/ready").status_code,200)
            self.assertEqual(c.post("/api/projects",content=b"x"*(4*1024*1024+1)).status_code,413)
            r=c.post("/api/projects",json={"name":"Test"})
            self.assertEqual(r.status_code,201)
            self.assertTrue(r.headers.get("x-request-id"))
            pid=r.json()["id"]
            self.assertEqual(c.post("/api/projects/"+pid+"/snapshots").status_code,200)
            self.assertEqual(len(store.audit_events(pid)),2)
            with patch("cyberforge.store.time.time",return_value=120):
                for _ in range(30): self.assertTrue(store.allow_request("a","u","POST"))
                self.assertFalse(store.allow_request("a","u","POST"))
