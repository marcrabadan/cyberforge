import os,unittest
from uuid import uuid4
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from cyberforge import store,access

@unittest.skipUnless(os.getenv("CYBERFORGE_DATABASE_URL"),"PostgreSQL not configured")
class ProductionPostgresTest(unittest.TestCase):
    def test_scoped_list_and_limits(self):
        store.initialize()
        tenant=uuid4().hex; other=uuid4().hex
        one=uuid4().hex; two=uuid4().hex
        with patch.dict(os.environ,{"CYBERFORGE_ENV":"production"}):
            store.ready()
            store.create(one,"A",tenant,"operator")
            store.create(two,"B",other,"operator")
            self.assertEqual([x["id"] for x in store.list_projects(tenant)],[one])
            self.assertEqual(store.project_tenant(two),other)
            actor=access.Principal("operator",tenant,"editor")
            store.change(one,lambda p:p.update(name="New"),audit_actor=actor,audit_operation="PATCH test")
            self.assertEqual(len(store.audit_events(one)),2)
            with patch("cyberforge.store.time.time",return_value=600):
                with ThreadPoolExecutor(max_workers=4) as pool:
                    results=list(pool.map(lambda _:store.allow_request(tenant,"operator","POST"),range(40)))
                self.assertEqual(sum(results),30)
