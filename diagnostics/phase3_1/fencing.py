"""DATA-02 and ENG-01 reference model: generation-fenced publication and one terminal seal.

Contract (TARGET_ARCHITECTURE §6.2 and ADR-0006 as corrected in Project Phase 3.1):
  * Claiming a job increments its attempt number (the fencing generation).
  * Every visible write -- question result, run event, staged external effect, terminal seal --
    runs in one transaction that locks the job row and the run row and requires
    (job.attempt == caller attempt) AND (job.state == 'claimed') AND (run.state == 'RUNNING').
  * Each visible write carries a logical operation identity. An identical replay is idempotent;
    a different payload under the same identity is a conflict and changes nothing.
  * External effects are staged in an outbox row keyed by a stable effect ID; delivery reads the
    outbox, so a retried attempt can never create a second logical effect.
  * The terminal seal is a compare-and-set from RUNNING; the verdict is computed from committed
    rows inside the same transaction by verdict.aggregate().

Works on SQLite (BEGIN IMMEDIATE) and PostgreSQL (row locks). Each Store uses its own schema
or database file, so tests can run concurrently against one PostgreSQL server.
"""
import json
import sqlite3

from . import verdict as V

SCHEMA = [
    "CREATE TABLE jobs (id TEXT PRIMARY KEY, run_id TEXT NOT NULL, attempt INTEGER NOT NULL, state TEXT NOT NULL, worker TEXT)",
    "CREATE TABLE runs (id TEXT PRIMARY KEY, state TEXT NOT NULL, plan TEXT NOT NULL, sealed TEXT, next_seq INTEGER NOT NULL)",
    "CREATE TABLE results (run_id TEXT NOT NULL, question TEXT NOT NULL, verdict TEXT NOT NULL, witness TEXT, digest TEXT NOT NULL, attempt INTEGER NOT NULL, PRIMARY KEY (run_id, question))",
    "CREATE TABLE conflicts (run_id TEXT NOT NULL, question TEXT NOT NULL, PRIMARY KEY (run_id, question))",
    "CREATE TABLE events (run_id TEXT NOT NULL, seq INTEGER NOT NULL, logical_op TEXT NOT NULL, digest TEXT NOT NULL, attempt INTEGER NOT NULL, PRIMARY KEY (run_id, seq), UNIQUE (run_id, logical_op))",
    "CREATE TABLE outbox (effect_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, digest TEXT NOT NULL, attempt INTEGER NOT NULL, delivered INTEGER NOT NULL DEFAULT 0)",
]


