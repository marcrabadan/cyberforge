"""Project Phase 3.1 diagnostics for ENG-01 (one terminal verdict) and DATA-02 (fenced publication).

Expected outcomes come from tests/fixtures/phase3_1/verdict_truth_table.json and from the
hand-stated expectations below; no expected value is computed by the model under test.
Set CYBERFORGE_DATABASE_URL to repeat the SQL cases on real PostgreSQL.
"""
import itertools
import json
import os
import tempfile
import threading
import unittest
import uuid
from pathlib import Path

from diagnostics.phase3_1 import fencing
from diagnostics.phase3_1 import verdict as V

FIX = Path(__file__).resolve().parent / "fixtures" / "phase3_1"
TABLE = json.loads((FIX / "verdict_truth_table.json").read_text())
PG_URL = os.getenv("CYBERFORGE_DATABASE_URL")


def plan(name):
    return tuple(V.Check(c["id"], c["gating"], tuple(c["questions"]), c.get("not_applicable_proof", ""))
                 for c in TABLE["_plans"][name])


def replay(case, events=None):
    run = V.Run(plan=plan(case["plan"]))
    outcomes, rejected = {}, []
    for i, ev in enumerate(events or case["events"]):
        if ev[0] == "publish":
            opts = ev[3] if len(ev) > 3 else {}
            cov = tuple(opts["coverage"]) if "coverage" in opts else None
            outcomes[str(i)] = run.publish(ev[1], ev[2], witness=opts.get("witness"), coverage=cov, digest=opts.get("digest"))
        else:
            before = run.state
            {"cancel": run.cancel, "finalize": run.finalize, "error": run.system_error}[ev[0]]()
            if before != V.RUNNING:
                rejected.append({"cancel": "CANCELLED", "finalize": "COMPLETED", "error": "ERROR"}[ev[0]])
    return run, outcomes, rejected


class VerdictTruthTableTest(unittest.TestCase):
    def test_every_row_matches_the_independent_table(self):
        for case in TABLE["cases"]:
            with self.subTest(case=case["id"], why=case["why"]):
                run, outcomes, rejected = replay(case)
                exp = case["expect"]
                self.assertEqual(run.sealed["state"], exp["terminal_state"])
                self.assertEqual(run.sealed["aggregate"], exp["aggregate"])
                self.assertEqual(run.sealed["exit_code"], exp["exit_code"])
                for idx, want in exp.get("publish_outcomes", {}).items():
                    self.assertEqual(outcomes[idx], want)
                self.assertEqual(rejected, exp.get("rejected_terminal", []))

    def test_result_arrival_order_does_not_change_the_verdict(self):
        """Permute every publish that precedes the first terminal event (at most 720 orders)."""
        for case in TABLE["cases"]:
            evs = case["events"]
            first_terminal = next(i for i, e in enumerate(evs) if e[0] != "publish")
            head, tail = evs[:first_terminal], evs[first_terminal:]
            for perm in itertools.islice(itertools.permutations(head), 720):
                run, _, _ = replay(case, list(perm) + tail)
                self.assertEqual(run.sealed["aggregate"], case["expect"]["aggregate"], (case["id"], perm))

    def test_no_false_pass_on_any_non_complete_or_unsealed_state(self):
        for case in TABLE["cases"]:
            run, _, _ = replay(case)
            if run.sealed["aggregate"] == "PASS":
                self.assertEqual(run.sealed["state"], V.COMPLETED)
                gates = [c for c in run.plan if c.gating]
                self.assertTrue(all(run.sealed["checks"][c.id] in (V.PASS, V.NOT_APPLICABLE) for c in gates))
                self.assertIn(V.PASS, [run.sealed["checks"][c.id] for c in gates])

    def test_every_surface_projects_the_same_sealed_record(self):
        for case in TABLE["cases"]:
            run, _, _ = replay(case)
            views = [V.render(run.sealed, s) for s in ("api", "cli", "report", "webhook")]
            self.assertEqual({v["aggregate"] for v in views}, {case["expect"]["aggregate"]})
            self.assertEqual(views[1]["exit_code"], case["expect"]["exit_code"])
        with self.assertRaises(ValueError):
            V.render(None, "cli")


