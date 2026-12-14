"""PostgreSQL persistence for the twin slice: revisions, workspace-scoped blobs, runs, jobs and
results, with row-level security (contracts C2, C4, C13, C14; E02, E09, E11; spike R1).

Two identities, as TARGET_ARCHITECTURE requires: the *migration* identity owns the schema; the
*application* identity (`cf_twin_app`, no BYPASSRLS, not owner) is the only one the service uses.
Every application transaction binds exactly one workspace with `SET LOCAL cf.workspace`; RLS
policies compare each row's workspace with it, so a missing or wrong binding reads nothing.
Destructive garbage collection does not exist here: `gc_report` only reports.
"""
import contextlib
import os
import uuid
from urllib.parse import urlsplit, urlunsplit

from .canon import canon, digest
from .model import State

APP_ROLE = "cf_twin_app"
SCHEMA = """
CREATE SCHEMA IF NOT EXISTS twin;
CREATE TABLE IF NOT EXISTS twin.workspace(id text PRIMARY KEY, tenant text NOT NULL, deleted boolean NOT NULL DEFAULT false);
CREATE TABLE IF NOT EXISTS twin.grants(principal text NOT NULL, workspace text NOT NULL REFERENCES twin.workspace(id),
  role text NOT NULL CHECK (role IN ('viewer','editor')), PRIMARY KEY(principal, workspace));
CREATE TABLE IF NOT EXISTS twin.blob(workspace text NOT NULL, digest text NOT NULL, body jsonb NOT NULL, PRIMARY KEY(workspace, digest));
CREATE TABLE IF NOT EXISTS twin.revision(workspace text NOT NULL, id uuid NOT NULL, parent uuid, content_digest text NOT NULL,
  label text NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(), PRIMARY KEY(workspace, id),
  FOREIGN KEY (workspace, content_digest) REFERENCES twin.blob(workspace, digest));
CREATE TABLE IF NOT EXISTS twin.head(workspace text NOT NULL, branch text NOT NULL, revision uuid NOT NULL, PRIMARY KEY(workspace, branch));
CREATE TABLE IF NOT EXISTS twin.staging(workspace text NOT NULL, id uuid NOT NULL, state text NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(), PRIMARY KEY(workspace, id));
CREATE TABLE IF NOT EXISTS twin.pin(workspace text NOT NULL, revision uuid NOT NULL, reader text NOT NULL, PRIMARY KEY(workspace, revision, reader));
CREATE TABLE IF NOT EXISTS twin.run(workspace text NOT NULL, id uuid NOT NULL, actor text NOT NULL, plan jsonb NOT NULL,
  state text NOT NULL CHECK (state IN ('RUNNING','COMPLETED','CANCELLED','ERROR')), sealed jsonb, epoch int NOT NULL DEFAULT 0,
  PRIMARY KEY(workspace, id));
CREATE TABLE IF NOT EXISTS twin.job(workspace text NOT NULL, id uuid NOT NULL, run uuid NOT NULL, question text NOT NULL, epoch int NOT NULL,
  payload jsonb NOT NULL, state text NOT NULL CHECK (state IN ('QUEUED','CLAIMED','DONE')), attempt int NOT NULL DEFAULT 0,
  lease_until timestamptz, owner text, actor text NOT NULL, PRIMARY KEY(workspace, id), UNIQUE(workspace, run, question, epoch));
CREATE TABLE IF NOT EXISTS twin.result(workspace text NOT NULL, run uuid NOT NULL, question text NOT NULL, epoch int NOT NULL,
  verdict text NOT NULL, digest text, witness text, evaluated int NOT NULL, total int NOT NULL, attempt int NOT NULL,
  body jsonb, PRIMARY KEY(workspace, run, question, epoch));
ALTER TABLE twin.result ADD COLUMN IF NOT EXISTS scope_proof text;
CREATE TABLE IF NOT EXISTS twin.conflict(workspace text NOT NULL, run uuid NOT NULL, question text NOT NULL, PRIMARY KEY(workspace, run, question));
CREATE TABLE IF NOT EXISTS twin.event_log(workspace text NOT NULL, run uuid NOT NULL, seq bigserial, what text NOT NULL, question text,
  PRIMARY KEY(workspace, run, seq));
CREATE TABLE IF NOT EXISTS twin.run_envelope(workspace text NOT NULL, run uuid NOT NULL, envelope jsonb NOT NULL,
  PRIMARY KEY(workspace, run));
CREATE TABLE IF NOT EXISTS twin.engine_cache(workspace text NOT NULL, key text NOT NULL, body jsonb NOT NULL, run uuid NOT NULL,
  attempt int NOT NULL, PRIMARY KEY(workspace, key));
CREATE TABLE IF NOT EXISTS twin.change(workspace text NOT NULL, id uuid NOT NULL, branch text NOT NULL, base_branch text NOT NULL,
  base_revision uuid NOT NULL, candidate_revision uuid, run uuid, profile jsonb NOT NULL, state text NOT NULL, author text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(), PRIMARY KEY(workspace, id));
CREATE TABLE IF NOT EXISTS twin.decision(workspace text NOT NULL, id uuid NOT NULL, change uuid NOT NULL,
  kind text NOT NULL CHECK (kind IN ('approval','risk_acceptance','recorded')), binding jsonb NOT NULL, actor text NOT NULL,
  role text NOT NULL, reason text, accepted_checks jsonb, expires_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(), PRIMARY KEY(workspace, id));
CREATE TABLE IF NOT EXISTS twin.audit(workspace text NOT NULL, seq bigserial, actor text NOT NULL, action text NOT NULL, detail text,
  PRIMARY KEY(workspace, seq));
CREATE TABLE IF NOT EXISTS twin.outbox(workspace text NOT NULL, id uuid NOT NULL, seq bigserial, type text NOT NULL, data jsonb NOT NULL,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','sending','sent','failed')), attempts int NOT NULL DEFAULT 0,
  next_at timestamptz NOT NULL DEFAULT clock_timestamp(), lease uuid, lease_until timestamptz, last_error text,
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(), delivered_at timestamptz, PRIMARY KEY(workspace, id));
CREATE INDEX IF NOT EXISTS outbox_due ON twin.outbox(workspace, status, seq);
"""
AUDIT_COLUMNS = ("request_id", "tenant", "entity", "change_set", "revision", "run")
RLS_TABLES = ["blob", "revision", "head", "staging", "pin", "run", "job", "result", "conflict", "event_log", "audit", "run_envelope", "engine_cache", "change", "decision", "outbox"]