class Store:
    def __init__(self, connect, postgres=False, schema=None):
        self.connect, self.pg, self.schema = connect, postgres, schema
        self.ph = "%s" if postgres else "?"

    # -- plumbing ------------------------------------------------------------------------------
    def conn(self):
        c = self.connect()
        if self.pg:
            c.autocommit = True
            if self.schema:
                c.execute(f"SET search_path TO {self.schema}")
        else:
            c.isolation_level = None
        return c

    def tx(self, c, sql_lock_rows):
        c.execute("BEGIN" if self.pg else "BEGIN IMMEDIATE")
        out = []
        for sql, args in sql_lock_rows:
            out.append(c.execute(self.q(sql + (" FOR UPDATE" if self.pg else "")), args).fetchone())
        return out

    def q(self, sql):
        return sql.replace("?", self.ph)

    def setup(self):
        c = self.conn()
        if self.pg and self.schema:
            c.execute(f"CREATE SCHEMA {self.schema}")
            c.execute(f"SET search_path TO {self.schema}")
        for s in SCHEMA:
            c.execute(s)
        c.close()

    def drop(self):
        if self.pg and self.schema:
            c = self.connect()
            c.autocommit = True
            c.execute(f"DROP SCHEMA {self.schema} CASCADE")
            c.close()

    # -- operations ------------------------------------------------------------------------------
    def create_run(self, run_id, job_id, plan):
        c = self.conn()
        payload = json.dumps([{"id": k.id, "gating": k.gating, "questions": list(k.questions),
                               "na": k.not_applicable_proof} for k in plan])
        c.execute(self.q("INSERT INTO runs VALUES (?, 'RUNNING', ?, NULL, 1)"), (run_id, payload))
        c.execute(self.q("INSERT INTO jobs VALUES (?, ?, 0, 'queued', NULL)"), (job_id, run_id))
        c.close()

    def claim(self, job_id, worker):
        """Claim a queued job or one whose lease expired. Returns the new attempt number or None."""
        c = self.conn()
        try:
            (row,) = self.tx(c, [("SELECT attempt, state FROM jobs WHERE id = ?", (job_id,))])
            if row[1] not in ("queued", "expired"):
                c.execute("ROLLBACK")
                return None
            attempt = row[0] + 1
            c.execute(self.q("UPDATE jobs SET attempt = ?, state = 'claimed', worker = ? WHERE id = ?"), (attempt, worker, job_id))
            c.execute("COMMIT")
            return attempt
        finally:
            c.close()

    def expire_lease(self, job_id):
        """Stands in for DB-clock lease expiry, so interleavings are deterministic."""
        c = self.conn()
        c.execute(self.q("UPDATE jobs SET state = 'expired' WHERE id = ? AND state = 'claimed'"), (job_id,))
        c.close()

    def _fenced(self, c, job_id, run_id, attempt):
        job, run = self.tx(c, [("SELECT attempt, state FROM jobs WHERE id = ?", (job_id,)),
                               ("SELECT state FROM runs WHERE id = ?", (run_id,))])
        if run[0] != "RUNNING":
            return "rejected:terminal"
        if job[0] != attempt or job[1] != "claimed":
            return "rejected:stale-attempt"
        return None

    def publish_result(self, job_id, attempt, run_id, question, verdict, digest, witness=None):
        c = self.conn()
        try:
            refusal = self._fenced(c, job_id, run_id, attempt)
            if refusal:
                c.execute("ROLLBACK")
                return refusal
            plan = json.loads(c.execute(self.q("SELECT plan FROM runs WHERE id = ?"), (run_id,)).fetchone()[0])
            if question not in {q for k in plan for q in k["questions"]}:
                c.execute("ROLLBACK")
                return "rejected:unplanned"
            if verdict == V.FAIL and not witness:
                c.execute("ROLLBACK")
                return "rejected:fail-without-witness"
            prior = c.execute(self.q("SELECT verdict, digest FROM results WHERE run_id = ? AND question = ?"), (run_id, question)).fetchone()
            if prior is None:
                c.execute(self.q("INSERT INTO results VALUES (?, ?, ?, ?, ?, ?)"), (run_id, question, verdict, witness, digest, attempt))
                outcome = "accepted"
            elif tuple(prior) == (verdict, digest):
                outcome = "duplicate"
            else:
                if not c.execute(self.q("SELECT 1 FROM conflicts WHERE run_id = ? AND question = ?"), (run_id, question)).fetchone():
                    c.execute(self.q("INSERT INTO conflicts VALUES (?, ?)"), (run_id, question))
                outcome = "conflict"
            c.execute("COMMIT")
            return outcome
        finally:
            c.close()

    def publish_event(self, job_id, attempt, run_id, logical_op, digest):
        c = self.conn()
        try:
            refusal = self._fenced(c, job_id, run_id, attempt)
            if refusal:
                c.execute("ROLLBACK")
                return refusal
            prior = c.execute(self.q("SELECT digest FROM events WHERE run_id = ? AND logical_op = ?"), (run_id, logical_op)).fetchone()
            if prior is not None:
                c.execute("COMMIT")
                return "duplicate" if prior[0] == digest else "conflict"
            seq = c.execute(self.q("SELECT next_seq FROM runs WHERE id = ?"), (run_id,)).fetchone()[0]
            c.execute(self.q("INSERT INTO events VALUES (?, ?, ?, ?, ?)"), (run_id, seq, logical_op, digest, attempt))
            c.execute(self.q("UPDATE runs SET next_seq = ? WHERE id = ?"), (seq + 1, run_id))
            c.execute("COMMIT")
            return "accepted"
        finally:
            c.close()

    def stage_effect(self, job_id, attempt, run_id, effect_id, digest):
        """Stage an external effect (e.g. a webhook) in the outbox under the fence."""
        c = self.conn()
        try:
            refusal = self._fenced(c, job_id, run_id, attempt)
            if refusal:
                c.execute("ROLLBACK")
                return refusal
            prior = c.execute(self.q("SELECT digest FROM outbox WHERE effect_id = ?"), (effect_id,)).fetchone()
            if prior is None:
                c.execute(self.q("INSERT INTO outbox (effect_id, run_id, digest, attempt) VALUES (?, ?, ?, ?)"), (effect_id, run_id, digest, attempt))
                outcome = "accepted"
            else:
                outcome = "duplicate" if prior[0] == digest else "conflict"
            c.execute("COMMIT")
            return outcome
        finally:
            c.close()

    def seal(self, run_id, state, job_id=None, attempt=None):
        """Single terminal transition. Returns (won, sealed_record)."""
        c = self.conn()
        try:
            (run,) = self.tx(c, [("SELECT state, plan, sealed FROM runs WHERE id = ?", (run_id,))])
            if run[0] != "RUNNING":
                c.execute("ROLLBACK")
                return False, json.loads(run[2])
            if state == V.COMPLETED and job_id is not None:
                job = c.execute(self.q("SELECT attempt, state FROM jobs WHERE id = ?"), (job_id,)).fetchone()
                if job[0] != attempt or job[1] != "claimed":
                    c.execute("ROLLBACK")
                    return False, None
            model = V.Run(plan=tuple(V.Check(k["id"], k["gating"], tuple(k["questions"]), k["na"]) for k in json.loads(run[1])))
            for q, v, w, d in c.execute(self.q("SELECT question, verdict, witness, digest FROM results WHERE run_id = ?"), (run_id,)).fetchall():
                model.results[q] = (v, d)
            model.conflicts = {r[0] for r in c.execute(self.q("SELECT question FROM conflicts WHERE run_id = ?"), (run_id,)).fetchall()}
            model.state = state
            sealed = {"state": state, **V.aggregate(model)}
            c.execute(self.q("UPDATE runs SET state = ?, sealed = ? WHERE id = ?"), (state, json.dumps(sealed, sort_keys=True), run_id))
            c.execute(self.q("UPDATE jobs SET state = 'settled' WHERE run_id = ?"), (run_id,))
            c.execute("COMMIT")
            return True, sealed
        finally:
            c.close()

    # -- inspection (a third connection, as the review asks) -----------------------------------
    def read(self, sql, args=()):
        c = self.conn()
        try:
            return c.execute(self.q(sql), args).fetchall()
        finally:
            c.close()


def sqlite_store(path):
    s = Store(lambda: sqlite3.connect(path, timeout=30, check_same_thread=False))
    s.setup()
    return s


def postgres_store(url, schema):
    import psycopg
    s = Store(lambda: psycopg.connect(url), postgres=True, schema=schema)
    s.setup()
    return s
