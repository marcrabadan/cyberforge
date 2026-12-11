"""Project Phase 3.2 regressions for the three Codex findings on diagnostics/phase3_1/fencing.py.

1. Job-to-run binding: a worker of run A can neither publish into nor seal run B.
2. Lock order: publication, effect staging, claim and lease expiry race cancellation and
   finalization under controlled interleavings, without deadlock, lost results, duplicate seals
   or stale publication.
3. Malformed verdicts: no invalid worker result or corrupted stored row can produce PASS.

Expected outcomes are stated by hand from the contract (TARGET_ARCHITECTURE §6.2,
SIMULATION_FIDELITY §5.2); none is computed by the model under test. Set CYBERFORGE_DATABASE_URL
to repeat every SQL case on real PostgreSQL.
"""
import json
import os
import tempfile
import threading
import time
import unittest
import uuid

from diagnostics.phase3_1 import fencing
from diagnostics.phase3_1 import verdict as V

PG_URL = os.getenv("CYBERFORGE_DATABASE_URL")
PLAN = (V.Check("G1", True, ("g1",)), V.Check("O1", False, ("o1",)))
TABLES = ("runs", "jobs", "results", "conflicts", "events", "outbox")
MALFORMED = ["TYPO", None, "", "pass", " PASS", "PASS\n", "PASSED", "NOT_APPLICABLE_X", 0, 1, True,
             ["PASS"], {"verdict": "PASS"}, b"PASS"]