class HeadMoved(Exception):
    pass


class NotFound(Exception):
    """Raised for missing *and* unauthorized objects alike, so the two are indistinguishable."""


def app_dsn(owner_dsn, password):
    u = urlsplit(owner_dsn)
    host = u.hostname + (f":{u.port}" if u.port else "")
    return urlunsplit((u.scheme, f"{APP_ROLE}:{password}@{host}", u.path, u.query, u.fragment))


def migrate(owner_dsn, app_password):
    """Run as the migration identity. Idempotent."""
    import psycopg
    with psycopg.connect(owner_dsn, autocommit=True) as c:
        c.execute(SCHEMA)
        exists = c.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (APP_ROLE,)).fetchone()
        if not exists:
            from psycopg import sql
            c.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE PASSWORD {}")
                      .format(sql.Identifier(APP_ROLE), sql.Literal(app_password)))
        c.execute(f"GRANT USAGE ON SCHEMA twin TO {APP_ROLE}")
        c.execute(f"GRANT SELECT ON twin.workspace, twin.grants TO {APP_ROLE}")
        # Track O-1 (AC-O.1): the directory tables are scoped too, so a runtime query without a workspace setting
        # sees no workspace, tenant or grant. The runtime role only reads them, always inside a workspace
        # transaction; the migration identity (owner) administers them unrestricted.
        for t, col in (("workspace", "id"), ("grants", "workspace")):
            c.execute(f"ALTER TABLE twin.{t} ENABLE ROW LEVEL SECURITY")
            c.execute(f"DROP POLICY IF EXISTS ws ON twin.{t}")
            c.execute(f"CREATE POLICY ws ON twin.{t} FOR SELECT USING ({col} = current_setting('cf.workspace', true))")
        for t in RLS_TABLES:
            c.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON twin.{t} TO {APP_ROLE}")
            c.execute(f"ALTER TABLE twin.{t} ENABLE ROW LEVEL SECURITY")
            c.execute(f"ALTER TABLE twin.{t} FORCE ROW LEVEL SECURITY")
            c.execute(f"DROP POLICY IF EXISTS ws ON twin.{t}")
            c.execute(f"CREATE POLICY ws ON twin.{t} USING (workspace = current_setting('cf.workspace', true)) "
                      f"WITH CHECK (workspace = current_setting('cf.workspace', true))")
        c.execute(f"GRANT USAGE ON ALL SEQUENCES IN SCHEMA twin TO {APP_ROLE}")
        for col in AUDIT_COLUMNS:
            c.execute(f"ALTER TABLE twin.audit ADD COLUMN IF NOT EXISTS {col} text")
        c.execute("ALTER TABLE twin.audit ADD COLUMN IF NOT EXISTS created_at timestamptz NOT NULL DEFAULT clock_timestamp()")
        # AC-1.26: the scheduled deliverer finds workspaces with due webhook events. The function returns workspace
        # ids only; every read and write of an event still happens inside that workspace's RLS-scoped transaction.
        # twin.outbox forces RLS even for its owner, so the function visits each workspace under that workspace's own
        # setting instead of reading across workspaces.
        c.execute("""CREATE OR REPLACE FUNCTION twin.outbox_due(at timestamptz, max_rows int) RETURNS SETOF text
            LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, twin AS $f$
            DECLARE w text; n int := 0; prev text := current_setting('cf.workspace', true);
            BEGIN
              FOR w IN SELECT id FROM twin.workspace WHERE NOT deleted ORDER BY id LOOP
                EXIT WHEN n >= max_rows;
                PERFORM set_config('cf.workspace', w, true);
                IF EXISTS (SELECT 1 FROM twin.outbox o WHERE o.workspace = w AND
                           ((o.status = 'pending' AND o.next_at <= at) OR (o.status = 'sending' AND o.lease_until <= at))) THEN
                  n := n + 1;
                  RETURN NEXT w;
                END IF;
              END LOOP;
              PERFORM set_config('cf.workspace', coalesce(prev, ''), true);
            END $f$""")
        c.execute("REVOKE ALL ON FUNCTION twin.outbox_due(timestamptz, int) FROM PUBLIC")
        c.execute(f"GRANT EXECUTE ON FUNCTION twin.outbox_due(timestamptz, int) TO {APP_ROLE}")
        # AC-1.27: the runtime role appends audit rows and decisions; it can never rewrite or delete them.
        for t in ("audit", "decision"):
            c.execute(f"REVOKE UPDATE, DELETE, TRUNCATE ON twin.{t} FROM {APP_ROLE}")


