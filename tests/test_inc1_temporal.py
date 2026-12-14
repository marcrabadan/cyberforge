"""Increment 1, slice 5: temporal kernel over model revisions (AC-1.18, 1.19, 1.20, 1.36 scenario part, 1.40)."""
import json
import unittest

from cyberforge.engines import contract, logical
from cyberforge.model import entities as E
from cyberforge.temporal.kernel import Kernel, ReplayRefused, replay


def model(*items):
    out = {}
    for it in items:
        e = E.normalize(it)
        out[E.key(e["kind"], e["id"])] = e
    E.validate(out)
    return out


def asset(i, kind="server", crit=3):
    return {"kind": "asset", "id": i, "attrs": {"type": kind, "hostname": i, "zone": "z", "criticality": crit}}


def rel(s, t, kind="depends_on", group=""):
    return {"kind": "relationship", "id": E.relationship_id(s, t, kind), "attrs": {"group": group} if group else {}}


HA = model(asset("svc", "service", 5), asset("fw-a"), asset("fw-b"), asset("db"), asset("app", "service", 4),
           rel("svc", "fw-a", group="ha"), rel("svc", "fw-b", group="ha"), rel("app", "svc"), rel("app", "db"))


def scenario(**kw):
    sc = {"manifest_id": "sha256:test", "horizon": 2000, "seed": 1, "failover": {"svc|ha": 30},
          "events": [{"t": 100, "kind": "firmware_upgrade", "target": "fw-a", "params": {"inject": "boot_loop", "rollback_after": 600}}]}
    sc.update(kw)
    return sc


def intervals(result, asset):
    return [(f, to, s) for a, f, to, s, _ in result["intervals"] if a == asset]


class UC06(unittest.TestCase):
    def test_ac_1_20_boot_loop_outage_equals_failover_timer_then_degraded_until_rollback(self):
        r = Kernel(scenario(), HA).run()
        self.assertEqual(r["status"], "COMPLETED")
        self.assertEqual(intervals(r, "svc"), [(0, 100, "UP"), (100, 130, "DOWN"), (130, 700, "DEGRADED"), (700, None, "UP")])
        self.assertEqual(intervals(r, "app"), [(0, 100, "UP"), (100, 130, "DOWN"), (130, None, "UP")])
        inject = next(e["seq"] for e in r["log"] if e["kind"] == "inject")
        by_seq = {e["seq"]: e for e in r["log"]}
        for a, f, to, state, cause in r["intervals"]:
            if f == 0:
                continue
            chain, seen = cause, []
            while chain is not None and chain != inject:
                seen.append(chain)
                chain = by_seq[chain]["cause"]
            self.assertEqual(chain, inject, (a, f, state, seen))

    def test_without_inject_the_upgrade_ends_after_its_duration(self):
        sc = scenario(events=[{"t": 100, "kind": "firmware_upgrade", "target": "fw-a", "params": {"duration": 50}}])
        r = Kernel(sc, HA).run()
        self.assertEqual(intervals(r, "svc"), [(0, 100, "UP"), (100, 130, "DOWN"), (130, 150, "DEGRADED"), (150, None, "UP")])

    def test_standby_failure_does_not_trigger_failover(self):
        sc = scenario(events=[{"t": 10, "kind": "fail", "target": "fw-b"}, {"t": 20, "kind": "restore", "target": "fw-b"}])
        r = Kernel(sc, HA).run()
        self.assertEqual(intervals(r, "svc"), [(0, 10, "UP"), (10, 20, "DEGRADED"), (20, None, "UP")])


class Determinism(unittest.TestCase):
    def random(self, seed):
        return scenario(seed=seed, events=scenario()["events"] + [{"t": 0, "kind": "random_failures", "target": "estate",
                                                                    "params": {"count": 2, "window": [200, 900], "repair": 40}}])

    def test_ac_1_18_same_seed_byte_identical(self):
        a, b = Kernel(self.random(7), HA), Kernel(self.random(7), HA)
        a.run(); b.run()
        self.assertEqual(a.canonical_log(), b.canonical_log())

    def test_ac_1_18_input_order_does_not_matter(self):
        sc = self.random(7)
        rev = dict(sc, events=list(reversed(sc["events"])))
        a, b = Kernel(sc, HA), Kernel(rev, HA)
        a.run(); b.run()
        self.assertEqual(a.canonical_log(), b.canonical_log())

    def test_ac_1_18_another_seed_changes_only_seeded_elements(self):
        logs = {}
        for seed in (7, 8, 9):
            k = Kernel(self.random(seed), HA); k.run()
            logs[seed] = k.log
        unseeded = {s: [(e["t"], e["kind"], e["target"]) for e in log if not e.get("seeded") and e["kind"] != "random_failures"
                        and not str(e["target"]).startswith("svc|")] for s, log in logs.items()}
        self.assertEqual(unseeded[7], unseeded[8])
        self.assertEqual(unseeded[7], unseeded[9])
        seeded = {s: [(e["t"], e["kind"], e["target"]) for e in log if e.get("seeded")] for s, log in logs.items()}
        self.assertTrue(len({json.dumps(v) for v in seeded.values()}) > 1)


