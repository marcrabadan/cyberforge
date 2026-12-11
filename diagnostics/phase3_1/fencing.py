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

Project Phase 3.2 corrections (Codex review of PR #9):
  * Job-to-run binding. Every worker operation (result, event, effect, worker-initiated seal)
    requires that the job exists, the run exists and job.run_id equals the target run, in addition
    to the attempt fence. A worker of run A can never write into or seal run B.
  * One lock order. Every transaction that touches a run and its jobs locks the run row first,
    then job rows in ascending id order: claim, lease expiry, publication, effect staging and seal
    (settlement). Two such transactions therefore wait on the run row instead of deadlocking.
  * Verdict validation. A result verdict must be one of verdict.QUESTION_VERDICTS before it is
    stored; aggregation treats any invalid stored row as NOT_EVALUATED, so it can never yield PASS.
  * Every refusal rolls back and changes nothing.

Works on SQLite (BEGIN IMMEDIATE) and PostgreSQL (row locks). Each Store uses its own schema
or database file, so tests can run concurrently against one PostgreSQL server.
"""
import json
import sqlite3
from dataclasses import asdict

from . import verdict as V

RESULT_COLUMNS = "verdict, digest, witness, evaluated, total, scope_proof"

SCHEMA = [
    "CREATE TABLE jobs (id TEXT PRIMARY KEY, run_id TEXT NOT NULL, attempt INTEGER NOT NULL, state TEXT NOT NULL, worker TEXT)",
    "CREATE TABLE runs (id TEXT PRIMARY KEY, state TEXT NOT NULL, plan TEXT NOT NULL, sealed TEXT, next_seq INTEGER NOT NULL)",
    "CREATE TABLE results (run_id TEXT NOT NULL, question TEXT NOT NULL, verdict TEXT NOT NULL, witness TEXT, digest TEXT NOT NULL, attempt INTEGER NOT NULL, evaluated BIGINT, total BIGINT, scope_proof TEXT, PRIMARY KEY (run_id, question))",
    "CREATE TABLE conflicts (run_id TEXT NOT NULL, question TEXT NOT NULL, PRIMARY KEY (run_id, question))",
    "CREATE TABLE events (run_id TEXT NOT NULL, seq INTEGER NOT NULL, logical_op TEXT NOT NULL, digest TEXT NOT NULL, attempt INTEGER NOT NULL, PRIMARY KEY (run_id, seq), UNIQUE (run_id, logical_op))",
    "CREATE TABLE outbox (effect_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, digest TEXT NOT NULL, attempt INTEGER NOT NULL, delivered INTEGER NOT NULL DEFAULT 0)",
]


class Store:
    def __init__(self, connect, postgres=False, schema=None):
        self.connect, self.pg, self.schema = connect, postgres, schema
        self.ph = "%s" if postgres else "?"
        # Test hook for controlled interleavings: hook(op, point, connection). Points are
        # "begin", "run-locked", "job-locked" and "before-commit". None in normal use.
        self.hook = None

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

    def q(self, sql):
        return sql.replace("?", self.ph)

    def _point(self, op, point, c):
        if self.hook is not None:
            self.hook(op, point, c)

    def _begin(self, c, op):
        c.execute("BEGIN" if self.pg else "BEGIN IMMEDIATE")   # SQLite: one writer at a time
        self._point(op, "begin", c)

    def _lock(self, c, sql, args):
        return c.execute(self.q(sql + (" FOR UPDATE" if self.pg else "")), args).fetchone()

    def _lock_run(self, c, op, run_id, columns="state"):
        """Lock order, step 1: the run row."""
        row = self._lock(c, f"SELECT {columns} FROM runs WHERE id = ?", (run_id,))
        self._point(op, "run-locked", c)
        return row

    def _lock_job(self, c, op, job_id):
        """Lock order, step 2: a job row (after its run)."""
        row = self._lock(c, "SELECT run_id, attempt, state FROM jobs WHERE id = ?", (job_id,))
        self._point(op, "job-locked", c)
        return row

    def _commit(self, c, op):
        self._point(op, "before-commit", c)
        c.execute("COMMIT")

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
        model = V.Run(plan)
        payload = json.dumps([asdict(check) for check in model.plan])
        c = self.conn()
        try:
            self._begin(c, "create_run")
            c.execute(self.q("INSERT INTO runs VALUES (?, 'RUNNING', ?, NULL, 1)"), (run_id, payload))
            c.execute(self.q("INSERT INTO jobs VALUES (?, ?, 0, 'queued', NULL)"), (job_id, run_id))
            self._commit(c, "create_run")
        finally:
            c.close()

    @staticmethod
    def _model(payload):
        return V.Run(tuple(V.Check.from_spec(check) for check in json.loads(payload)))

    def _job_run(self, c, job_id):
        """jobs.run_id is immutable, so it can be read before locking to find the run to lock first."""
        row = c.execute(self.q("SELECT run_id FROM jobs WHERE id = ?"), (job_id,)).fetchone()
        return row[0] if row else None

    def claim(self, job_id, worker):
        """Claim a queued job or one whose lease expired. Returns the new attempt number or None."""
        c = self.conn()
        try:
            self._begin(c, "claim")
            run_id = self._job_run(c, job_id)
            run = self._lock_run(c, "claim", run_id) if run_id is not None else None
            job = self._lock_job(c, "claim", job_id) if run is not None else None
            if job is None or run[0] != V.RUNNING or job[2] not in ("queued", "expired"):
                c.execute("ROLLBACK")
                return None
            attempt = job[1] + 1
            c.execute(self.q("UPDATE jobs SET attempt = ?, state = 'claimed', worker = ? WHERE id = ?"), (attempt, worker, job_id))
            self._commit(c, "claim")
            return attempt
        finally:
            c.close()

    def expire_lease(self, job_id):
        """Stands in for DB-clock lease expiry, so interleavings are deterministic."""
        c = self.conn()
        try:
            self._begin(c, "expire_lease")
            run_id = self._job_run(c, job_id)
            if run_id is None or self._lock_run(c, "expire_lease", run_id) is None:
                c.execute("ROLLBACK")
                return False
            job = self._lock_job(c, "expire_lease", job_id)
            if job[2] != "claimed":
                c.execute("ROLLBACK")
                return False
            c.execute(self.q("UPDATE jobs SET state = 'expired' WHERE id = ?"), (job_id,))
            self._commit(c, "expire_lease")
            return True
        finally:
            c.close()

    @staticmethod
    def _token_ok(job_id, run_id, attempt):
        return (isinstance(job_id, str) and isinstance(run_id, str)
                and isinstance(attempt, int) and not isinstance(attempt, bool) and attempt > 0)

    def _fenced(self, c, op, job_id, run_id, attempt):
        """Lock the run, then the job, and check the fence. Returns a refusal reason or None."""
        run = self._lock_run(c, op, run_id)
        if run is None:
            return "rejected:no-run"
        job = self._lock_job(c, op, job_id)
        if job is None:
            return "rejected:no-job"
        if job[0] != run_id:
            return "rejected:job-run-mismatch"
        if run[0] != V.RUNNING:
            return "rejected:terminal"
        if job[1] != attempt or job[2] != "claimed":
            return "rejected:stale-attempt"
        return None

    def _worker_op(self, op, job_id, attempt, run_id, write):
        """Run `write(c)` under the fence in one transaction; any refusal rolls back."""
        if not self._token_ok(job_id, run_id, attempt):
            return "rejected:unauthorized"
        c = self.conn()
        try:
            self._begin(c, op)
            outcome = self._fenced(c, op, job_id, run_id, attempt) or write(c)
            if outcome.startswith("rejected:"):
                c.execute("ROLLBACK")
            else:
                self._commit(c, op)
            return outcome
        finally:
            c.close()

    def publish_result(self, job_id, attempt, run_id, question, verdict, digest, witness=None,
                       coverage=None, scope_proof=None):
        def write(c):
            if digest is None:
                return "rejected:malformed"
            payload = c.execute(self.q("SELECT plan FROM runs WHERE id = ?"), (run_id,)).fetchone()[0]
            model = self._model(payload)
            outcome = model.publish(question, verdict, digest=digest, witness=witness,
                                    coverage=coverage, scope_proof=scope_proof)
            if outcome != "accepted":
                return outcome
            record = model.results[question]
            prior = c.execute(self.q(f"SELECT {RESULT_COLUMNS} FROM results WHERE run_id = ? AND question = ?"),
                              (run_id, question)).fetchone()
            if prior is None:
                c.execute(self.q(f"INSERT INTO results (run_id, question, attempt, {RESULT_COLUMNS}) "
                                 "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"), (run_id, question, attempt, *record))
                return "accepted"
            if tuple(prior) == record:
                return "duplicate"
            if not c.execute(self.q("SELECT 1 FROM conflicts WHERE run_id = ? AND question = ?"), (run_id, question)).fetchone():
                c.execute(self.q("INSERT INTO conflicts VALUES (?, ?)"), (run_id, question))
            return "conflict"
        return self._worker_op("publish_result", job_id, attempt, run_id, write)

    def publish_event(self, job_id, attempt, run_id, logical_op, digest):
        def write(c):
            if not isinstance(logical_op, str) or not logical_op or not isinstance(digest, str) or not digest:
                return "rejected:malformed"
            prior = c.execute(self.q("SELECT digest FROM events WHERE run_id = ? AND logical_op = ?"), (run_id, logical_op)).fetchone()
            if prior is not None:
                return "duplicate" if prior[0] == digest else "conflict"
            seq = c.execute(self.q("SELECT next_seq FROM runs WHERE id = ?"), (run_id,)).fetchone()[0]
            c.execute(self.q("INSERT INTO events VALUES (?, ?, ?, ?, ?)"), (run_id, seq, logical_op, digest, attempt))
            c.execute(self.q("UPDATE runs SET next_seq = ? WHERE id = ?"), (seq + 1, run_id))
            return "accepted"
        return self._worker_op("publish_event", job_id, attempt, run_id, write)

    def stage_effect(self, job_id, attempt, run_id, effect_id, digest):
        """Stage an external effect (e.g. a webhook) in the outbox under the fence."""
        def write(c):
            if not isinstance(effect_id, str) or not effect_id or not isinstance(digest, str) or not digest:
                return "rejected:malformed"
            prior = c.execute(self.q("SELECT run_id, digest FROM outbox WHERE effect_id = ?"), (effect_id,)).fetchone()
            if prior is None:
                c.execute(self.q("INSERT INTO outbox (effect_id, run_id, digest, attempt) VALUES (?, ?, ?, ?)"), (effect_id, run_id, digest, attempt))
                return "accepted"
            if prior[0] != run_id:
                return "rejected:effect-of-another-run"   # an effect ID belongs to one run
            return "duplicate" if prior[1] == digest else "conflict"
        return self._worker_op("stage_effect", job_id, attempt, run_id, write)

    def seal(self, run_id, state, job_id=None, attempt=None):
        """Single terminal transition. Returns Sealed(won, record) with .reason on refusal.

        job_id/attempt identify a worker-initiated seal, which is fenced like any worker write.
        Without them the seal is a system or user action (cancellation, deadline, system error).
        """
        if state not in V.TERMINAL_STATES:
            return Sealed(False, None, "rejected:invalid-state")
        worker = job_id is not None or attempt is not None
        if worker and not self._token_ok(job_id, run_id, attempt):
            return Sealed(False, None, "rejected:unauthorized")
        c = self.conn()
        try:
            self._begin(c, "seal")
            run = self._lock_run(c, "seal", run_id, "state, plan, sealed")
            if run is None:
                c.execute("ROLLBACK")
                return Sealed(False, None, "rejected:no-run")
            if worker:
                job = self._lock_job(c, "seal", job_id)
                reason = ("rejected:no-job" if job is None else
                          "rejected:job-run-mismatch" if job[0] != run_id else None)
                if reason:
                    c.execute("ROLLBACK")
                    return Sealed(False, None, reason)
            if run[0] != V.RUNNING:
                c.execute("ROLLBACK")
                return Sealed(False, json.loads(run[2]), "rejected:terminal")
            if worker and (job[1] != attempt or job[2] != "claimed"):
                c.execute("ROLLBACK")
                return Sealed(False, None, "rejected:stale-attempt")
            # Settlement: lock every job of the run, in id order, after the run row.
            c.execute(self.q("SELECT id FROM jobs WHERE run_id = ? ORDER BY id" + (" FOR UPDATE" if self.pg else "")), (run_id,)).fetchall()
            model = self._model(run[1])
            rows = c.execute(self.q(f"SELECT question, {RESULT_COLUMNS} FROM results WHERE run_id = ?"), (run_id,))
            for question, *fields in rows.fetchall():
                model.results[question] = V.Result(*fields)
            model.conflicts = {r[0] for r in c.execute(self.q("SELECT question FROM conflicts WHERE run_id = ?"), (run_id,)).fetchall()}
            model.state = state
            sealed = {"state": state, **V.aggregate(model)}
            c.execute(self.q("UPDATE runs SET state = ?, sealed = ? WHERE id = ?"), (state, json.dumps(sealed, sort_keys=True), run_id))
            c.execute(self.q("UPDATE jobs SET state = 'settled' WHERE run_id = ?"), (run_id,))
            self._commit(c, "seal")
            return Sealed(True, sealed)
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


class Sealed(tuple):
    """(won, record); unpacks and compares like a 2-tuple. `reason` names a refusal."""

    def __new__(cls, won, record, reason=None):
        obj = super().__new__(cls, (won, record))
        obj.reason = reason
        return obj
