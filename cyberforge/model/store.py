"""PostgreSQL store for the versioned model (ADR-0002, ADR-0011; AC-1.1 – AC-1.3, AC-1.11, AC-1.12, AC-1.31).

* Entity versions, manifest pages and manifests are immutable and content-addressed, keyed by
  (workspace, digest): identical content is shared within a workspace and never across workspaces.
* A manifest is a two-level tree: entity keys hash into 256 buckets, each bucket is a page mapping
  entity key -> version digest, and the manifest lists its pages. Editing one entity rewrites one page
  and the root, not the whole model (Phase 4, E12 observation 1).
* Revisions are immutable history nodes. Each carries a ``revision_digest`` chained over its parent's
  digest, so tampering with stored history is detected by ``verify_chain``.
* Branches are pointers updated by compare-and-swap on the expected head.
* Change sets are the only write path. ``commit`` materializes one in a single transaction; database
  triggers refuse a model write outside materialization, and the application role has no UPDATE or
  DELETE on revisions.

Two identities: the migration identity owns the schema; the application identity (``cf_model_app``,
no BYPASSRLS, not owner) is the only one the service uses. Each transaction binds one workspace with
``SET LOCAL cf.workspace``; row-level security hides every other workspace."""
import contextlib
import hashlib
import os
import uuid
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit

from .canon import canon, digest
from . import entities as E
from . import provenance as P

APP_ROLE = "cf_model_app"
GC_LOCK = "model.gc:"
BUCKETS = 256
CONTENT = ["entity_version", "manifest_page", "manifest", "revision", "branch", "change_set"]
SCHEMA = """
CREATE SCHEMA IF NOT EXISTS model;
CREATE TABLE IF NOT EXISTS model.workspace(id text PRIMARY KEY, tenant text NOT NULL);
CREATE TABLE IF NOT EXISTS model.entity_version(workspace text NOT NULL REFERENCES model.workspace(id), digest text NOT NULL,
  body jsonb NOT NULL, PRIMARY KEY(workspace, digest));
CREATE TABLE IF NOT EXISTS model.manifest_page(workspace text NOT NULL REFERENCES model.workspace(id), digest text NOT NULL,
  entries jsonb NOT NULL, PRIMARY KEY(workspace, digest));
CREATE TABLE IF NOT EXISTS model.manifest(workspace text NOT NULL REFERENCES model.workspace(id), id text NOT NULL,
  pages jsonb NOT NULL, entity_count int NOT NULL, PRIMARY KEY(workspace, id));
CREATE TABLE IF NOT EXISTS model.change_set(workspace text NOT NULL REFERENCES model.workspace(id), id uuid NOT NULL,
  idempotency_key text NOT NULL, branch text NOT NULL, base_revision uuid, ops jsonb NOT NULL, author text NOT NULL,
  state text NOT NULL CHECK (state IN ('committed','empty')), created_at timestamptz NOT NULL,
  PRIMARY KEY(workspace, id), UNIQUE(workspace, idempotency_key));
CREATE TABLE IF NOT EXISTS model.revision(workspace text NOT NULL REFERENCES model.workspace(id), id uuid NOT NULL,
  parent uuid, manifest_id text NOT NULL, change_set uuid NOT NULL, author text NOT NULL, created_at timestamptz NOT NULL,
  revision_digest text NOT NULL, PRIMARY KEY(workspace, id),
  FOREIGN KEY (workspace, manifest_id) REFERENCES model.manifest(workspace, id),
  FOREIGN KEY (workspace, parent) REFERENCES model.revision(workspace, id),
  FOREIGN KEY (workspace, change_set) REFERENCES model.change_set(workspace, id));
CREATE TABLE IF NOT EXISTS model.branch(workspace text NOT NULL REFERENCES model.workspace(id), name text NOT NULL,
  head uuid NOT NULL, PRIMARY KEY(workspace, name), FOREIGN KEY (workspace, head) REFERENCES model.revision(workspace, id));
CREATE OR REPLACE FUNCTION model.only_materialization() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF coalesce(current_setting('cf.materializing', true), '') = '' THEN
    RAISE EXCEPTION 'model write outside change-set materialization on %', TG_TABLE_NAME USING ERRCODE = '42501';
  END IF;
  RETURN NEW;
END $$;
"""

