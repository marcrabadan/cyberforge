"""Project Phase 3.1 diagnostics for NET-01 (conservative flow scope) and SIM-01 (effective state).

Fixtures 3, 4, 5 (simulation side) and 6 of the remediation brief. Expected values are read from
hand-authored JSON in tests/fixtures/phase3_1/; the models under test never produce them.
"""
import copy
import json
import unittest
from pathlib import Path

from diagnostics.phase3_1 import kernel as K
from diagnostics.phase3_1 import scope as S

FIX = Path(__file__).resolve().parent / "fixtures" / "phase3_1"
SCOPE = json.loads((FIX / "flow_scope_cases.json").read_text())
TL = json.loads((FIX / "simulation_timelines.json").read_text())


def candidate(base, patch):
    cand = copy.deepcopy(base)
    cand.setdefault("acls", {}).update(patch.get("acls", {}))
    cand["links"] += [list(l) for l in patch.get("add_links", [])]
    down = {tuple(l) for l in patch.get("down_links", [])}
    cand["links"] = [[a, b, "down" if (a, b) in down else "up"] for a, b, *_ in cand["links"]]
    return cand


def gate(results):
    vs = set(results.values())
    if not vs:
        return "NOT_APPLICABLE"
    return "FAIL" if "FAIL" in vs else "INCOMPLETE" if "NOT_EVALUATED" in vs else "PASS"


class FlowScopeTest(unittest.TestCase):
    """Fixture 3: a transit-only change includes every relevant required flow."""

    def test_cases(self):
        flows = SCOPE["flows"]
        for case in SCOPE["cases"]:
            with self.subTest(case=case["id"], why=case["why"]):
                exp = case["expect"]
                states = {"baseline": candidate(SCOPE["baseline"], {}), "candidate": candidate(SCOPE["baseline"], case["candidate_patch"])}
                questions, _ = S.question_universe(flows)
                self.assertEqual(sorted({q["flow"] for q in questions}), exp["universe_flows"])
                self.assertEqual({q["state"] for q in questions}, {"baseline", "candidate"})
                results = S.evaluate(questions, flows, states, case.get("budget", 10_000))
                got = {f: {st: results[(f, st)] for st in ("baseline", "candidate")} for f in exp["universe_flows"]}
                self.assertEqual(got, exp["results"])
                self.assertEqual(gate({k: v for k, v in results.items() if k[1] == "candidate"}), exp["gating_candidate"])
                # The refuted Phase 2 selector, for contrast: it reproduces the review counterexample.
                legacy = S.legacy_selector(flows, case["changed_entities"])
                self.assertEqual(legacy, exp["legacy_universe"])
                if "legacy_gating_candidate" in exp:
                    lr = {k: v for k, v in results.items() if k[1] == "candidate" and k[0] in legacy}
                    self.assertEqual(gate(lr), exp["legacy_gating_candidate"])
                for f in exp.get("legacy_omits_failing", []):
                    self.assertNotIn(f, legacy)
                    self.assertEqual(results[(f, "candidate")], "FAIL")

    def test_every_question_names_direction_quantifier_and_state(self):
        questions, _ = S.question_universe(SCOPE["flows"])
        for q in questions:
            self.assertTrue({"flow", "state", "direction", "quantifier", "proto", "port"} <= set(q))
        self.assertEqual(len(questions), 2 * len(SCOPE["flows"]))

    def test_pruning_without_an_accepted_superset_proof_falls_back_to_the_full_universe(self):
        full, _ = S.question_universe(SCOPE["flows"])
        pruned, note = S.question_universe(SCOPE["flows"], pruning_proof={"claims": ["F3"]})
        self.assertEqual(pruned, full)
        self.assertIn("pruning rejected", note)