class Checkpoints(unittest.TestCase):
    def test_ac_1_19_checkpoint_and_resume_equals_uninterrupted(self):
        full = Kernel(scenario(), HA); full.run()
        for until in (0, 100, 129, 130, 500):
            part = Kernel(scenario(), HA); part.run(until=until)
            resumed = Kernel.restore(scenario(), HA, part.checkpoint())
            resumed.run()
            self.assertEqual(resumed.canonical_log(), full.canonical_log(), until)

    def test_ac_1_19_branch_records_parent(self):
        part = Kernel(scenario(), HA); part.run(until=200)
        blob = part.checkpoint()
        b = Kernel.branch(scenario(), HA, blob, [{"t": 300, "kind": "fail", "target": "fw-b"}])
        r = b.run()
        self.assertEqual(r["parent"]["seq"], part.seq)
        self.assertEqual(r["parent"]["scenario"], part.identity())
        self.assertEqual(intervals(r, "svc")[-3:], [(130, 300, "DEGRADED"), (300, 700, "DOWN"), (700, None, "DEGRADED")])

    def test_ac_1_19_bounds_exceeded_is_incomplete_with_coverage(self):
        r = Kernel(scenario(bounds={"max_events": 2}), HA).run()
        self.assertEqual((r["status"], r["aggregate"]), ("INCOMPLETE", "INCOMPLETE"))
        self.assertEqual(r["coverage"]["events_processed"], 2)
        self.assertGreater(r["coverage"]["events_pending"], 0)

    def test_ac_1_36_cancelled_scenario_writes_a_final_checkpoint(self):
        r = Kernel(scenario(), HA).run(cancel_at=400)
        self.assertEqual((r["status"], r["aggregate"]), ("CANCELLED", "INCOMPLETE"))
        cp = json.loads(r["checkpoint"])
        self.assertEqual(cp["status"], "CANCELLED")
        self.assertEqual(cp["log"][-1]["kind"], "cancelled")
        # The checkpoint is usable: resuming finishes the run.
        k = Kernel.restore(scenario(), HA, r["checkpoint"])
        self.assertEqual(k.run()["status"], "COMPLETED")

    def test_restore_refuses_other_manifest_scenario_or_engine(self):
        part = Kernel(scenario(), HA); part.run(until=200)
        blob = part.checkpoint()
        with self.assertRaises(ReplayRefused):
            Kernel.restore(scenario(manifest_id="sha256:other"), HA, blob)
        with self.assertRaises(ReplayRefused):
            Kernel.restore(scenario(failover={"svc|ha": 31}), HA, blob)
        newer = contract.Registry([type("V2", (contract.LogicalEngine,), {"version": "2.1.0"})()])
        newer.register(contract.LogicalEngine())
        with self.assertRaises(ReplayRefused):
            Kernel.restore(scenario(engines={logical.NAME: "2.1.0"}), HA, blob, registry=newer)


class Replay(unittest.TestCase):
    def test_ac_1_40_replay_is_byte_identical(self):
        k = Kernel(scenario(), HA); k.run()
        same, _ = replay(scenario(engines={logical.NAME: logical.VERSION}), HA, k.canonical_log())
        self.assertTrue(same)

    def test_ac_1_40_replay_refused_when_pinned_version_missing(self):
        with self.assertRaises(ReplayRefused) as ctx:
            replay(scenario(engines={logical.NAME: "1.0.0"}), HA, "")
        self.assertIn("logical@1.0.0 is not installed", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()


class ReviewFollowUps(unittest.TestCase):
    """PR 19 review: recovery provenance, stale failover completions, dependency-induced takeovers."""

    def test_recovered_interval_names_the_event_that_restored_it(self):
        sc = scenario(failover={}, events=[{"t": 10, "kind": "fail", "target": "fw-b"},
                                           {"t": 20, "kind": "restore", "target": "fw-b"},
                                           {"t": 20, "kind": "fail", "target": "db"}])
        r = Kernel(sc, HA).run()
        by_seq = {e["seq"]: e for e in r["log"]}
        up = [i for i in r["intervals"] if i[0] == "svc" and i[1] == 20]
        self.assertEqual(len(up), 1)
        self.assertEqual(up[0][3], "UP")
        self.assertEqual((by_seq[up[0][4]]["kind"], by_seq[up[0][4]]["target"]), ("restore", "fw-b"))

    def test_stale_failover_completion_does_not_clear_a_newer_takeover(self):
        sc = scenario(events=[{"t": 10, "kind": "fail", "target": "fw-a"},
                              {"t": 20, "kind": "restore", "target": "fw-a"},
                              {"t": 25, "kind": "fail", "target": "fw-b"}])
        r = Kernel(sc, HA).run()
        self.assertEqual(intervals(r, "svc"), [(0, 10, "UP"), (10, 55, "DOWN"), (55, None, "DEGRADED")])

    def test_dependency_induced_failure_of_the_active_member_starts_failover(self):
        ha = model(asset("svc", "service", 5), asset("fw-a"), asset("fw-b"), asset("host"),
                   rel("svc", "fw-a", group="ha"), rel("svc", "fw-b", group="ha"), rel("fw-a", "host"))
        sc = scenario(events=[{"t": 10, "kind": "fail", "target": "host"}])
        r = Kernel(sc, ha).run()
        self.assertTrue(any(e["kind"] == "failover_start" for e in r["log"]))
        self.assertEqual(intervals(r, "svc"), [(0, 10, "UP"), (10, 40, "DOWN"), (40, None, "DEGRADED")])
