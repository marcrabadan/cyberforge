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
            from unittest.mock import patch
            from fastapi.testclient import TestClient
            from cyberforge.api import app
            with patch.dict(os.environ, CYBERFORGE_TOKEN="x"*32, CYBERFORGE_ENV="development",
                            CYBERFORGE_PRINCIPALS_JSON="", CYBERFORGE_OIDC_ISSUER=""):
                with TestClient(app,headers={"Authorization":"Bearer "+"x"*32}) as c:
                    path = "/api/projects/"+ident
                    self.assertEqual(c.get(path).json()["snapshots"], [])
                    self.assertEqual(c.get(path+"/report?printable=true").json()["project_id"], ident)
            self.assertEqual(migrate(source,True)["inserted"],0)
            self.assertEqual(store.get(ident)["name"],"migration")
            with sqlite3.connect(source) as db:
                db.execute("UPDATE projects SET data=?",(json.dumps({"id":ident,"assets":[],"name":"different"}),))
            with self.assertRaises(ValueError): migrate(source,True)
            self.assertEqual(store.get(ident)["name"],"migration")

    def test_existing_v2_upgrade_interruption_and_retry(self):
        """Use an isolated schema so the suite's current DB stays usable."""
        import psycopg
        from psycopg.conninfo import make_conninfo
        from unittest.mock import patch
        from cyberforge import migrations
        schema = "upgrade_" + uuid4().hex
        dsn = os.environ["CYBERFORGE_DATABASE_URL"]
        with psycopg.connect(dsn, autocommit=True) as db:
            db.execute("CREATE SCHEMA " + schema)
            try:
                scoped = make_conninfo(dsn, options="-c search_path="+schema)
                with patch.dict(os.environ, CYBERFORGE_DATABASE_URL=scoped):
                    with patch.object(migrations, "MIGRATIONS", migrations.MIGRATIONS[:2]):
                        original = store.create("existing", "Upgrade", "shop", "operator")
                    interrupted = migrations.MIGRATIONS + ((migrations.LATEST+1, ("SELECT 1/0",)),)
                    with patch.object(migrations, "MIGRATIONS", interrupted):
                        with self.assertRaises(psycopg.errors.DivisionByZero):
                            store.initialize()
                    self.assertIsNone(db.execute("SELECT to_regclass(%s)",(schema+".scim_users",)).fetchone()[0])
                    self.assertEqual(db.execute("SELECT max(version) FROM "+schema+".schema_versions").fetchone()[0], 2)
                    store.initialize()
                    store.initialize()
                    with patch.dict(os.environ, CYBERFORGE_ENV="production"):
                        try:
                            store.ready()
                            self.assertEqual(store.get("existing"), original)
                            self.assertEqual(store.audit_events("existing")[0]["actor"], "operator")
                        finally:
                            store.close_pools()
            finally:
                db.execute("DROP SCHEMA " + schema + " CASCADE")

    def test_versioned_runtime_identity_overrides_uri_parameters(self):
        from psycopg.conninfo import conninfo_to_dict
        from cyberforge.model import store as model
        from cyberforge.twin import store as twin
        for module in (model, twin):
            dsn = module.app_dsn("postgresql://db/cf?user=owner&password=old&sslmode=verify-full", "a@b/c?d")
            parsed = conninfo_to_dict(dsn)
            self.assertEqual((parsed["user"],parsed["password"],parsed["sslmode"]),
                             (module.APP_ROLE, "a@b/c?d", "verify-full"))