class Twin:
    """Application-side access. Every call names its workspace; nothing reads across workspaces."""

    def __init__(self, dsn_app, pool_size=4):
        from psycopg_pool import ConnectionPool
        self.pool = ConnectionPool(dsn_app, min_size=1, max_size=pool_size, open=True,
                                   kwargs={"autocommit": False})

    def close(self):
        self.pool.close()

    @contextlib.contextmanager
    def tx(self, workspace):
        if not isinstance(workspace, str) or not workspace:
            raise NotFound("workspace")
        with self.pool.connection() as c:
            with c.transaction():
                c.execute("SELECT set_config('cf.workspace', %s, true)", (workspace,))
                yield c

    # ---- content and revisions (E02) ------------------------------------------------------
    def _put_blob(self, c, ws, body):
        d = digest(body)
        c.execute("INSERT INTO twin.blob(workspace, digest, body) VALUES (%s,%s,%s::jsonb) ON CONFLICT DO NOTHING",
                  (ws, d, canon(body)))
        return d

    def head(self, ws, branch="main"):
        with self.tx(ws) as c:
            r = c.execute("SELECT revision FROM twin.head WHERE workspace=%s AND branch=%s", (ws, branch)).fetchone()
            return str(r[0]) if r else None

    def commit(self, ws, state, label, *, expected_head, branch="main", staging=None):
        """Compare-and-set on the branch head; content is reused by digest within the workspace."""
        rid = uuid.uuid4()
        with self.tx(ws) as c:
            row = c.execute("SELECT revision FROM twin.head WHERE workspace=%s AND branch=%s FOR UPDATE", (ws, branch)).fetchone()
            current = str(row[0]) if row else None
            if current != expected_head:
                raise HeadMoved(current)
            d = self._put_blob(c, ws, state.content())
            c.execute("INSERT INTO twin.revision(workspace,id,parent,content_digest,label) VALUES (%s,%s,%s,%s,%s)",
                      (ws, rid, expected_head, d, label))
            if row:
                c.execute("UPDATE twin.head SET revision=%s WHERE workspace=%s AND branch=%s", (rid, ws, branch))
            else:
                c.execute("INSERT INTO twin.head(workspace,branch,revision) VALUES (%s,%s,%s)", (ws, branch, rid))
            if staging:
                c.execute("UPDATE twin.staging SET state='COMMITTED' WHERE workspace=%s AND id=%s", (ws, staging))
        return str(rid)

    def read(self, ws, revision):
        with self.tx(ws) as c:
            r = c.execute("SELECT b.body FROM twin.revision r JOIN twin.blob b ON b.workspace=r.workspace AND b.digest=r.content_digest "
                          "WHERE r.workspace=%s AND r.id=%s", (ws, revision)).fetchone()
        if not r:
            raise NotFound("revision")
        return State.from_content(r[0])

    def revision(self, ws, revision):
        with self.tx(ws) as c:
            r = c.execute("SELECT id, parent, content_digest, label FROM twin.revision WHERE workspace=%s AND id=%s", (ws, revision)).fetchone()
        if not r:
            raise NotFound("revision")
        return {"id": str(r[0]), "parent": str(r[1]) if r[1] else None, "content_digest": r[2], "label": r[3]}

    def ancestry(self, ws, revision):
        out = []
        while revision:
            r = self.revision(ws, revision); out.append(r["id"]); revision = r["parent"]
        return out

    @contextlib.contextmanager
    def staged(self, ws):
        """A staged import: either it commits through `commit(..., staging=id)` or it is ABANDONED."""
        sid = uuid.uuid4()
        with self.tx(ws) as c:
            c.execute("INSERT INTO twin.staging(workspace,id,state) VALUES (%s,%s,'STAGED')", (ws, sid))
        try:
            yield str(sid)
        except BaseException:
            with self.tx(ws) as c:
                c.execute("UPDATE twin.staging SET state='ABANDONED' WHERE workspace=%s AND id=%s AND state='STAGED'", (ws, sid))
            raise

    def staging_state(self, ws, sid):
        with self.tx(ws) as c:
            r = c.execute("SELECT state FROM twin.staging WHERE workspace=%s AND id=%s", (ws, sid)).fetchone()
        return r[0] if r else None

    def pin(self, ws, revision, reader):
        with self.tx(ws) as c:
            c.execute("INSERT INTO twin.pin VALUES (%s,%s,%s) ON CONFLICT DO NOTHING", (ws, revision, reader))

    def gc_report(self, ws):
        """Report-only collector (TARGET_ARCHITECTURE §6.4): lists, never deletes."""
        with self.tx(ws) as c:
            blobs = {r[0] for r in c.execute("SELECT digest FROM twin.blob WHERE workspace=%s", (ws,))}
            heads = {r[0] for r in c.execute("SELECT r.content_digest FROM twin.head h JOIN twin.revision r ON r.workspace=h.workspace AND r.id=h.revision WHERE h.workspace=%s", (ws,))}
            pinned = {r[0] for r in c.execute("SELECT r.content_digest FROM twin.pin p JOIN twin.revision r ON r.workspace=p.workspace AND r.id=p.revision WHERE p.workspace=%s", (ws,))}
            history = {r[0] for r in c.execute("SELECT content_digest FROM twin.revision WHERE workspace=%s", (ws,))}
        return {"blobs": len(blobs), "referenced_by_head": sorted(heads), "pinned": sorted(pinned),
                "historical_only": sorted(history - heads - pinned), "unreferenced": sorted(blobs - history),
                "deleted": 0, "mode": "report-only"}

    def audit(self, ws, actor, action, detail=""):
        with self.tx(ws) as c:
            c.execute("INSERT INTO twin.audit(workspace, actor, action, detail) VALUES (%s,%s,%s,%s)", (ws, actor, action, detail))


def owner_admin(owner_dsn):
    import psycopg
    return psycopg.connect(owner_dsn, autocommit=True)


def default_dsns():
    owner = os.environ.get("CYBERFORGE_DATABASE_URL")
    pw = os.environ.get("CYBERFORGE_TWIN_APP_PASSWORD", "twin-app-ci-only")
    return owner, (app_dsn(owner, pw) if owner else None), pw
