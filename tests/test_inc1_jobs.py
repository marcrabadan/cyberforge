"""Increment 1, slice 3: validation runs as fenced jobs, engine cache, pinning, cancellation and
materialization atomicity on PostgreSQL (AC-1.9, 1.13, 1.32, 1.34, 1.35, 1.36, 1.37, 1.45, 1.46)."""
import threading
import unittest
import uuid

from cyberforge.engines import contract, logical
from cyberforge.model import entities as E
from cyberforge.model import store as M
from cyberforge.twin import authz
from cyberforge.twin import store as T
from cyberforge.twin import worker as W
from cyberforge.validation import jobs as J

OWNER, MODEL_APP, MODEL_PW = M.default_dsns()
_, TWIN_APP, TWIN_PW = T.default_dsns()


def asset(i, kind="server", crit=3):
    return {"op": "put", "entity": {"kind": "asset", "id": i, "attrs": {"type": kind, "hostname": i, "zone": "z", "criticality": crit}}}


def rel(s, t, kind="depends_on"):
    return {"op": "put", "entity": {"kind": "relationship", "id": E.relationship_id(s, t, kind), "attrs": {}}}


class Crash(Exception):
    pass


def crash_at(point):
    def hook(p):
        if p == point:
            raise Crash(p)
    return hook


class CountingEngine(contract.LogicalEngine):
    """The logical engine, counting its calls, so a test can tell a cache hit from a recomputation."""
    def __init__(self, version=None):
        self.calls = 0
        if version:
            self.version = version
    def answer(self, check, baseline, candidate, params):
        self.calls += 1
        return super().answer(check, baseline, candidate, params)