class HeadMoved(Exception):
    """The branch head is not the expected one (HTTP 409)."""
    def __init__(self, current):
        super().__init__("Branch head moved")
        self.current = current

class NotFound(Exception):
    """Missing and unauthorized objects alike, so the two are indistinguishable."""

def app_dsn(owner_dsn, password):
    u = urlsplit(owner_dsn)
    host = u.hostname + (f":{u.port}" if u.port else "")
    return urlunsplit((u.scheme, f"{APP_ROLE}:{password}@{host}", u.path, u.query, u.fragment))

def migrate(owner_dsn, app_password):
    """Run as the migration identity. Idempotent."""
    import psycopg
    from psycopg import sql
    with psycopg.connect(owner_dsn, autocommit=True) as c:
        c.execute(SCHEMA)
        if not c.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (APP_ROLE,)).fetchone():
            c.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE PASSWORD {}")
                      .format(sql.Identifier(APP_ROLE), sql.Literal(app_password)))
        c.execute(f"GRANT USAGE ON SCHEMA model TO {APP_ROLE}")
        c.execute(f"GRANT SELECT ON model.workspace TO {APP_ROLE}")
        # Track O-1 (AC-O.1): no workspace or tenant is visible to the runtime role without a workspace setting.
        c.execute("ALTER TABLE model.workspace ENABLE ROW LEVEL SECURITY")
        c.execute("DROP POLICY IF EXISTS ws ON model.workspace")
        c.execute("CREATE POLICY ws ON model.workspace FOR SELECT USING (id = current_setting('cf.workspace', true))")
        for t in CONTENT:
            c.execute(f"REVOKE ALL ON model.{t} FROM {APP_ROLE}")
            c.execute(f"GRANT SELECT, INSERT ON model.{t} TO {APP_ROLE}")
            c.execute(f"ALTER TABLE model.{t} ENABLE ROW LEVEL SECURITY")
            c.execute(f"ALTER TABLE model.{t} FORCE ROW LEVEL SECURITY")
            c.execute(f"DROP POLICY IF EXISTS ws ON model.{t}")
            c.execute(f"CREATE POLICY ws ON model.{t} USING (workspace = current_setting('cf.workspace', true)) "
                      f"WITH CHECK (workspace = current_setting('cf.workspace', true))")
            c.execute(f"DROP TRIGGER IF EXISTS only_materialization ON model.{t}")
            c.execute(f"CREATE TRIGGER only_materialization BEFORE INSERT OR UPDATE ON model.{t} "
                      f"FOR EACH ROW EXECUTE FUNCTION model.only_materialization()")
        # The outcome of a committed change set is recorded on the change set itself, so an idempotent retry keeps
        # returning it even after retention collected the revision (slice 8).
        c.execute("ALTER TABLE model.change_set ADD COLUMN IF NOT EXISTS revision uuid")
        # The only mutable row is a branch pointer. Revisions, content and change sets are insert-only.
        c.execute(f"GRANT UPDATE (head) ON model.branch TO {APP_ROLE}")

def create_workspace(owner_dsn, workspace, tenant):
    import psycopg
    with psycopg.connect(owner_dsn, autocommit=True) as c:
        c.execute("INSERT INTO model.workspace(id, tenant) VALUES (%s,%s) ON CONFLICT DO NOTHING", (workspace, tenant))

def bucket(entity_key):
    return hashlib.sha256(entity_key.encode()).hexdigest()[:2]

def revision_digest(parent_digest, rid, manifest_id, change_set_digest, author, created_at):
    return digest({"parent": parent_digest, "id": str(rid), "manifest": manifest_id, "change_set": change_set_digest,
                   "author": author, "created_at": created_at})

