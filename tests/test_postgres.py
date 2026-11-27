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
