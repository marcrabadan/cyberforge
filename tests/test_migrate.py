import json
import os
import sqlite3
import tempfile
import unittest
from uuid import uuid4
from cyberforge.migrate import migrate
from cyberforge import store

@unittest.skipUnless(os.getenv("CYBERFORGE_DATABASE_URL"),"PostgreSQL not configured")
class MigrationTest(unittest.TestCase):
    def test_atomic_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            source=d+"/source.db"; ident=uuid4().hex
            with sqlite3.connect(source) as db:
                db.execute("CREATE TABLE projects(id TEXT PRIMARY KEY,data TEXT NOT NULL)")
                db.execute("INSERT INTO projects VALUES (?,?)",(ident,json.dumps({"id":ident,"assets":[],"name":"migration"})))
            self.assertFalse(migrate(source)["applied"])
            self.assertEqual(migrate(source,True)["inserted"],1)
            self.assertEqual(migrate(source,True)["inserted"],0)
            self.assertEqual(store.get(ident)["name"],"migration")
            with sqlite3.connect(source) as db:
                db.execute("UPDATE projects SET data=?",(json.dumps({"id":ident,"assets":[],"name":"different"}),))
            with self.assertRaises(ValueError): migrate(source,True)
            self.assertEqual(store.get(ident)["name"],"migration")
