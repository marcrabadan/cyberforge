import os
import unittest
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from cyberforge import store

@unittest.skipUnless(os.getenv("CYBERFORGE_DATABASE_URL"),"PostgreSQL service not configured")
class PostgresTest(unittest.TestCase):
    def test_serialized_updates(self):
        key=uuid4().hex
        store.create(key,"Postgres")
        def update(i):
            store.change(key,lambda p:p["assets"].append({"asset_id":str(i)}))
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(update,range(12)))
        self.assertEqual(len(store.get(key)["assets"]),12)

    def test_api_migrates_once_then_reuses_pool(self):
        from unittest.mock import patch
        from fastapi.testclient import TestClient
        from cyberforge import migrations
        from cyberforge.api import app
        with patch.dict(os.environ, CYBERFORGE_ENV="development", CYBERFORGE_TOKEN="a"*32,
                        CYBERFORGE_PRINCIPALS_JSON="", CYBERFORGE_OIDC_ISSUER=""), \
                patch.object(migrations, "apply", wraps=migrations.apply) as apply:
            with TestClient(app,headers={"Authorization":"Bearer "+"a"*32}) as client:
                for path in ("/ready", "/api/projects", "/ready"):
                    self.assertEqual(client.get(path).status_code,200)
                apply.assert_called_once()
                active=store.pool()
                self.assertGreater(active.get_stats()["requests_num"],1)
            self.assertTrue(active.closed)
            with patch.dict(os.environ, CYBERFORGE_ENV="production"):
                try:
                    store.start_api()
                    apply.assert_called_once()
                finally:
                    store.close_pools()