class SupersededRuleTest(unittest.TestCase):
    """Runs the Project Phase 2 aggregate (SIMULATION_FIDELITY §5.2 before Project Phase 3.1) on the same
    event sequences, as a surface that recomputes from every result it has received would. The
    expected outputs below were derived by hand from the old rule text, not by running it.

    Old rule as implemented here: a check's verdict is the worst of the results received for it
    (FAIL > NOT_EVALUATED > UNKNOWN > PASS > NOT_APPLICABLE; a PASS with partial coverage is
    NOT_EVALUATED); checks with no received result are not considered; there is no plan, no seal,
    no ERROR state and no rule for cancellation; results for unknown questions are ignored.
    """
    OLD = {"T01": "PASS", "T02": "PASS", "T03": "FAIL", "T04": "FAIL", "T05": "PASS", "T06": "PASS",
           "T07": "PASS", "T08": "UNKNOWN", "T09": "INCOMPLETE", "T10": "INCOMPLETE", "T11": "INCOMPLETE",
           "T12": "PASS", "T13": "PASS", "T14": "PASS", "T15": "FAIL", "T16": "INCOMPLETE", "T17": "FAIL",
           "T18": "FAIL", "T19": "FAIL", "T20": "PASS", "T21": "PASS", "T22": "PASS"}
    RANK = {"FAIL": 4, "NOT_EVALUATED": 3, "UNKNOWN": 2, "PASS": 1, "NOT_APPLICABLE": 0}

    def old_aggregate(self, case):
        owner = {q: c for c in TABLE["_plans"][case["plan"]] for q in c["questions"]}
        got = {}
        for ev in case["events"]:
            if ev[0] != "publish" or ev[1] not in owner:
                continue
            v = ev[2]
            opts = ev[3] if len(ev) > 3 else {}
            if v == "PASS" and "coverage" in opts and opts["coverage"][0] < opts["coverage"][1]:
                v = "NOT_EVALUATED"
            cid = owner[ev[1]]["id"]
            if cid not in got or self.RANK[v] > self.RANK[got[cid]]:
                got[cid] = v
        gating = [v for cid, v in got.items() if next(c for c in TABLE["_plans"][case["plan"]] if c["id"] == cid)["gating"]]
        if "FAIL" in gating:
            return "FAIL"
        if "NOT_EVALUATED" in gating:
            return "INCOMPLETE"
        if "UNKNOWN" in gating:
            return "UNKNOWN"
        if "PASS" in gating:
            return "PASS"
        return "INCOMPLETE"

    def test_old_rule_reproduces_the_review_defects_and_the_new_table_differs(self):
        differs, false_pass = set(), set()
        for case in TABLE["cases"]:
            old = self.old_aggregate(case)
            with self.subTest(case=case["id"]):
                self.assertEqual(old, self.OLD[case["id"]])
            if old != case["expect"]["aggregate"]:
                differs.add(case["id"])
                if old == "PASS":
                    false_pass.add(case["id"])
        self.assertEqual(differs, {"T05", "T07", "T12", "T13", "T17", "T18", "T19", "T20", "T21"})
        self.assertEqual(false_pass, {"T05", "T07", "T12", "T13", "T20", "T21"})