class ModelStore:
    """Application-side access. Every call names its workspace; nothing reads across workspaces."""

    def __init__(self, dsn_app, pool_size=8):
        from psycopg_pool import ConnectionPool
        self.pool = ConnectionPool(dsn_app, min_size=1, max_size=pool_size, open=True, kwargs={"autocommit": False})

    def close(self):
        self.pool.close()

    @contextlib.contextmanager
    def tx(self, workspace, materializing=None):
        if not isinstance(workspace, str) or not workspace:
            raise NotFound("workspace")
        with self.pool.connection() as c:
            with c.transaction():
                c.execute("SELECT set_config('cf.workspace', %s, true)", (workspace,))
                if materializing:
                    c.execute("SELECT set_config('cf.materializing', %s, true)", (str(materializing),))
                yield c

    # ---- reads ---------------------------------------------------------------------------
    def head(self, ws, branch="main"):
        with self.tx(ws) as c:
            r = c.execute("SELECT head FROM model.branch WHERE workspace=%s AND name=%s", (ws, branch)).fetchone()
        return str(r[0]) if r else None

    def revision(self, ws, rid):
        with self.tx(ws) as c:
            return self._revision(c, ws, rid)

    def _revision(self, c, ws, rid):
        try:
            rid = uuid.UUID(str(rid))
        except ValueError:
            raise NotFound("revision") from None
        r = c.execute("SELECT id, parent, manifest_id, change_set, author, created_at, revision_digest FROM model.revision "
                      "WHERE workspace=%s AND id=%s", (ws, rid)).fetchone()
        if not r:
            raise NotFound("revision")
        return {"id": str(r[0]), "parent": str(r[1]) if r[1] else None, "manifest_id": r[2], "change_set": str(r[3]),
                "author": r[4], "created_at": r[5].isoformat(), "revision_digest": r[6]}

    def _pages(self, c, ws, manifest_id):
        if manifest_id is None:
            return {}
        row = c.execute("SELECT pages FROM model.manifest WHERE workspace=%s AND id=%s", (ws, manifest_id)).fetchone()
        return row[0] if row else {}

    def _entries(self, c, ws, pages):
        if not pages:
            return {}
        rows = c.execute("SELECT entries FROM model.manifest_page WHERE workspace=%s AND digest = ANY(%s)", (ws, list(pages.values()))).fetchall()
        out = {}
        for (entries,) in rows:
            out.update(entries)
        return out

    def _bodies(self, c, ws, versions):
        if not versions:
            return {}
        rows = c.execute("SELECT digest, body FROM model.entity_version WHERE workspace=%s AND digest = ANY(%s)", (ws, list(set(versions.values())))).fetchall()
        by = dict(rows)
        return {k: by[v] for k, v in versions.items()}

    def read(self, ws, rid):
        """Entities of a revision, by key."""
        with self.tx(ws) as c:
            rev = self._revision(c, ws, rid)
            return self._bodies(c, ws, self._entries(c, ws, self._pages(c, ws, rev["manifest_id"])))

    def manifest_entries(self, ws, manifest_id):
        with self.tx(ws) as c:
            return self._entries(c, ws, self._pages(c, ws, manifest_id))

    def ancestry(self, ws, rid):
        out = []
        while rid:
            r = self.revision(ws, rid); out.append(r["id"]); rid = r["parent"]
        return out

    def diff(self, ws, a, b, *, groups=False):
        """Entity-level diff between two revisions: added, removed and changed keys. With ``groups``, also the
        per-attribute-group values and provenance of every entity whose content or provenance differs (AC-1.24)."""
        with self.tx(ws) as c:
            ea = self._entries(c, ws, self._pages(c, ws, self._revision(c, ws, a)["manifest_id"]))
            eb = self._entries(c, ws, self._pages(c, ws, self._revision(c, ws, b)["manifest_id"]))
        out = {"added": sorted(set(eb) - set(ea)), "removed": sorted(set(ea) - set(eb)),
               "changed": sorted(k for k in set(ea) & set(eb) if ea[k] != eb[k])}
        if groups:
            pa, pb = self.provenance(ws, a), self.provenance(ws, b)
            keys = {k for k in set(ea) | set(eb) if ea.get(k) != eb.get(k) or pa.get(k) != pb.get(k)}
            with self.tx(ws) as c:
                ba = self._bodies(c, ws, {k: v for k, v in ea.items() if k in keys})
                bb = self._bodies(c, ws, {k: v for k, v in eb.items() if k in keys})
            out["groups"] = P.diff(ba, bb, pa, pb)
        return out

    def provenance(self, ws, rid):
        """{entity key: {attribute group: {"author", "via", "change_set", "revision", "at"}}} at revision ``rid``,
        derived from its ancestry (``model.provenance``). Only manifest pages that differ between a revision and its
        parent are read, and only the bodies of entities whose version differs."""
        chain = list(reversed(self.ancestry(ws, rid)))
        state, prev_pages = {}, {}
        with self.tx(ws) as c:
            for r in chain:
                rev = self._revision(c, ws, r)
                pages = self._pages(c, ws, rev["manifest_id"])
                moved = [b for b in set(prev_pages) | set(pages) if prev_pages.get(b) != pages.get(b)]
                if moved:
                    old = self._entries(c, ws, {b: prev_pages[b] for b in moved if b in prev_pages})
                    new = self._entries(c, ws, {b: pages[b] for b in moved if b in pages})
                    keys = {k for k in set(old) | set(new) if old.get(k) != new.get(k)}
                    before = self._bodies(c, ws, {k: v for k, v in old.items() if k in keys})
                    after = self._bodies(c, ws, {k: v for k, v in new.items() if k in keys})
                    cs = c.execute("SELECT ops, author FROM model.change_set WHERE workspace=%s AND id=%s",
                                   (ws, uuid.UUID(rev["change_set"]))).fetchone()
                    by_key = P.ops_by_key(cs[0] if cs else [])
                    stamp = {"author": rev["author"], "change_set": rev["change_set"], "revision": rev["id"], "at": rev["created_at"]}
                    for k in sorted(keys):
                        via = P.via_by_group(k, before.get(k), by_key.get(k, []), apply)
                        P.advance(state, k, before.get(k), after.get(k), stamp, via)
                prev_pages = pages
        return state

    def export(self, ws, rid):
        """A revision as a self-describing document: every entity with its attributes, its provenance and the
        provenance of each attribute group (AC-1.24). Entities are sorted by key, so two exports of one revision
        are identical."""
        with self.tx(ws) as c:
            rev = self._revision(c, ws, rid)
            bodies = self._bodies(c, ws, self._entries(c, ws, self._pages(c, ws, rev["manifest_id"])))
        groups = self.provenance(ws, rev["id"])
        return {"schema": "cyberforge/model-export/v1", "workspace": ws, "revision": rev["id"], "manifest_id": rev["manifest_id"],
                "entities": [{**bodies[k], "attribute_provenance": groups.get(k, {})} for k in sorted(bodies)]}

    def verify_chain(self, ws, rid):
        """Recompute every revision digest from the root to ``rid``. Returns the first bad revision, or None."""
        chain = list(reversed(self.ancestry(ws, rid)))
        with self.tx(ws) as c:
            previous = None
            for r in chain:
                rev = self._revision(c, ws, r)
                cs = c.execute("SELECT ops, author, branch, base_revision FROM model.change_set WHERE workspace=%s AND id=%s", (ws, uuid.UUID(rev["change_set"]))).fetchone()
                manifest = c.execute("SELECT pages FROM model.manifest WHERE workspace=%s AND id=%s", (ws, rev["manifest_id"])).fetchone()
                if cs is None or manifest is None or digest(manifest[0]) != rev["manifest_id"]:
                    return r
                cs_digest = digest({"ops": cs[0], "author": cs[1], "branch": cs[2], "base": str(cs[3]) if cs[3] else None})
                expected = revision_digest(previous, r, rev["manifest_id"], cs_digest, rev["author"], rev["created_at"])
                if expected != rev["revision_digest"] or rev["author"] != cs[1]:
                    return r
                previous = rev["revision_digest"]
        return None

    @contextlib.contextmanager
    def pinning(self, ws):
        """Hold the workspace's collector lock shared for the block: a caller that reads revisions and then records a
        pin elsewhere (a run envelope) cannot have the revisions collected in between (slice 8)."""
        with self.tx(ws) as c:
            c.execute("SELECT pg_advisory_xact_lock_shared(hashtextextended(%s, 0))", (GC_LOCK + ws,))
            yield

    @contextlib.contextmanager
    def hold(self, ws, branches):
        """Hold the writer lock of each branch (the lock ``commit`` and ``fork`` take) for the duration of the block, so
        no head among ``branches`` can move while a caller checks and records a decision against them. Locks are
        taken in sorted order, so two holders cannot deadlock. Yields {branch: head} read under the locks."""
        with self.tx(ws) as c:
            for b in sorted(set(branches)):
                c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("model.branch:" + ws + ":" + b,))
            heads = {}
            for b in sorted(set(branches)):
                r = c.execute("SELECT head FROM model.branch WHERE workspace=%s AND name=%s", (ws, b)).fetchone()
                heads[b] = str(r[0]) if r else None
            yield heads

    # ---- the write path ------------------------------------------------------------------
    def fork(self, ws, branch, revision):
        """Create ``branch`` pointing at an existing revision (a change branch starts from its base)."""
        with self.tx(ws, materializing=uuid.uuid4()) as c:
            c.execute("SELECT pg_advisory_xact_lock_shared(hashtextextended(%s, 0))", (GC_LOCK + ws,))
            self._revision(c, ws, revision)
            c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("model.branch:" + ws + ":" + branch,))
            if c.execute("SELECT 1 FROM model.branch WHERE workspace=%s AND name=%s", (ws, branch)).fetchone():
                raise HeadMoved(self.head(ws, branch))
            c.execute("INSERT INTO model.branch(workspace,name,head) VALUES (%s,%s,%s)", (ws, branch, uuid.UUID(str(revision))))
        return str(revision)

    def commit(self, ws, ops, *, author, expected_head, branch="main", idempotency_key=None, crash=None):
        """Materialize one change set in one transaction.

        Returns {"status": "committed", "revision", "manifest_id", ...} or {"status": "empty-change-set"}
        when the result equals the base manifest (no revision, no manifest, AC-1.1). Raises HeadMoved
        when the branch head is not ``expected_head`` (AC-1.2) and entities.ValidationFailed with
        entity-level errors when the prospective model is invalid. A retry with the same idempotency
        key returns the first outcome.

        ``crash`` is a test hook for AC-1.34: ``crash(point)`` is called at "after-content" (entity versions
        written), "mid-transaction" (revision inserted, branch not yet moved) and "before-commit"; raising
        there rolls the whole transaction back."""
        if not isinstance(ops, list) or not ops:
            raise E.ValidationFailed([{"entity": "*", "kind": "change_set", "error": "A change set needs at least one operation"}])
        E.admit(ops)
        P.validate_via(ops)
        idempotency_key = idempotency_key or str(uuid.uuid4())
        csid = uuid.uuid4()
        with self.tx(ws, materializing=csid) as c:
            # Binders hold the workspace's collector lock shared, so a sweep never deletes content that a
            # materialization is deduplicating onto (AC-1.53; model.retention takes it exclusively).
            c.execute("SELECT pg_advisory_xact_lock_shared(hashtextextended(%s, 0))", (GC_LOCK + ws,))
            # One writer per branch at a time, including the first commit, when no branch row exists to lock yet.
            c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("model.branch:" + ws + ":" + branch,))
            # Checked under the lock, so two overlapping retries with one key cannot both materialize.
            done = c.execute("SELECT cs.state, coalesce(cs.revision, r.id, cs.base_revision), cs.state = 'committed' AND r.id IS NULL "
                             "FROM model.change_set cs LEFT JOIN model.revision r "
                             "ON r.workspace=cs.workspace AND r.change_set=cs.id WHERE cs.workspace=%s AND cs.idempotency_key=%s",
                             (ws, idempotency_key)).fetchone()
            if done:
                out = {"status": "committed" if done[0] == "committed" else "empty-change-set", "revision": str(done[1]) if done[1] else None, "replayed": True}
                if done[2]:
                    out["collected"] = True   # the original revision, since removed by retention
                return out
            row = c.execute("SELECT head FROM model.branch WHERE workspace=%s AND name=%s FOR UPDATE", (ws, branch)).fetchone()
            current = str(row[0]) if row else None
            if current != expected_head:
                raise HeadMoved(current)
            base = self._revision(c, ws, current) if current else None
            pages = self._pages(c, ws, base["manifest_id"] if base else None)
            entries = self._entries(c, ws, pages)
            model = self._bodies(c, ws, entries)
            prospective = apply(model, ops)
            E.validate(prospective)
            new_entries = {k: digest(e) for k, e in prospective.items()}
            now = datetime.now(timezone.utc).isoformat()
            cs_body = {"ops": ops, "author": author, "branch": branch, "base": current}
            if new_entries == entries:
                c.execute("INSERT INTO model.change_set(workspace,id,idempotency_key,branch,base_revision,ops,author,state,created_at) "
                          "VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s,'empty',%s)", (ws, csid, idempotency_key, branch, current, canon(ops), author, now))
                return {"status": "empty-change-set", "revision": current, "manifest_id": base["manifest_id"] if base else None}
            for k, e in prospective.items():
                if entries.get(k) != new_entries[k]:
                    c.execute("INSERT INTO model.entity_version(workspace,digest,body) VALUES (%s,%s,%s::jsonb) ON CONFLICT DO NOTHING",
                              (ws, new_entries[k], canon(e)))
            if crash:
                crash("after-content")
            grouped = {}
            for k, v in new_entries.items():
                grouped.setdefault(bucket(k), {})[k] = v
            old_grouped = {}
            for k, v in entries.items():
                old_grouped.setdefault(bucket(k), {})[k] = v
            new_pages = {}
            for b, page in grouped.items():
                if old_grouped.get(b) == page and b in pages:
                    new_pages[b] = pages[b]
                    continue
                d = digest(page)
                c.execute("INSERT INTO model.manifest_page(workspace,digest,entries) VALUES (%s,%s,%s::jsonb) ON CONFLICT DO NOTHING", (ws, d, canon(page)))
                new_pages[b] = d
            manifest_id = digest(new_pages)
            c.execute("INSERT INTO model.manifest(workspace,id,pages,entity_count) VALUES (%s,%s,%s::jsonb,%s) ON CONFLICT DO NOTHING",
                      (ws, manifest_id, canon(new_pages), len(new_entries)))
            rid = uuid.uuid4()
            c.execute("INSERT INTO model.change_set(workspace,id,idempotency_key,branch,base_revision,ops,author,state,created_at,revision) "
                      "VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s,'committed',%s,%s)", (ws, csid, idempotency_key, branch, current, canon(ops), author, now, rid))
            # Read the change set back as stored, so the chain digest matches what verify_chain recomputes.
            stored = c.execute("SELECT ops FROM model.change_set WHERE workspace=%s AND id=%s", (ws, csid)).fetchone()[0]
            cs_digest = digest({"ops": stored, "author": author, "branch": branch, "base": current})
            created = c.execute("SELECT clock_timestamp()").fetchone()[0]
            rdig = revision_digest(base["revision_digest"] if base else None, rid, manifest_id, cs_digest, author, created.isoformat())
            c.execute("INSERT INTO model.revision(workspace,id,parent,manifest_id,change_set,author,created_at,revision_digest) "
                      "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", (ws, rid, current, manifest_id, csid, author, created, rdig))
            if crash:
                crash("mid-transaction")
            if row:
                c.execute("UPDATE model.branch SET head=%s WHERE workspace=%s AND name=%s", (rid, ws, branch))
            else:
                c.execute("INSERT INTO model.branch(workspace,name,head) VALUES (%s,%s,%s)", (ws, branch, rid))
            if crash:
                crash("before-commit")
        return {"status": "committed", "revision": str(rid), "manifest_id": manifest_id, "parent": current,
                "change_set": str(csid), "entities": len(new_entries)}

