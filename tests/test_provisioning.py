import os,tempfile,unittest,hashlib,json
from unittest.mock import patch
from fastapi.testclient import TestClient
from cyberforge.api import app
from cyberforge import provisioning,access,store
class ProvisioningTest(unittest.TestCase):
    def test_scoped_lifecycle_and_auth(self):
        token="s"*32;other="o"*32
        config={k:hashlib.sha256(t.encode()).hexdigest() for k,t in (("one",token),("two",other))}
        env={"CYBERFORGE_ENV":"development","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_SCIM_TOKENS_JSON":json.dumps(config)}
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,env|{"CYBERFORGE_DB":d+"/db"}):
            c=TestClient(app)
            def login(t): c.headers["Authorization"]="Bearer "+t
            login(token);path="/scim/v2/Users"
            data={"schemas":[provisioning.USER],"externalId":"subject-1","userName":"training-user","active":True}
            self.assertFalse(provisioning.allowed("one","subject-1"))
            self.assertEqual(c.post(path,json=data|{"roles":["admin"]}).status_code,400)
            r=c.post(path,json=data);self.assertEqual(r.status_code,201,r.text);ident=r.json()["id"]
            self.assertTrue(provisioning.allowed("one","subject-1"));self.assertFalse(provisioning.allowed("two","subject-1"))
            self.assertEqual(c.post(path,json=data).status_code,409)
            self.assertEqual(c.get(path,params={"filter":'externalId eq "subject-1"'}).json()["totalResults"],1)
            login(other);self.assertEqual(c.get(path+"/"+ident).status_code,404)
            login(token)
            self.assertEqual(c.put(path+"/"+ident,json=data|{"externalId":"another"}).status_code,400)
            patch_body={"schemas":[provisioning.PATCH],"Operations":[{"op":"replace","path":"active","value":False}]}
            self.assertEqual(c.patch(path+"/"+ident,json=patch_body).status_code,200)
            self.assertFalse(provisioning.allowed("one","subject-1"))
            with patch("cyberforge.access.authenticate",return_value=access.Principal("subject-1","one","editor")):
                self.assertEqual(c.get("/api/projects").status_code,403)
            self.assertEqual(c.patch(path+"/"+ident,json=patch_body|{"Operations":[{"op":"replace","path":"active","value":True}]}).status_code,200)
            with patch("cyberforge.access.authenticate",return_value=access.Principal("subject-1","one","editor")):
                self.assertEqual(c.get("/api/projects").status_code,200)
            self.assertEqual(c.delete(path+"/"+ident).status_code,204)
            self.assertEqual(c.get(path+"/"+ident).status_code,404)
            self.assertFalse(provisioning.allowed("one","subject-1"))
            self.assertTrue(provisioning.allowed("unconfigured","unknown"))
            self.assertGreaterEqual(len(store.audit_events("scim:one")),4)