class EffectiveStateTest(unittest.TestCase):
    """Fixtures 4, 5 and 6: link failure invalidates stale results; late results never win; replay."""

    def setUp(self):
        self.sp, self.ap = TL["single_path"], TL["alternate_path"]

    def test_link_failure_invalidates_outdated_connectivity(self):
        k = K.Kernel(self.sp)
        k.run()
        self.assertEqual(k.intervals(), self.sp["expect"]["intervals"])
        d = {e["t"]: e["digest"] for e in k.epochs}
        rel = self.sp["expect"]["digest_relations"]
        self.assertEqual(d[0] == d[20], rel["t0_equals_t20"])
        self.assertEqual(d[0] == d[10], rel["t0_equals_t10"])
        self.assertEqual(k.manifest_id, K.Kernel(self.sp).manifest_id)  # configuration never changed

    def test_naive_manifest_keyed_reuse_reproduces_the_review_counterexample(self):
        k = K.naive_manifest_cache_run(self.sp)
        self.assertEqual(k.intervals(), self.sp["expect"]["naive_manifest_cache_intervals"])
        self.assertNotEqual(k.intervals(), self.sp["expect"]["intervals"])

    def test_old_answer_delivered_for_a_new_epoch_is_rejected(self):
        first = {}

        def deliver(kern, pending):
            answers = [kern.answer(r) for r in pending]
            if kern.clock == 0:
                first["answers"] = answers
                return answers
            return first["answers"] + answers          # the t=0 PASS arrives first at every later epoch
        k = K.Kernel(self.sp)
        k.run(deliver=deliver)
        self.assertEqual(k.intervals(), self.sp["expect"]["intervals"])
        self.assertEqual(len([r for r in k.rejected if r["t"] == 10]), 2)
        # At t=20 the effective state equals t=0, so the t=0 answers carry a matching identity: content
        # reuse is correct, and the fresh duplicates are refused as already settled.
        self.assertEqual(len([r for r in k.rejected if r["t"] == 20]), 2)

    def test_timeout_then_late_result_never_produces_up(self):
        held = {}

        def deliver(kern, pending):
            if kern.clock == 10:
                held["late"] = [kern.answer(r) for r in pending]
                return [None]                            # deadline: barrier closes with nothing
            return held.get("late", []) + [kern.answer(r) for r in pending]
        k = K.Kernel(self.sp)
        k.run(deliver=deliver)
        self.assertEqual(k.intervals(), self.sp["expect"]["timeout_at_10_intervals"])
        self.assertTrue(all(r["reason"] == "stale-or-unrequested" for r in k.rejected if r["t"] == 20))
        self.assertEqual(len([r for r in k.rejected if r["t"] == 20]), 2)

    def test_reordered_delivery_within_an_epoch_is_equivalent(self):
        cold = K.Kernel(self.sp)
        cold.run()
        rev = K.Kernel(self.sp)
        rev.run(deliver=lambda kern, pending: list(reversed([kern.answer(r) for r in pending])))
        self.assertEqual(rev.log_digest(), cold.log_digest())

    def test_same_instant_events_settle_as_one_tick(self):
        k = K.Kernel(self.ap)
        k.run()
        self.assertEqual(k.intervals(), self.ap["expect"]["intervals"])
        self.assertEqual([[e["t"], e["state"]] for e in k.epochs], self.ap["expect"]["epoch_states"])

    def test_replay_cold_warm_checkpoint_and_permuted_input_are_equivalent(self):
        for sc in (self.sp, self.ap):
            cold = K.Kernel(sc)
            cold.run()
            cache = {}
            K.Kernel(sc).run(cache=cache)
            warm = K.Kernel(sc)
            warm.run(cache=cache)
            cp = K.Kernel(sc).run(stop_at=15)
            resumed = K.Kernel.resume(sc, json.loads(json.dumps(cp)))
            resumed.run()
            permuted = dict(sc, events=list(reversed(sc["events"])))
            perm = K.Kernel(permuted)
            perm.run()
            self.assertEqual({cold.log_digest(), warm.log_digest(), resumed.log_digest(), perm.log_digest()}, {cold.log_digest()})

    def test_cache_and_engine_reject_malformed_or_wrong_identity_answers(self):
        cache = {}
        cold = K.Kernel(self.sp)
        cold.run(cache=cache)
        cut = [key for key, answer in cache.items() if answer["verdict"] == "FAIL"]
        self.assertEqual(len(cut), 2)
        for change in ({"verdict": "INVALID"}, {"engine": "retired"}, {"digest": "older"},
                       {"question": "unrequested"}, None):
            with self.subTest(change=change):
                warm_cache = dict(cache)
                for key in cut:
                    warm_cache[key] = dict(cache[key], **change) if change else "PASS"
                warm = K.Kernel(self.sp)
                warm.run(cache=warm_cache)
                self.assertEqual(warm.intervals(), [[0, 10, "UP"], [10, 20, "DOWN"], [20, 30, "UP"]])
                self.assertEqual(warm.log_digest(), cold.log_digest())
                self.assertEqual([r["source"] for r in warm.rejected], ["cache", "cache"])
                self.assertEqual(warm_cache, cache)
        damaged = dict(cache)
        for key in cut:
            damaged[key] = {"verdict": "PASS"}
        unavailable = K.Kernel(self.sp)
        unavailable.run(cache=damaged, deliver=lambda kernel, requests: [None])
        self.assertEqual(unavailable.intervals()[1], [10, 20, "NOT_EVALUATED"])

    def test_service_requires_proven_provider_evidence(self):
        # The default single provider requires both directions. The explicitly redundant
        # service has two independent providers, each requiring one flow.
        alternatives = {"providers": {"a": ["Q1"], "b": ["Q2"]}, "min_providers": 1}
        cases = [
            (None, ["UNKNOWN", "UNKNOWN"], "UNKNOWN"), (None, ["PASS", None], "NOT_EVALUATED"),
            (None, ["PASS", "NOT_APPLICABLE"], "NOT_EVALUATED"), (None, ["FAIL", "UNKNOWN"], "DOWN"),
            (alternatives, ["PASS", "UNKNOWN"], "UP"), (alternatives, ["PASS", None], "UP"),
            (alternatives, ["FAIL", "UNKNOWN"], "UNKNOWN"), (alternatives, ["FAIL", None], "NOT_EVALUATED"),
            (alternatives, ["FAIL", "FAIL"], "DOWN"),
            (dict(alternatives, min_providers=2), ["PASS", "UNKNOWN"], "UNKNOWN"),
        ]
        for service, outcomes, expected in cases:
            with self.subTest(service=service, outcomes=outcomes):
                sc = dict(self.sp, events=[])
                if service:
                    sc["service"] = service
                k = K.Kernel(sc)
                by_id = dict(zip(("Q1", "Q2"), outcomes))
                k.run(deliver=lambda kernel, requests: [dict(r, verdict=by_id[r["question"]])
                                                        for r in requests if by_id[r["question"]] is not None])
                self.assertEqual(k.intervals(), [[0, 30, expected]])
        empty = K.Kernel(dict(self.sp, flows=[], events=[]))
        empty.run()
        self.assertEqual(empty.intervals(), [[0, 30, "NOT_EVALUATED"]])

    def test_changed_provider_quorum_cannot_reuse_a_checkpoint(self):
        service = {"providers": {"a": ["Q1"], "b": ["Q2"]}, "min_providers": 1}
        checkpoint = K.Kernel(dict(self.sp, service=service)).run(stop_at=10)
        with self.assertRaises(ValueError):
            K.Kernel(dict(self.sp, service={"providers": {"a": ["Q1"]}, "min_providers": 1}))
        with self.assertRaises(RuntimeError):
            K.Kernel.resume(dict(self.sp, service=dict(service, min_providers=2)), checkpoint)

    def test_replay_refuses_an_unavailable_engine_version(self):
        cp = K.Kernel(self.sp).run(stop_at=15)
        cp["engine"] = "ref-l3@0"
        with self.assertRaises(RuntimeError):
            K.Kernel.resume(self.sp, cp)

    def test_each_fact_kind_has_one_writer(self):
        f = K.Facts()
        f.write("kernel", "link_state", "L2", "down")
        for producer, kind in (("l3", "link_state"), ("kernel", "flow_verdict"), ("l3", "service_state"), ("f1", "flow_verdict")):
            with self.assertRaises(K.OwnershipError):
                f.write(producer, kind, "x", "y")


if __name__ == "__main__":
    unittest.main()