def apply(model, ops):
    """Prospective entities after the operations; raises ValidationFailed naming the operation."""
    out = dict(model)
    for n, op in enumerate(ops):
        try:
            kind = op.get("op")
            if kind == "put":
                e = E.normalize(op.get("entity") or {})
                out[E.key(e["kind"], e["id"])] = e
            elif kind in ("update", "remove"):
                k = E.key(str(op.get("kind")), str(op.get("id")))
                if k not in out:
                    raise ValueError(k + " does not exist")
                if kind == "remove":
                    del out[k]
                else:
                    cur = out[k]
                    out[k] = E.normalize({**cur, "attrs": {**cur["attrs"], **(op.get("attrs") or {})},
                                          "provenance": {**cur["provenance"], **(op.get("provenance") or {})}})
            else:
                raise ValueError("Unknown operation " + str(kind)[:20])
        except ValueError as e:
            if isinstance(e, E.ValidationFailed):
                raise
            raise E.ValidationFailed([{"entity": "op[" + str(n) + "]", "kind": "operation", "error": str(e)}]) from None
    return out

def default_dsns():
    owner = os.environ.get("CYBERFORGE_DATABASE_URL")
    pw = os.environ.get("CYBERFORGE_MODEL_APP_PASSWORD", "model-app-ci-only")
    return owner, (app_dsn(owner, pw) if owner else None), pw