def uid(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


class _Sql:
    """Store helpers shared by the SQLite and PostgreSQL variants."""

    def snapshot(self):
        return {t: sorted(map(tuple, self.store.read(f"SELECT * FROM {t}")), key=repr) for t in TABLES}

    def execute(self, sql, args=()):
        c = self.store.conn()
        try:
            c.execute(self.store.q(sql), args)
        finally:
            c.close()

    def new_run(self, claim=True, plan=PLAN):
        run_id, job_id = uid("run"), uid("job")
        self.store.create_run(run_id, job_id, plan)
        attempt = self.store.claim(job_id, "worker-" + run_id) if claim else None
        return run_id, job_id, attempt

    def run_row(self, run_id):
        state, sealed = self.store.read("SELECT state, sealed FROM runs WHERE id = ?", (run_id,))[0]
        return state, (json.loads(sealed) if sealed else None)


# ------------------------------------------------------------------------------------------------
# Finding 1 -- job-to-run binding
# ------------------------------------------------------------------------------------------------
class _BindingCases(_Sql):
    def setUp(self):
        self.store = self.make_store()
        self.a_run, self.a_job, self.a_att = self.new_run()
        self.b_run, self.b_job, self.b_att = self.new_run()
        # Both workers hold attempt 1, so the attempt number alone cannot tell them apart.
        self.assertEqual((self.a_att, self.b_att), (1, 1))

    def assert_refused_without_side_effects(self, call, reason):
        before = self.snapshot()
        out = call()
        got = out.reason if isinstance(out, fencing.Sealed) else out
        self.assertEqual(got, reason)
        if isinstance(out, fencing.Sealed):
            self.assertFalse(out[0])
        self.assertEqual(self.snapshot(), before, "a refused operation changed stored state")

    def test_worker_of_run_a_cannot_publish_into_run_b(self):
        s, a, b = self.store, self.a_job, self.b_run
        self.assert_refused_without_side_effects(lambda: s.publish_result(a, 1, b, "g1", "PASS", "d"), "rejected:job-run-mismatch")
        self.assert_refused_without_side_effects(lambda: s.publish_event(a, 1, b, "epoch-0/g1", "d"), "rejected:job-run-mismatch")
        self.assert_refused_without_side_effects(lambda: s.stage_effect(a, 1, b, "webhook:x", "d"), "rejected:job-run-mismatch")

    def test_worker_of_run_a_cannot_seal_run_b(self):
        s = self.store
        for state in (V.COMPLETED, V.ERROR, V.CANCELLED):
            self.assert_refused_without_side_effects(lambda: s.seal(self.b_run, state, self.a_job, 1), "rejected:job-run-mismatch")
        self.assertEqual(self.run_row(self.b_run), ("RUNNING", None))

    def test_unclaimed_run_cannot_be_sealed_pass_by_another_runs_worker(self):
        # The Codex reproduction: B's job was never claimed; A's job and attempt seal B as PASS.
        c_run, c_job, _ = self.new_run(claim=False)
        s = self.store
        self.assert_refused_without_side_effects(lambda: s.publish_result(self.a_job, 1, c_run, "g1", "PASS", "d"), "rejected:job-run-mismatch")
        self.assert_refused_without_side_effects(lambda: s.seal(c_run, V.COMPLETED, self.a_job, 1), "rejected:job-run-mismatch")
        self.assertEqual(self.run_row(c_run), ("RUNNING", None))
        self.assertEqual(s.read("SELECT state, attempt FROM jobs WHERE id = ?", (c_job,)), [("queued", 0)])

    def test_run_b_is_unaffected_and_its_own_worker_still_works(self):
        s = self.store
        s.publish_result(self.a_job, 1, self.b_run, "g1", "FAIL", "x", witness="w")   # refused
        self.assertEqual(s.publish_result(self.a_job, 1, self.a_run, "g1", "FAIL", "a", witness="w"), "accepted")
        self.assertEqual(s.publish_result(self.b_job, 1, self.b_run, "g1", "PASS", "b"), "accepted")
        won, sealed = s.seal(self.b_run, V.COMPLETED, self.b_job, 1)
        self.assertTrue(won)
        self.assertEqual((sealed["aggregate"], sealed["exit_code"], sealed["checks"]["G1"]), ("PASS", 0, "PASS"))
        self.assertEqual(self.run_row(self.a_run), ("RUNNING", None))                 # A untouched by B's seal
        self.assertEqual(s.read("SELECT state FROM jobs WHERE id = ?", (self.a_job,)), [("claimed",)])

    def test_missing_job_missing_run_stale_and_unauthorized_are_refused(self):
        s, a, ar = self.store, self.a_job, self.a_run
        cases = [
            (lambda: s.publish_result("no-such-job", 1, ar, "g1", "PASS", "d"), "rejected:no-job"),
            (lambda: s.publish_result(a, 1, "no-such-run", "g1", "PASS", "d"), "rejected:no-run"),
            (lambda: s.publish_event("no-such-job", 1, ar, "e", "d"), "rejected:no-job"),
            (lambda: s.stage_effect(a, 1, "no-such-run", "fx", "d"), "rejected:no-run"),
            (lambda: s.seal(ar, V.COMPLETED, "no-such-job", 1), "rejected:no-job"),
            (lambda: s.seal("no-such-run", V.COMPLETED, a, 1), "rejected:no-run"),
            (lambda: s.seal("no-such-run", V.CANCELLED), "rejected:no-run"),
            (lambda: s.publish_result(a, 2, ar, "g1", "PASS", "d"), "rejected:stale-attempt"),
            (lambda: s.seal(ar, V.COMPLETED, a, 2), "rejected:stale-attempt"),
            (lambda: s.seal(ar, "PASSED"), "rejected:invalid-state"),
            (lambda: s.seal(ar, V.RUNNING), "rejected:invalid-state"),
        ]
        for attempt in (None, 0, -1, "1", 1.0, True):
            cases.append((lambda att=attempt: s.publish_result(a, att, ar, "g1", "PASS", "d"), "rejected:unauthorized"))
            cases.append((lambda att=attempt: s.stage_effect(a, att, ar, "fx", "d"), "rejected:unauthorized"))
        cases += [
            (lambda: s.publish_result(None, 1, ar, "g1", "PASS", "d"), "rejected:unauthorized"),
            (lambda: s.publish_event(a, 1, None, "e", "d"), "rejected:unauthorized"),
            (lambda: s.seal(ar, V.COMPLETED, a, None), "rejected:unauthorized"),
            (lambda: s.seal(ar, V.COMPLETED, None, 1), "rejected:unauthorized"),
        ]
        for call, reason in cases:
            with self.subTest(reason=reason):
                self.assert_refused_without_side_effects(call, reason)

    def test_an_effect_id_cannot_be_reused_by_another_run(self):
        s = self.store
        self.assertEqual(s.stage_effect(self.a_job, 1, self.a_run, "webhook:shared", "d"), "accepted")
        self.assert_refused_without_side_effects(lambda: s.stage_effect(self.b_job, 1, self.b_run, "webhook:shared", "d"),
                                                 "rejected:effect-of-another-run")


class SqliteBindingTest(_BindingCases, unittest.TestCase):
    def make_store(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return fencing.sqlite_store(os.path.join(tmp.name, "f.db"))


@unittest.skipUnless(PG_URL, "PostgreSQL service not configured")
class PostgresBindingTest(_BindingCases, unittest.TestCase):
    def make_store(self):
        store = fencing.postgres_store(PG_URL, "p32_" + uuid.uuid4().hex[:12])
        self.addCleanup(store.drop)
        return store


# ------------------------------------------------------------------------------------------------
# Finding 3 -- malformed verdicts (SQL and in-memory)
# ------------------------------------------------------------------------------------------------
class _VerdictCases(_Sql):
    def setUp(self):
        self.store = self.make_store()
        self.run_id, self.job_id, self.att = self.new_run()

    def test_malformed_verdicts_are_rejected_before_storage(self):
        for v in MALFORMED:
            with self.subTest(verdict=repr(v)):
                before = self.snapshot()
                self.assertEqual(self.store.publish_result(self.job_id, self.att, self.run_id, "g1", v, "d"), "rejected:malformed")
                self.assertEqual(self.snapshot(), before)

    def test_malformed_sole_gating_result_cannot_produce_a_passing_seal(self):
        # The Codex reproduction: TYPO for the sole gating question used to seal COMPLETED/PASS, exit 0.
        s = self.store
        self.assertEqual(s.publish_result(self.job_id, self.att, self.run_id, "g1", "TYPO", "d"), "rejected:malformed")
        self.assertEqual(s.publish_result(self.job_id, self.att, self.run_id, "o1", "PASS", "d"), "accepted")
        won, sealed = s.seal(self.run_id, V.COMPLETED, self.job_id, self.att)
        self.assertTrue(won)
        self.assertEqual((sealed["state"], sealed["aggregate"], sealed["exit_code"]), ("COMPLETED", "INCOMPLETE", 3))
        self.assertEqual(sealed["checks"]["G1"], "NOT_EVALUATED")

    def test_corrupted_stored_rows_never_aggregate_to_pass(self):
        # Rows written behind the API (corruption, a bug, a manual edit) must still not yield PASS.
        corrupt = [("TYPO", None), ("pass", None), ("PASS ", None), ("FAIL", None), ("", None)]
        for verdict, witness in corrupt:
            with self.subTest(verdict=verdict, witness=witness):
                run_id, job_id, att = self.new_run()
                self.execute("INSERT INTO results (run_id, question, verdict, witness, digest, attempt, evaluated, total) "
                             "VALUES (?, 'g1', ?, ?, 'd', ?, 1, 1)", (run_id, verdict, witness, att))
                self.assertEqual(self.store.publish_result(job_id, att, run_id, "o1", "PASS", "d"), "accepted")
                won, sealed = self.store.seal(run_id, V.COMPLETED, job_id, att)
                self.assertTrue(won)
                self.assertNotEqual(sealed["aggregate"], "PASS")
                self.assertNotEqual(sealed["exit_code"], 0)
                self.assertEqual((sealed["aggregate"], sealed["checks"]["G1"]), ("INCOMPLETE", "NOT_EVALUATED"))

    def test_coverage_and_scoping_proofs_against_sealed_plan(self):
        atomic = V.Question("q")
        group = V.Question("q", total=2)
        empty = V.Question("q", total=0, scope_proof="selector@candidate/no-matches")
        cases = [
            (atomic, V.PASS, [1, 1], None, "PASS"),
            (atomic, V.PASS, [2, 2], None, "INCOMPLETE"),
            (group, V.PASS, None, None, "INCOMPLETE"),
            (group, V.PASS, [1, 2], None, "INCOMPLETE"),
            (group, V.PASS, [2, 2], None, "PASS"),
            (atomic, V.NOT_APPLICABLE, None, None, "INCOMPLETE"),
            (atomic, V.NOT_APPLICABLE, None, empty.scope_proof, "INCOMPLETE"),
            (empty, V.NOT_APPLICABLE, [0, 0], None, "INCOMPLETE"),
            (empty, V.NOT_APPLICABLE, [0, 0], "other-plan", "INCOMPLETE"),
            (empty, V.NOT_APPLICABLE, [0, 0], empty.scope_proof, "PASS"),
        ]
        for invalid in ([0, 0], [2, 1], [-1, -1], ["1", "1"], [], [1], [1, 1, 1],
                        [True, 1], [1.0, 1], "11", {"evaluated": 1, "total": 1}):
            cases.append((atomic, V.PASS, invalid, None, "INCOMPLETE"))
        for question, verdict, coverage, proof, expected in cases:
            with self.subTest(question=question, verdict=verdict, coverage=coverage, proof=proof):
                plan = (V.Check("base", True, ("base",)), V.Check("gate", True, (question,)))
                run, job, attempt = self.new_run(plan=plan)
                model = V.Run(plan)
                self.store.publish_result(job, attempt, run, "base", "PASS", "b")
                model.publish("base", "PASS", digest="b")
                fields = dict(coverage=coverage, scope_proof=proof)
                outcome = self.store.publish_result(job, attempt, run, "q", verdict, "q", **fields)
                self.assertEqual(outcome, model.publish("q", verdict, digest="q", **fields))
                stored = self.store.read("SELECT evaluated, total, scope_proof FROM results "
                                         "WHERE run_id = ? AND question = 'q'", (run,))
                if outcome.startswith("rejected:"):
                    self.assertEqual(stored, [])
                else:
                    counts = (0, question.total) if coverage is None else tuple(coverage)
                    self.assertEqual(stored, [(*counts, proof)])
                sealed = self.store.seal(run, V.COMPLETED, job, attempt)[1]
                self.assertEqual(model.finalize(), sealed)
                for surface in ("api", "cli", "report", "webhook"):
                    self.assertEqual(V.render(sealed, surface)["aggregate"], expected)
                self.assertEqual(sealed["exit_code"], 0 if expected == "PASS" else 3)

    def test_proven_exemption_needs_another_successful_gate(self):
        empty = V.Question("exempt", total=0, scope_proof="selector@empty")
        for questions, expected in [((empty,), "INCOMPLETE"), (("ordinary", empty), "PASS")]:
            with self.subTest(expected=expected):
                plan = (V.Check("check", True, questions),)
                run, job, attempt = self.new_run(plan=plan)
                model = V.Run(plan)
                self.store.publish_result(job, attempt, run, "exempt", "NOT_APPLICABLE", "d", scope_proof=empty.scope_proof)
                model.publish("exempt", "NOT_APPLICABLE", digest="d", scope_proof=empty.scope_proof)
                if "ordinary" in questions:
                    self.store.publish_result(job, attempt, run, "ordinary", "PASS", "other")
                    model.publish("ordinary", "PASS", digest="other")
                sealed = self.store.seal(run, V.COMPLETED)[1]
                self.assertEqual(model.finalize(), sealed)
                self.assertEqual(sealed["aggregate"], expected)

    def test_seal_rechecks_stored_evidence_and_scoping_proof(self):
        empty = V.Question("exception", total=0, scope_proof="scope-7")
        plan = (V.Check("mixed", True, ("required", empty)),)
        for column, value, question in [("total", 3, "required"), ("evaluated", None, "required"),
                                        ("evaluated", -1, "required"), ("scope_proof", "other", "exception"),
                                        ("scope_proof", None, "exception")]:
            with self.subTest(column=column, value=value):
                run, job, attempt = self.new_run(plan=plan)
                self.store.publish_result(job, attempt, run, "required", "PASS", "a")
                self.store.publish_result(job, attempt, run, "exception", "NOT_APPLICABLE", "b", scope_proof="scope-7")
                self.execute(f"UPDATE results SET {column} = ? WHERE run_id = ? AND question = ?", (value, run, question))
                self.assertEqual(self.store.seal(run, V.COMPLETED)[1]["aggregate"], "INCOMPLETE")

    def test_duplicate_digest_with_different_evidence_is_a_conflict(self):
        plan = (V.Check("gate", True, (V.Question("q", total=3),)),)
        run, job, attempt = self.new_run(plan=plan)
        model = V.Run(plan)
        for coverage, expected in [([1, 3], "accepted"), ([1, 3], "duplicate"), ([2, 3], "conflict")]:
            self.assertEqual(self.store.publish_result(job, attempt, run, "q", "PASS", "d", coverage=coverage), expected)
            self.assertEqual(model.publish("q", "PASS", digest="d", coverage=coverage), expected)
        self.assertEqual(model.finalize(), self.store.seal(run, V.COMPLETED)[1])
        self.assertEqual(model.sealed["aggregate"], "INCOMPLETE")

    def test_sql_and_in_memory_models_agree(self):
        # Each sequence: (question, verdict, witness, coverage, digest); expected aggregate stated by hand.
        sequences = [
            ([("g1", "PASS", None, None, "a"), ("o1", "PASS", None, None, "b")], "PASS"),
            ([("g1", "TYPO", None, None, "a")], "INCOMPLETE"),
            ([("g1", None, None, None, "a")], "INCOMPLETE"),
            ([("g1", "FAIL", None, None, "a")], "INCOMPLETE"),            # witness-less FAIL rejected
            ([("g1", "FAIL", "w", None, "a")], "FAIL"),
            ([("g1", "PASS", None, (3, 5), "a")], "INCOMPLETE"),           # partial coverage is not PASS
            ([("g1", "PASS", None, None, "a"), ("g1", "UNKNOWN", None, None, "b")], "INCOMPLETE"),  # conflict
            ([("g1", "UNKNOWN", None, None, "a")], "UNKNOWN"),
        ]
        for events, expected in sequences:
            with self.subTest(events=events):
                run_id, job_id, att = self.new_run()
                mem = V.Run(plan=PLAN)
                for q, v, w, cov, d in events:
                    sql_out = self.store.publish_result(job_id, att, run_id, q, v, d, witness=w, coverage=cov)
                    mem_out = mem.publish(q, v, witness=w, coverage=cov, digest=d)
                    self.assertEqual(sql_out, mem_out)
                _, sealed = self.store.seal(run_id, V.COMPLETED, job_id, att)
                mem_sealed = mem.finalize()
                self.assertEqual(sealed["aggregate"], expected)
                self.assertEqual(mem_sealed, sealed)


class SqliteVerdictTest(_VerdictCases, unittest.TestCase):
    def make_store(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return fencing.sqlite_store(os.path.join(tmp.name, "v.db"))


@unittest.skipUnless(PG_URL, "PostgreSQL service not configured")
class PostgresVerdictTest(_VerdictCases, unittest.TestCase):
    def make_store(self):
        store = fencing.postgres_store(PG_URL, "p32_" + uuid.uuid4().hex[:12])
        self.addCleanup(store.drop)
        return store


class InMemoryVerdictTest(unittest.TestCase):
    def test_malformed_verdicts_are_rejected(self):
        for v in MALFORMED:
            with self.subTest(verdict=repr(v)):
                run = V.Run(plan=PLAN)
                self.assertEqual(run.publish("g1", v), "rejected:malformed")
                self.assertEqual(run.results, {})

    def test_corrupted_results_and_states_never_pass(self):
        for bad in [("TYPO", "d"), (None, "d"), ("pass", "d"), (["PASS"], "d"), "PASS", None, ()]:
            with self.subTest(record=repr(bad)):
                run = V.Run(plan=PLAN, state=V.COMPLETED)
                run.results = {"g1": bad, "o1": ("PASS", "d")}
                out = V.aggregate(run)
                self.assertEqual((out["aggregate"], out["checks"]["G1"]), ("INCOMPLETE", "NOT_EVALUATED"))
        for state in ("PASSED", "", None, "completed"):
            with self.subTest(state=state):
                run = V.Run(plan=PLAN, state=state)
                run.results = {"g1": ("PASS", "d"), "o1": ("PASS", "d")}
                self.assertEqual(V.aggregate(run)["aggregate"], "ERROR")

    def test_invalid_terminal_state_is_refused(self):
        run = V.Run(plan=PLAN)
        self.assertIsNone(run._terminal("PASSED"))
        self.assertEqual((run.state, run.sealed), (V.RUNNING, None))


# ------------------------------------------------------------------------------------------------
# Finding 2 -- lock order under controlled interleavings
# ------------------------------------------------------------------------------------------------
class Interleaving:
    """Hold operation `first` at `point` until `second` is observed waiting, then release it."""

    def __init__(self, store, first, point, pg):
        self.store, self.first, self.point, self.pg = store, first, point, pg
        self.reached, self.release = threading.Event(), threading.Event()
        self.pids, self.started = {}, {}
        store.hook = self

    def __call__(self, op, point, conn):
        if point == "begin":
            self.started[op] = True
            if self.pg:
                self.pids[op] = conn.info.backend_pid
        if op == self.first and point == self.point and not self.reached.is_set():
            self.reached.set()
            if not self.release.wait(30):
                raise AssertionError("interleaving was never released")

    def blocked(self, op):
        """True when `op` is waiting for a lock held by another transaction."""
        if self.pg:
            pid = self.pids.get(op)
            if pid is None:
                return False
            c = self.store.conn()
            try:
                return bool(c.execute("SELECT cardinality(pg_blocking_pids(%s)) > 0", (pid,)).fetchone()[0])
            finally:
                c.close()
        # SQLite: BEGIN IMMEDIATE blocks before the "begin" point while the first writer holds the lock.
        return op not in self.started


class _LockOrderCases(_Sql):
    PG = False

    def setUp(self):
        self.store = self.make_store()

    def race(self, first, second, point):
        """first/second: (op_name, callable). Returns (first_result, second_result, errors)."""
        il = Interleaving(self.store, first[0], point, self.PG)
        out, errors = {}, []

        def run(name, fn):
            try:
                out[name] = fn()
            except Exception as exc:   # a deadlock abort would surface here
                errors.append((name, repr(exc)))
        t1 = threading.Thread(target=run, args=("first", first[1]))
        t1.start()
        try:
            self.assertTrue(il.reached.wait(15), f"{first[0]} never reached {point}")
            t2 = threading.Thread(target=run, args=("second", second[1]))
            t2.start()
            deadline = time.monotonic() + 15
            observed = False
            while time.monotonic() < deadline and not observed:
                time.sleep(0.05 if self.PG else 0.3)
                observed = il.blocked(second[0]) and t2.is_alive()
            self.assertTrue(observed, f"{second[0]} did not wait for {first[0]} at {point}")
        finally:
            il.release.set()
        t1.join(30)
        t2.join(30)
        self.store.hook = None
        self.assertFalse(t1.is_alive() or t2.is_alive(), "an interleaving did not finish (deadlock or hang)")
        self.assertEqual(errors, [], "no transaction may abort (PostgreSQL deadlock detection included)")
        return out["first"], out["second"]

    POINTS = ("run-locked", "job-locked", "before-commit")

    def test_publication_before_cancellation_and_finalization(self):
        for point in self.POINTS:
            for terminal in (V.CANCELLED, V.COMPLETED):
                with self.subTest(point=point, terminal=terminal):
                    run_id, job_id, att = self.new_run()
                    self.assertEqual(self.store.publish_result(job_id, att, run_id, "o1", "PASS", "d"), "accepted")
                    seal = (lambda: self.store.seal(run_id, terminal)) if terminal == V.CANCELLED else \
                           (lambda: self.store.seal(run_id, terminal, job_id, att))
                    pub, sealed = self.race(("publish_result", lambda: self.store.publish_result(job_id, att, run_id, "g1", "PASS", "d")),
                                            ("seal", seal), point)
                    self.assertEqual(pub, "accepted")
                    self.assertTrue(sealed[0])
                    record = sealed[1]
                    # No lost committed result: the seal saw the publication that committed first.
                    self.assertEqual(record["checks"]["G1"], "PASS")
                    expected = ("INCOMPLETE", 3) if terminal == V.CANCELLED else ("PASS", 0)
                    self.assertEqual((record["aggregate"], record["exit_code"]), expected)
                    self.assert_one_terminal_record(run_id, record)

    def test_cancellation_and_finalization_before_publication(self):
        for point in ("run-locked", "before-commit"):
            for terminal in (V.CANCELLED, V.COMPLETED):
                with self.subTest(point=point, terminal=terminal):
                    run_id, job_id, att = self.new_run()
                    seal = (lambda: self.store.seal(run_id, terminal)) if terminal == V.CANCELLED else \
                           (lambda: self.store.seal(run_id, terminal, job_id, att))
                    sealed, pub = self.race(("seal", seal),
                                            ("publish_result", lambda: self.store.publish_result(job_id, att, run_id, "g1", "PASS", "d")), point)
                    self.assertTrue(sealed[0])
                    self.assertEqual(pub, "rejected:terminal")              # no stale publication
                    self.assertEqual(self.store.read("SELECT COUNT(*) FROM results WHERE run_id = ?", (run_id,)), [(0,)])
                    self.assertEqual(sealed[1]["aggregate"], "INCOMPLETE")
                    self.assert_one_terminal_record(run_id, sealed[1])

    def test_events_effects_claim_and_lease_expiry_against_the_seal(self):
        for point in ("run-locked", "before-commit"):
            with self.subTest(point=point, op="event"):
                run_id, job_id, att = self.new_run()
                ev, sealed = self.race(("publish_event", lambda: self.store.publish_event(job_id, att, run_id, "e0", "d")),
                                       ("seal", lambda: self.store.seal(run_id, V.CANCELLED)), point)
                self.assertEqual((ev, sealed[0]), ("accepted", True))
                self.assertEqual(self.store.read("SELECT COUNT(*) FROM events WHERE run_id = ?", (run_id,)), [(1,)])
            with self.subTest(point=point, op="effect-after-seal"):
                run_id, job_id, att = self.new_run()
                sealed, fx = self.race(("seal", lambda: self.store.seal(run_id, V.CANCELLED)),
                                       ("stage_effect", lambda: self.store.stage_effect(job_id, att, run_id, "fx:" + run_id, "d")), point)
                self.assertEqual((sealed[0], fx), (True, "rejected:terminal"))
                self.assertEqual(self.store.read("SELECT COUNT(*) FROM outbox WHERE run_id = ?", (run_id,)), [(0,)])
            with self.subTest(point=point, op="claim-vs-seal"):
                run_id, job_id, _ = self.new_run(claim=False)
                att, sealed = self.race(("claim", lambda: self.store.claim(job_id, "w")),
                                        ("seal", lambda: self.store.seal(run_id, V.CANCELLED)), point)
                self.assertEqual((att, sealed[0]), (1, True))
                self.assertEqual(self.store.read("SELECT state FROM jobs WHERE id = ?", (job_id,)), [("settled",)])
            with self.subTest(point=point, op="seal-vs-claim"):
                run_id, job_id, _ = self.new_run(claim=False)
                sealed, att = self.race(("seal", lambda: self.store.seal(run_id, V.CANCELLED)),
                                        ("claim", lambda: self.store.claim(job_id, "w")), point)
                self.assertEqual((sealed[0], att), (True, None))      # no claim of a sealed run's job
            with self.subTest(point=point, op="expiry-vs-publication"):
                run_id, job_id, att = self.new_run()
                expired, pub = self.race(("expire_lease", lambda: self.store.expire_lease(job_id)),
                                         ("publish_result", lambda: self.store.publish_result(job_id, att, run_id, "g1", "PASS", "d")), point)
                self.assertEqual((expired, pub), (True, "rejected:stale-attempt"))
                self.assertEqual(self.store.read("SELECT COUNT(*) FROM results WHERE run_id = ?", (run_id,)), [(0,)])

    def assert_one_terminal_record(self, run_id, record):
        state, stored = self.run_row(run_id)
        self.assertEqual(stored, record)
        self.assertEqual(state, record["state"])
        again = self.store.seal(run_id, V.COMPLETED)                 # a later request cannot re-seal
        self.assertEqual((again[0], again[1], again.reason), (False, record, "rejected:terminal"))


class SqliteLockOrderTest(_LockOrderCases, unittest.TestCase):
    def make_store(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return fencing.sqlite_store(os.path.join(tmp.name, "l.db"))


@unittest.skipUnless(PG_URL, "PostgreSQL service not configured")
class PostgresLockOrderTest(_LockOrderCases, unittest.TestCase):
    PG = True

    def make_store(self):
        store = fencing.postgres_store(PG_URL, "p32_" + uuid.uuid4().hex[:12])
        self.addCleanup(store.drop)
        return store

    def test_superseded_lock_order_deadlocks(self):
        """Reproduces the finding: job-then-run (old publication) against run-then-jobs (seal)."""
        import psycopg
        run_id, job_id, _ = self.new_run()
        pub, seal = self.store.conn(), self.store.conn()
        errors, done = [], threading.Event()
        try:
            for c in (pub, seal):
                try:
                    c.execute("SET deadlock_timeout = '200ms'")   # needs superuser; else the 1 s default
                except psycopg.errors.InsufficientPrivilege:
                    pass
                c.execute("BEGIN")
            pub.execute("SELECT 1 FROM jobs WHERE id = %s FOR UPDATE", (job_id,))       # old _fenced(): job first
            seal.execute("SELECT 1 FROM runs WHERE id = %s FOR UPDATE", (run_id,))      # seal(): run first

            def then(c, sql, arg):
                try:
                    c.execute(sql, (arg,))
                except psycopg.errors.DeadlockDetected:
                    errors.append("deadlock")
                    c.execute("ROLLBACK")
                else:
                    c.execute("COMMIT")
            t = threading.Thread(target=then, args=(pub, "SELECT 1 FROM runs WHERE id = %s FOR UPDATE", run_id))
            t.start()
            time.sleep(0.3)
            then(seal, "UPDATE jobs SET state = 'settled' WHERE run_id = %s", run_id)
            t.join(30)
        finally:
            pub.close()
            seal.close()
        self.assertEqual(errors, ["deadlock"], "the superseded lock order should be detected as a deadlock")


# ------------------------------------------------------------------------------------------------
# Analogous defects found in the narrow review of the other diagnostic models
# ------------------------------------------------------------------------------------------------
class AnalogousDefectTest(unittest.TestCase):
    def test_kernel_never_settles_a_malformed_engine_answer(self):
        from pathlib import Path
        from diagnostics.phase3_1 import kernel as K
        timelines = json.loads((Path(__file__).resolve().parent / "fixtures/phase3_1/simulation_timelines.json").read_text())
        for bad in ("TYPO", None, "pass", 1):
            with self.subTest(verdict=bad):
                k = K.Kernel(timelines["single_path"])
                k.run(deliver=lambda kern, pending: [{**kern.answer(r), "verdict": bad} for r in pending])
                self.assertEqual({e["state"] for e in k.epochs}, {"NOT_EVALUATED"})   # never UP
                self.assertTrue(k.rejected and all(r["reason"] == "malformed" for r in k.rejected))

    def test_artifact_id_is_bound_to_one_job_and_workspace(self):
        from pathlib import Path
        from diagnostics.phase3_1 import authz as Z
        m = json.loads((Path(__file__).resolve().parent / "fixtures/phase3_1/authorization_matrix.json").read_text())
        w = Z.World(m["workspaces"], m["grants"])
        self.assertEqual((w.enqueue("j1", "alice", "W1", [], 0), w.claim("j1", 1), w.publish("j1", "art-x", [], 2)), ("ALLOW", "CLAIMED", "ALLOW"))
        self.assertEqual((w.enqueue("j2", "bob", "W2", [], 3), w.claim("j2", 4)), ("ALLOW", "CLAIMED"))
        effects = list(w.effects)
        self.assertEqual(w.publish("j2", "art-x", [], 5), "DENY")                  # W2 cannot take over W1's ID
        self.assertEqual(w.artifacts["art-x"], {"workspace": "W1", "job": "j1"})
        self.assertEqual(w.effects, effects)
        self.assertEqual(w.download("alice", "art-x", 6), "ALLOW")
        self.assertEqual((w.publish("no-such-job", "a", [], 7), w.claim("no-such-job", 7)), ("DENY", "DENY"))


if __name__ == "__main__":
    unittest.main()