@unittest.skipUnless(OWNER, "PostgreSQL service not configured")
class JobsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        M.migrate(OWNER, MODEL_PW)
        T.migrate(OWNER, TWIN_PW)
        cls.models = M.ModelStore(MODEL_APP, pool_size=6)
        cls.twin = T.Twin(TWIN_APP, pool_size=12)
        cls.admin = T.owner_admin(OWNER)
        cls.tag = uuid.uuid4().hex[:8]

    @classmethod
    def tearDownClass(cls):
        cls.models.close(); cls.twin.close(); cls.admin.close()

    def ws(self, tenant="t1"):
        w = tenant + "/v-" + uuid.uuid4().hex[:10]
        M.create_workspace(OWNER, w, tenant)
        authz.create_workspace(self.admin, w, tenant)
        authz.grant(self.admin, "alice", w, "editor")
        return w

    def seed(self, w, ops=None):
        return self.models.commit(w, ops or [asset("app", "service", 5), asset("db", "database", 4), asset("host"),
                                             rel("app", "db"), rel("app", "host", "runs_on")], author="alice", expected_head=None)

    def registry(self, engine=None):
        return contract.Registry([engine or CountingEngine()])

    # ---------------------------------------------------------------- AC-1.9
    def test_ac_1_9_killed_worker_retried_after_lease_expiry_exactly_one_result(self):
        w = self.ws(); r = self.seed(w); reg = self.registry()
        run = J.submit(self.twin, self.models, w, "alice", r["revision"], registry=reg)
        with self.assertRaises(Crash):
            J.work_once(self.twin, self.models, w, "w1", registry=reg, lease_s=0, crash=crash_at("answered"))
        J.drain(self.twin, self.models, w, "w2", registry=reg)
        with self.twin.tx(w) as c:
            rows = c.execute("SELECT question, count(*) FROM twin.result WHERE workspace=%s AND run=%s GROUP BY question", (w, run)).fetchall()
            attempts = c.execute("SELECT max(attempt) FROM twin.job WHERE workspace=%s AND run=%s", (w, run)).fetchone()[0]
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(n == 1 for _, n in rows))
        self.assertEqual(attempts, 2)
        self.assertEqual(J.report(self.twin, w, run)["state"], "COMPLETED")

    def test_ac_1_9_idle_cycle_performs_zero_writes(self):
        w = self.ws(); r = self.seed(w); reg = self.registry()
        run = J.submit(self.twin, self.models, w, "alice", r["revision"], registry=reg)
        J.drain(self.twin, self.models, w, "w1", registry=reg)
        before = self._fingerprint(w)
        for _ in range(5):
            self.assertIsNone(J.work_once(self.twin, self.models, w, "w1", registry=reg))
        self.assertEqual(self._fingerprint(w), before)
        self.assertEqual(J.report(self.twin, w, run)["state"], "COMPLETED")

    def _fingerprint(self, w):
        with self.twin.tx(w) as c:
            return [c.execute(f"SELECT count(*), coalesce(md5(string_agg(t::text, '|' ORDER BY t::text)), '') FROM twin.{t} t WHERE workspace=%s", (w,)).fetchone()
                    for t in ("run", "job", "result", "event_log", "engine_cache", "conflict")]

    def test_worker_dying_between_last_result_and_seal_is_recovered(self):
        w = self.ws(); r = self.seed(w); reg = self.registry()
        run = J.submit(self.twin, self.models, w, "alice", r["revision"], registry=reg)
        for _ in range(4):
            J.work_once(self.twin, self.models, w, "w1", registry=reg)
        with self.assertRaises(Crash):
            J.work_once(self.twin, self.models, w, "w1", registry=reg, crash=crash_at("published"))
        self.assertEqual(J.report(self.twin, w, run)["state"], "RUNNING")
        self.assertIsNone(J.work_once(self.twin, self.models, w, "w2", registry=reg))
        rep = J.report(self.twin, w, run)
        self.assertEqual(rep["state"], "COMPLETED")
        with self.twin.tx(w) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM twin.event_log WHERE workspace=%s AND run=%s AND what LIKE 'terminal:%%'", (w, run)).fetchone()[0], 1)

    def test_empty_model_completes_with_not_applicable_checks(self):
        w = self.ws()
        r1 = self.seed(w, [asset("only")])
        r2 = self.models.commit(w, [{"op": "remove", "kind": "asset", "id": "only"}], author="alice", expected_head=r1["revision"])
        reg = self.registry()
        run = J.submit(self.twin, self.models, w, "alice", r2["revision"], registry=reg)
        self.assertEqual(J.drain(self.twin, self.models, w, "w", registry=reg), 5)
        rep = J.report(self.twin, w, run)
        self.assertEqual(rep["state"], "COMPLETED")
        self.assertEqual(rep["checks"]["spof.delta"]["verdict"], "NOT_APPLICABLE")
        self.assertEqual(rep["checks"]["service.impact"]["verdict"], "NOT_APPLICABLE")

    def test_a_refused_engine_answer_settles_as_not_evaluated(self):
        class NoWitness(CountingEngine):
            def answer(self, check, baseline, candidate, params):
                return {"verdict": "FAIL", "evaluated": 1, "total": 1} if check == "model.integrity" else super().answer(check, baseline, candidate, params)
        w = self.ws(); r = self.seed(w); reg = self.registry(NoWitness())
        run = J.submit(self.twin, self.models, w, "alice", r["revision"], registry=reg)
        self.assertEqual(J.drain(self.twin, self.models, w, "w", registry=reg, lease_s=0), 5)
        rep = J.report(self.twin, w, run)
        self.assertEqual(rep["state"], "COMPLETED")
        self.assertEqual(rep["checks"]["model.integrity"], {"verdict": "NOT_EVALUATED", "reason": "result rejected: fail-without-witness"})
        self.assertNotEqual(rep["aggregate"], "PASS")

    # ---------------------------------------------------------------- AC-1.13
    def test_ac_1_13_same_manifest_reuses_cache_with_distinct_revision_ids(self):
        w = self.ws(); r1 = self.seed(w)
        r2 = self.models.commit(w, [asset("tmp")], author="alice", expected_head=r1["revision"])
        r3 = self.models.commit(w, [{"op": "remove", "kind": "asset", "id": "tmp"}], author="alice", expected_head=r2["revision"])
        self.assertEqual(r3["manifest_id"], r1["manifest_id"])
        eng = CountingEngine(); reg = self.registry(eng)
        a = J.submit(self.twin, self.models, w, "alice", r1["revision"], registry=reg)
        J.drain(self.twin, self.models, w, "w", registry=reg)
        calls = eng.calls
        b = J.submit(self.twin, self.models, w, "alice", r3["revision"], registry=reg)
        J.drain(self.twin, self.models, w, "w", registry=reg)
        ra, rb = J.report(self.twin, w, a), J.report(self.twin, w, b)
        self.assertEqual(eng.calls, calls)
        self.assertEqual(ra["envelope"]["revision_id"], r1["revision"])
        self.assertEqual(rb["envelope"]["revision_id"], r3["revision"])
        self.assertEqual(ra["envelope"]["manifest_id"], rb["envelope"]["manifest_id"])
        self.assertEqual(ra["envelope"]["cache_hits"], [])
        self.assertEqual(len(rb["envelope"]["cache_hits"]), 5)
        self.assertEqual(ra["aggregate"], rb["aggregate"])
        self.assertEqual(ra["checks"], rb["checks"])

    # ---------------------------------------------------------------- AC-1.32
    def test_ac_1_32_no_cross_tenant_hit_and_every_key_input_misses(self):
        w1, w2 = self.ws("t1"), self.ws("t2")
        r1, r2 = self.seed(w1), self.seed(w2)
        self.assertEqual(r1["manifest_id"], r2["manifest_id"])
        eng = CountingEngine(); reg = self.registry(eng)
        J.submit(self.twin, self.models, w1, "alice", r1["revision"], registry=reg); J.drain(self.twin, self.models, w1, "w", registry=reg)
        run = J.submit(self.twin, self.models, w2, "alice", r2["revision"], registry=reg); J.drain(self.twin, self.models, w2, "w", registry=reg)
        self.assertEqual(J.report(self.twin, w2, run)["envelope"]["cache_hits"], [])
        same = J.submit(self.twin, self.models, w2, "alice", r2["revision"], registry=reg); J.drain(self.twin, self.models, w2, "w", registry=reg)
        self.assertEqual(len(J.report(self.twin, w2, same)["envelope"]["cache_hits"]), 5)
        for change in ({"vendor_profiles": {"cisco-ios": "2"}}, {"overrides": {"assume": "x"}}, {"seed": 7}):
            run = J.submit(self.twin, self.models, w2, "alice", r2["revision"], registry=reg, **change)
            J.drain(self.twin, self.models, w2, "w", registry=reg)
            self.assertEqual(J.report(self.twin, w2, run)["envelope"]["cache_hits"], [], change)
        other = self.registry(CountingEngine(version="2.0.1"))
        run = J.submit(self.twin, self.models, w2, "alice", r2["revision"], registry=other)
        J.drain(self.twin, self.models, w2, "w", registry=other)
        self.assertEqual(J.report(self.twin, w2, run)["envelope"]["cache_hits"], [])

    # ---------------------------------------------------------------- AC-1.34
    def test_ac_1_34_crash_at_each_step_leaves_no_or_one_revision(self):
        for point in ("after-content", "mid-transaction", "before-commit"):
            w = self.ws()
            with self.assertRaises(Crash):
                self.models.commit(w, [asset("a")], author="alice", expected_head=None, idempotency_key="k1", crash=crash_at(point))
            with self.models.tx(w) as c:
                self.assertEqual(c.execute("SELECT count(*) FROM model.revision WHERE workspace=%s", (w,)).fetchone()[0], 0, point)
                self.assertEqual(c.execute("SELECT count(*) FROM model.entity_version WHERE workspace=%s", (w,)).fetchone()[0], 0, point)
            self.assertIsNone(self.models.head(w), point)
            first = self.models.commit(w, [asset("a")], author="alice", expected_head=None, idempotency_key="k1")
            again = self.models.commit(w, [asset("a")], author="alice", expected_head=None, idempotency_key="k1")
            self.assertEqual(first["revision"], again["revision"], point)
            self.assertEqual(self.models.head(w), first["revision"], point)
            with self.models.tx(w) as c:
                self.assertEqual(c.execute("SELECT count(*) FROM model.revision WHERE workspace=%s", (w,)).fetchone()[0], 1, point)

    def test_ac_1_34_crash_before_settle_retry_returns_same_revision(self):
        w = self.ws()
        first = self.models.commit(w, [asset("a")], author="alice", expected_head=None, idempotency_key="k2")
        # The job died after the commit and before settling; its retry replays the same key.
        retry = self.models.commit(w, [asset("a")], author="alice", expected_head=None, idempotency_key="k2")
        self.assertEqual(retry["revision"], first["revision"])
        self.assertTrue(retry["replayed"])

    # ---------------------------------------------------------------- AC-1.35
    def big(self, n, spof_at=None):
        ops = [asset("svc", "service", 5)]
        for i in range(n):
            ops.append(asset("n%03d" % i))
        if spof_at is not None:
            ops.append(rel("svc", "n%03d" % spof_at))
        return ops

    def test_ac_1_35_partial_coverage_is_not_evaluated_and_incomplete(self):
        w = self.ws()
        base = self.seed(w, self.big(98))
        cand = self.models.commit(w, [asset("n098")], author="alice", expected_head=base["revision"])
        prof = {"profile_id": "service-change", "version": 1}
        reg = self.registry()
        run = J.submit(self.twin, self.models, w, "alice", cand["revision"], baseline=base["revision"], budget=60, registry=reg, **prof)
        J.drain(self.twin, self.models, w, "w", registry=reg)
        rep = J.report(self.twin, w, run)
        self.assertEqual(rep["checks"]["spof.delta"], {"verdict": "NOT_EVALUATED", "reason": "partial 60/100"})
        self.assertEqual(rep["checks"]["service.impact"]["verdict"], "NOT_EVALUATED")
        self.assertEqual(rep["aggregate"], "INCOMPLETE")

    def test_ac_1_35_violation_within_budget_is_fail_with_witness(self):
        w = self.ws()
        base = self.seed(w, self.big(100))
        cand = self.models.commit(w, [rel("svc", "n010")], author="alice", expected_head=base["revision"])
        reg = self.registry()
        run = J.submit(self.twin, self.models, w, "alice", cand["revision"], baseline=base["revision"], budget=60, registry=reg)
        J.drain(self.twin, self.models, w, "w", registry=reg)
        with self.twin.tx(w) as c:
            v, wit = c.execute("SELECT verdict, witness FROM twin.result WHERE workspace=%s AND run=%s AND question='spof.delta'", (w, run)).fetchone()
        self.assertEqual(v, "FAIL")
        self.assertIn("n010", wit)
        # service.impact (gating) finds it too, within the first 60 failures.
        self.assertEqual(J.report(self.twin, w, run)["aggregate"], "FAIL")

    # ---------------------------------------------------------------- AC-1.36
    def test_ac_1_36_cancel_keeps_completed_checks_and_is_incomplete(self):
        w = self.ws(); r = self.seed(w); reg = self.registry()
        run = J.submit(self.twin, self.models, w, "alice", r["revision"], registry=reg)
        J.work_once(self.twin, self.models, w, "w", registry=reg)
        J.work_once(self.twin, self.models, w, "w", registry=reg)
        sealed = J.cancel(self.twin, w, run)
        self.assertEqual(sealed["state"], "CANCELLED")
        rep = J.report(self.twin, w, run)
        self.assertEqual(rep["state"], "CANCELLED")
        self.assertEqual(rep["aggregate"], "INCOMPLETE")
        done = [k for k, d in rep["checks"].items() if d["verdict"] != "NOT_EVALUATED"]
        self.assertEqual(len(done), 2)
        self.assertEqual(sorted(d["reason"] for d in rep["checks"].values() if d["verdict"] == "NOT_EVALUATED"), ["cancelled"] * 3)
        # A late worker can publish nothing after the seal.
        self.assertIsNone(J.work_once(self.twin, self.models, w, "w", registry=reg))

    def test_ac_1_36_cancel_after_gating_fail_is_fail(self):
        w = self.ws()
        base = self.seed(w, [asset("app", "service", 5), asset("host"), asset("cache"), rel("app", "host", "runs_on")])
        # The candidate makes the critical service depend on a single cache: a gating service.impact FAIL.
        cand = self.models.commit(w, [rel("app", "cache")], author="alice", expected_head=base["revision"])
        reg = self.registry()
        run = J.submit(self.twin, self.models, w, "alice", cand["revision"], baseline=base["revision"], registry=reg)
        while True:
            out = J.work_once(self.twin, self.models, w, "w", registry=reg)
            self.assertIsNotNone(out, "no gating FAIL was produced")
            with self.twin.tx(w) as c:
                fails = c.execute("SELECT count(*) FROM twin.result WHERE workspace=%s AND run=%s AND verdict='FAIL' AND question IN "
                                  "('model.integrity','invariants','service.impact')", (w, run)).fetchone()[0]
            if fails:
                break
        J.cancel(self.twin, w, run)
        rep = J.report(self.twin, w, run)
        self.assertEqual((rep["state"], rep["aggregate"]), ("CANCELLED", "FAIL"))

    # ---------------------------------------------------------------- AC-1.37
    def test_ac_1_37_upgrade_mid_run_keeps_pinned_versions(self):
        w = self.ws(); r = self.seed(w)
        old = CountingEngine(); reg = self.registry(old)
        run = J.submit(self.twin, self.models, w, "alice", r["revision"], registry=reg)
        J.work_once(self.twin, self.models, w, "w", registry=reg)
        new = CountingEngine(version="2.1.0")
        reg.register(new)
        J.drain(self.twin, self.models, w, "w", registry=reg)
        self.assertEqual(new.calls, 0)
        self.assertEqual(old.calls, 5)
        rep = J.report(self.twin, w, run)
        self.assertEqual(rep["envelope"]["engines"], {logical.NAME: logical.VERSION})
        with self.twin.tx(w) as c:
            versions = {b["engine"]["version"] for (b,) in c.execute("SELECT body FROM twin.result WHERE workspace=%s AND run=%s", (w, run))}
        self.assertEqual(versions, {logical.VERSION})
        # A run planned after the upgrade pins the new version.
        later = J.submit(self.twin, self.models, w, "alice", r["revision"], registry=reg)
        self.assertEqual(J.report(self.twin, w, later)["envelope"]["engines"], {logical.NAME: "2.1.0"})

    def test_ac_1_37_pinned_version_gone_is_not_evaluated(self):
        w = self.ws(); r = self.seed(w)
        reg = self.registry()
        run = J.submit(self.twin, self.models, w, "alice", r["revision"], registry=reg)
        fresh = contract.Registry([CountingEngine(version="9.9.9")])   # e.g. a restarted process after an upgrade
        J.drain(self.twin, self.models, w, "w", registry=fresh)
        rep = J.report(self.twin, w, run)
        self.assertEqual(rep["aggregate"], "INCOMPLETE")
        self.assertTrue(all(d["reason"] == "pinned engine version unavailable" for d in rep["checks"].values() if d["verdict"] == "NOT_EVALUATED"))

    # ---------------------------------------------------------------- AC-1.45 / AC-1.46
    def test_ac_1_46_stale_attempt_publishes_no_result_and_no_cache_entry(self):
        w = self.ws(); r = self.seed(w); reg = self.registry()
        run = J.submit(self.twin, self.models, w, "alice", r["revision"], registry=reg)
        stale = W.claim(self.twin, w, "w1", lease_s=0, run=run)
        fresh = W.claim(self.twin, w, "w2", lease_s=60, run=run, question=stale["question"])
        self.assertEqual(fresh["job"], stale["job"])
        out = W.publish(self.twin, w, stale["job"], stale["attempt"], verdict="PASS", evaluated=1, total=1, digest="d",
                        cache=("k-stale", {"verdict": "PASS"}))
        self.assertEqual(out, "rejected:stale-attempt")
        with self.twin.tx(w) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM twin.engine_cache WHERE workspace=%s", (w,)).fetchone()[0], 0)
            self.assertEqual(c.execute("SELECT count(*) FROM twin.result WHERE workspace=%s", (w,)).fetchone()[0], 0)

    def test_ac_1_45_concurrent_cancel_and_finish_leave_one_terminal_record(self):
        for _ in range(25):
            w = self.ws(); r = self.seed(w); reg = self.registry()
            run = J.submit(self.twin, self.models, w, "alice", r["revision"], registry=reg)
            for _ in range(4):
                J.work_once(self.twin, self.models, w, "w", registry=reg)
            barrier = threading.Barrier(2)
            seals = []
            def finish():
                barrier.wait(); J.drain(self.twin, self.models, w, "w", registry=reg)
            def stop():
                barrier.wait(); seals.append(J.cancel(self.twin, w, run))
            ts = [threading.Thread(target=finish), threading.Thread(target=stop)]
            [t.start() for t in ts]; [t.join() for t in ts]
            with self.twin.tx(w) as c:
                terminals = c.execute("SELECT count(*) FROM twin.event_log WHERE workspace=%s AND run=%s AND what LIKE 'terminal:%%'", (w, run)).fetchone()[0]
            self.assertEqual(terminals, 1)
            rep = J.report(self.twin, w, run)
            self.assertEqual(seals[0]["state"], rep["state"])
            self.assertEqual(seals[0]["aggregate"], rep["aggregate"])
            # The unlinked seed has new single points of failure, so a completed run is FAIL; a cancelled one keeps
            # a gating FAIL only if service.impact was answered before the seal.
            self.assertIn(rep["aggregate"], ("FAIL", "INCOMPLETE"))
            self.assertEqual(rep["exit_code"], {"FAIL": 1, "INCOMPLETE": 3}[rep["aggregate"]])


if __name__ == "__main__":
    unittest.main()
