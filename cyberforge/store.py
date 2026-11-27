"""SQLite for local use; PostgreSQL for multi-process deployments."""
import json
import os
import sqlite3
from contextlib import contextmanager

def path():
    return os.environ.get("CYBERFORGE_DB", "cyberforge.db")

def postgres():
    return bool(os.environ.get("CYBERFORGE_DATABASE_URL"))

class Connection:
    def __init__(self, db, pg):
        self.db, self.pg = db, pg
    def execute(self, query, args=()):
        if self.pg:
            query = query.replace("?", "%s")
        return self.db.execute(query, args)

@contextmanager
def connection():
    pg = postgres()
    if pg:
        import psycopg
        db = psycopg.connect(os.environ["CYBERFORGE_DATABASE_URL"], connect_timeout=5)
    else:
        db = sqlite3.connect(path(), timeout=10)
    try:
        conn = Connection(db, pg)
        if pg:
            # Serialize schema bootstrap across API and controller.
            conn.execute("SELECT pg_advisory_xact_lock(20481913)")
        conn.execute("CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
        db.commit()
        yield conn
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

def create(id, name, tenant="default", actor=None):
    p = {"id": id, "name": name, "assets": [], "relationships": [], "advisories": [], "snapshots": {}, "simulations": [], "labs": [], "evidence": [], "intelligence": {}, "tenant": tenant, "components": [], "audit": []}
    if actor:
        from datetime import datetime, timezone
        p["audit"].append({"at":datetime.now(timezone.utc).isoformat(),"actor":actor,"operation":"POST /api/projects"})
    with connection() as db:
        db.execute("INSERT INTO projects VALUES (?,?)", (id, json.dumps(p)))
    return p

def list_projects():
    with connection() as db:
        return [{"id": p["id"], "name": p["name"], "tenant": p.get("tenant","default")} for (raw,) in db.execute("SELECT data FROM projects ORDER BY id") for p in [json.loads(raw)]]

def get(id):
    with connection() as db:
        row = db.execute("SELECT data FROM projects WHERE id=?", (id,)).fetchone()
        if row is None:
            raise KeyError(id)
        return json.loads(row[0])

def change(id, fn):
    with connection() as db:
        if not db.pg:
            db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT data FROM projects WHERE id=?" + (" FOR UPDATE" if db.pg else ""), (id,)).fetchone()
        if row is None:
            raise KeyError(id)
        p = json.loads(row[0])
        result = fn(p)
        db.execute("UPDATE projects SET data=? WHERE id=?", (json.dumps(p), id))
        return result