class _SqlContract:
    """Shared SQL cases; subclasses provide make_store()."""

    PLAN = (V.Check("G1", True, ("g1",)), V.Check("O1", False, ("o1",)))

    def setUp(self):
        self.store = self.make_store()
        self.run_id, self.job_id = "run-" + uuid.uuid4().hex[:8], "job-" + uuid.uuid4().hex[:8]
        self.store.create_run(self.run_id, self.job_id, self.PLAN)

    def results(self):
        return self.store.read("SELECT question, verdict, digest, attempt FROM results WHERE run_id = ? ORDER BY question", (self.run_id,))

    # Fixture 5 -- a late worker result cannot overwrite a newer authoritative result.
    def test_late_worker_result_cannot_overwrite_the_successor(self):
        s = self.store
        a1 = s.claim(self.job_id, "worker-1")
        self.assertEqual(a1, 1)
        s.expire_lease(self.job_id)                     # worker-1 pauses; its lease expires
        a2 = s.claim(self.job_id, "worker-2")
        self.assertEqual(a2, 2)
        self.assertEqual(s.publish_result(self.job_id, a2, self.run_id, "g1", "FAIL", "new", witness="w-new"), "accepted")
        self.assertEqual(s.publish_result(self.job_id, a1, self.run_id, "g1", "PASS", "old"), "rejected:stale-attempt")
        self.assertEqual(s.publish_event(self.job_id, a1, self.run_id, "epoch-10/g1", "old"), "rejected:stale-attempt")
        self.assertEqual(s.stage_effect(self.job_id, a1, self.run_id, "webhook:" + self.run_id, "old"), "rejected:stale-attempt")
        self.assertEqual(self.results(), [("g1", "FAIL", "new", 2)])

    def test_stale_worker_publishing_before_successor_publishes_is_still_fenced(self):
        s = self.store
        a1 = s.claim(self.job_id, "worker-1")
        s.expire_lease(self.job_id)
        s.claim(self.job_id, "worker-2")
        self.assertEqual(s.publish_result(self.job_id, a1, self.run_id, "g1", "PASS", "old"), "rejected:stale-attempt")
        self.assertEqual(self.results(), [])

    def test_late_result_after_cancellation_is_rejected_and_verdict_is_incomplete(self):
        s = self.store
        a = s.claim(self.job_id, "worker-1")
        self.assertEqual(s.publish_result(self.job_id, a, self.run_id, "g1", "PASS", "d"), "accepted")
        won, sealed = s.seal(self.run_id, V.CANCELLED)
        self.assertTrue(won)
        self.assertEqual((sealed["state"], sealed["aggregate"], sealed["exit_code"]), ("CANCELLED", "INCOMPLETE", 3))
        self.assertEqual(s.publish_result(self.job_id, a, self.run_id, "o1", "PASS", "d"), "rejected:terminal")
        won2, sealed2 = s.seal(self.run_id, V.COMPLETED, self.job_id, a)
        self.assertFalse(won2)
        self.assertEqual(sealed2, sealed)

    def test_events_and_effects_have_one_logical_identity(self):
        s = self.store
        a1 = s.claim(self.job_id, "worker-1")
        self.assertEqual(s.publish_event(self.job_id, a1, self.run_id, "epoch-0/g1", "d0"), "accepted")
        self.assertEqual(s.stage_effect(self.job_id, a1, self.run_id, "webhook:x", "e0"), "accepted")
        s.expire_lease(self.job_id)
        a2 = s.claim(self.job_id, "worker-2")            # retry replays from the start
        self.assertEqual(s.publish_event(self.job_id, a2, self.run_id, "epoch-0/g1", "d0"), "duplicate")
        self.assertEqual(s.publish_event(self.job_id, a2, self.run_id, "epoch-0/g1", "DIFFERENT"), "conflict")
        self.assertEqual(s.publish_event(self.job_id, a2, self.run_id, "epoch-10/g1", "d10"), "accepted")
        self.assertEqual(s.stage_effect(self.job_id, a2, self.run_id, "webhook:x", "e0"), "duplicate")
        events = s.read("SELECT seq, logical_op, digest FROM events WHERE run_id = ? ORDER BY seq", (self.run_id,))
        self.assertEqual(events, [(1, "epoch-0/g1", "d0"), (2, "epoch-10/g1", "d10")])
        self.assertEqual(s.read("SELECT COUNT(*) FROM outbox WHERE run_id = ?", (self.run_id,)), [(1,)])

    # Fixture 1 -- cancellation cannot produce two terminal verdicts, under real concurrency.
    def test_concurrent_cancel_and_finalize_seal_exactly_once(self):
        trials = 25
        for t in range(trials):
            run_id, job_id = f"race-{t}-{uuid.uuid4().hex[:6]}", f"rjob-{t}-{uuid.uuid4().hex[:6]}"
            self.store.create_run(run_id, job_id, self.PLAN)
            a = self.store.claim(job_id, "w")
            for q in ("g1", "o1"):
                self.store.publish_result(job_id, a, run_id, q, "PASS", "d")
            barrier, out = threading.Barrier(2), {}

            def go(name, fn):
                barrier.wait()
                out[name] = fn()
            threads = [threading.Thread(target=go, args=("cancel", lambda: self.store.seal(run_id, V.CANCELLED))),
                       threading.Thread(target=go, args=("final", lambda: self.store.seal(run_id, V.COMPLETED, job_id, a)))]
            for th in threads:
                th.start()
            for th in threads:
                th.join()
            winners = [k for k, (won, _) in out.items() if won]
            self.assertEqual(len(winners), 1, out)
            rows = self.store.read("SELECT state, sealed FROM runs WHERE id = ?", (run_id,))
            state, sealed = rows[0][0], json.loads(rows[0][1])
            expected = {"cancel": ("CANCELLED", "INCOMPLETE", 3), "final": ("COMPLETED", "PASS", 0)}[winners[0]]
            self.assertEqual((state, sealed["aggregate"], sealed["exit_code"]), expected)
            loser = [k for k in out if k not in winners][0]
            self.assertEqual(out[loser][1], sealed)    # the loser observes the winner's record

    def test_concurrent_stale_and_current_publishers_leave_one_result(self):
        s = self.store
        a1 = s.claim(self.job_id, "w1")
        s.expire_lease(self.job_id)
        a2 = s.claim(self.job_id, "w2")
        barrier, out = threading.Barrier(2), {}

        def go(name, att, verdict, digest):
            barrier.wait()
            out[name] = s.publish_result(self.job_id, att, self.run_id, "g1", verdict, digest, witness="w" if verdict == "FAIL" else None)
        ts = [threading.Thread(target=go, args=("old", a1, "PASS", "old")), threading.Thread(target=go, args=("new", a2, "FAIL", "new"))]
        for th in ts:
            th.start()
        for th in ts:
            th.join()
        self.assertEqual(out, {"old": "rejected:stale-attempt", "new": "accepted"})
        self.assertEqual(self.results(), [("g1", "FAIL", "new", 2)])


class SqliteFencingTest(_SqlContract, unittest.TestCase):
    def make_store(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        return fencing.sqlite_store(os.path.join(self._tmp.name, "fence.db"))


@unittest.skipUnless(PG_URL, "PostgreSQL service not configured")
class PostgresFencingTest(_SqlContract, unittest.TestCase):
    def make_store(self):
        store = fencing.postgres_store(PG_URL, "p31_" + uuid.uuid4().hex[:12])
        self.addCleanup(store.drop)
        return store


if __name__ == "__main__":
    unittest.main()
