"""SQLite for local use; PostgreSQL for multi-process deployments."""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
import time
import hashlib
from . import settings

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
def connection(initialize=False):
    pg = postgres()
    if pg:
        import psycopg
        db = psycopg.connect(os.environ["CYBERFORGE_DATABASE_URL"], connect_timeout=5)
    else:
        db = sqlite3.connect(path(), timeout=10)
    try:
        conn = Connection(db, pg)
        if initialize or not settings.production():
            if pg:
                conn.execute("SELECT pg_advisory_xact_lock(20481913)")
            conn.execute("CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
            conn.execute("CREATE TABLE IF NOT EXISTS audit_events (project_id TEXT NOT NULL, event_id TEXT PRIMARY KEY, actor TEXT NOT NULL, tenant TEXT NOT NULL, operation TEXT NOT NULL, created TEXT NOT NULL)")
            conn.execute("CREATE INDEX IF NOT EXISTS audit_project_idx ON audit_events(project_id,created)")
            conn.execute("CREATE TABLE IF NOT EXISTS request_limits (subject TEXT NOT NULL, window_id BIGINT NOT NULL, count INTEGER NOT NULL, PRIMARY KEY(subject,window_id))")
            db.commit()
        yield conn
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

def ready():
    with connection() as db:
        db.execute("SELECT 1 FROM projects LIMIT 1").fetchone()
        db.execute("SELECT 1 FROM audit_events LIMIT 1").fetchone()
        db.execute("SELECT 1 FROM request_limits LIMIT 1").fetchone()

def initialize():
    with connection(initialize=True):
        pass

def append_audit(db,pid,actor,tenant,operation):
    from uuid import uuid4
    db.execute("INSERT INTO audit_events VALUES (?,?,?,?,?,?)",(pid,uuid4().hex,actor,tenant,operation,datetime.now(timezone.utc).isoformat()))

def audit_events(pid):
    with connection() as db:
        rows=db.execute("SELECT actor,tenant,operation,created FROM audit_events WHERE project_id=? ORDER BY created DESC LIMIT 2000",(pid,)).fetchall()
        return [{"actor":a,"tenant":t,"operation":o,"at":c} for a,t,o,c in rows]

def allow_request(tenant,user,method):
    window=int(time.time())//60
    category="read" if method in ("GET","HEAD","OPTIONS") else "write"
    subject=hashlib.sha256(json.dumps([tenant,user,category]).encode()).hexdigest()
    limit=120 if category=="read" else 30
    with connection() as db:
        row=db.execute("INSERT INTO request_limits VALUES (?,?,1) ON CONFLICT(subject,window_id) DO UPDATE SET count=request_limits.count+1 RETURNING count",(subject,window)).fetchone()
        db.execute("DELETE FROM request_limits WHERE subject=? AND window_id<?",(subject,window-2))
        return row[0]<=limit

def create(id, name, tenant="default", actor=None):
    p = {"id": id, "name": name, "assets": [], "relationships": [], "advisories": [], "snapshots": {}, "simulations": [], "labs": [], "evidence": [], "intelligence": {}, "tenant": tenant, "components": [], "audit": []}
    if actor:
        from datetime import datetime, timezone
        p["audit"].append({"at":datetime.now(timezone.utc).isoformat(),"actor":actor,"operation":"POST /api/projects"})
    with connection() as db:
        if db.pg: db.execute("SELECT pg_advisory_xact_lock(20481914)")
        else: db.execute("BEGIN IMMEDIATE")
        if settings.production():
            count=db.execute("SELECT COUNT(*) FROM projects WHERE COALESCE(data::jsonb->>'tenant','default')=?",(tenant,)).fetchone()[0]
            if count>=100: raise ValueError("Tenant project quota reached")
        db.execute("INSERT INTO projects VALUES (?,?)", (id, json.dumps(p)))
        if actor: append_audit(db,id,actor,tenant,"POST /api/projects")
    return p

def list_projects(tenant=None):
    with connection() as db:
        if db.pg:
            query="SELECT id,data::jsonb->>'name',COALESCE(data::jsonb->>'tenant','default'),data::jsonb->'project_acl' FROM projects"
            args=()
            if tenant is not None:
                query+=" WHERE COALESCE(data::jsonb->>'tenant','default')=?"
                args=(tenant,)
            return [{"id":i,"name":n,"tenant":t,"project_acl":acl} for i,n,t,acl in db.execute(query+" ORDER BY id",args)]
        return [{"id":p["id"],"name":p["name"],"tenant":p.get("tenant","default"),"project_acl":p.get("project_acl")} for (raw,) in db.execute("SELECT data FROM projects ORDER BY id") for p in [json.loads(raw)] if tenant is None or p.get("tenant","default")==tenant]

def project_access(id):
    with connection() as db:
        if db.pg:
            row=db.execute("SELECT COALESCE(data::jsonb->>'tenant','default'),data::jsonb->'project_acl' FROM projects WHERE id=?",(id,)).fetchone()
        else:
            raw=db.execute("SELECT data FROM projects WHERE id=?",(id,)).fetchone()
            p=json.loads(raw[0]) if raw else None
            row=(p.get("tenant","default"),p.get("project_acl")) if p else None
        if row is None: raise KeyError(id)
        return {"tenant":row[0],"project_acl":row[1]}

def project_tenant(id):
    with connection() as db:
        if db.pg:
            row=db.execute("SELECT COALESCE(data::jsonb->>'tenant','default') FROM projects WHERE id=?",(id,)).fetchone()
        else:
            raw=db.execute("SELECT data FROM projects WHERE id=?",(id,)).fetchone()
            row=(json.loads(raw[0]).get("tenant","default"),) if raw else None
        if row is None: raise KeyError(id)
        return row[0]

def get(id):
    with connection() as db:
        row = db.execute("SELECT data FROM projects WHERE id=?", (id,)).fetchone()
        if row is None:
            raise KeyError(id)
        return json.loads(row[0])

def change(id, fn, audit_actor=None, audit_operation=None):
    with connection() as db:
        if not db.pg:
            db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT data FROM projects WHERE id=?" + (" FOR UPDATE" if db.pg else ""), (id,)).fetchone()
        if row is None:
            raise KeyError(id)
        p = json.loads(row[0])
        result = fn(p)
        raw=json.dumps(p)
        if settings.production() and len(raw.encode())>64*1024*1024: raise ValueError("Project storage quota reached")
        db.execute("UPDATE projects SET data=? WHERE id=?", (raw, id))
        if audit_actor and audit_operation and not audit_operation.startswith("GET "):
            append_audit(db,id,audit_actor.user,audit_actor.tenant,audit_operation)
        return result
