import json
import os
import sqlite3
from contextlib import contextmanager

def path():
    return os.environ.get("CYBERFORGE_DB", "cyberforge.db")

@contextmanager
def connection():
    db = sqlite3.connect(path(), timeout=10)
    try:
        db.execute("CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

def create(id, name):
    p = {"id": id, "name": name, "assets": [], "relationships": [], "advisories": [], "snapshots": {}, "simulations": [], "labs": [], "evidence": []}
    with connection() as db:
        db.execute("INSERT INTO projects VALUES (?,?)", (id, json.dumps(p)))
    return p

def list_projects():
    with connection() as db:
        return [{"id": p["id"], "name": p["name"]} for (raw,) in db.execute("SELECT data FROM projects ORDER BY id") for p in [json.loads(raw)]]

def get(id):
    with connection() as db:
        row = db.execute("SELECT data FROM projects WHERE id=?", (id,)).fetchone()
        if row is None:
            raise KeyError(id)
        return json.loads(row[0])

def change(id, fn):
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT data FROM projects WHERE id=?", (id,)).fetchone()
        if row is None:
            raise KeyError(id)
        p = json.loads(row[0])
        result = fn(p)
        db.execute("UPDATE projects SET data=? WHERE id=?", (json.dumps(p), id))
        return result
