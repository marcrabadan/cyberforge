"""Increment 1, slice 2: logical engine v2, engine contract and registry, aggregation
(AC-1.6, 1.7, 1.8, 1.14, 1.21, 1.38, 1.43, 1.44; preflight part of AC-1.15/1.16)."""
import itertools
import time
import unittest

from cyberforge.engines import contract, logical
from cyberforge.model import entities as E
from cyberforge.twin import verdict as V
from cyberforge.validation import runner

def model(*items):
    out = {}
    for it in items:
        e = E.normalize(it)
        out[E.key(e["kind"], e["id"])] = e
    E.validate(out)
    return out

def asset(i, kind="server", crit=3):
    return {"kind": "asset", "id": i, "attrs": {"type": kind, "hostname": i, "zone": "z", "criticality": crit}}

def rel(s, t, kind="depends_on", group="", k=None):
    attrs = {"group": group} if group else {}
    if k is not None: attrs["k"] = k
    return {"kind": "relationship", "id": E.relationship_id(s, t, kind), "attrs": attrs}

def survive(service, sev="normal"):
    return {"kind": "invariant", "id": "inv-" + service, "attrs": {"type": "service_survives", "service": service, "failures": "any_single", "severity": sev}}

D, U = logical.DOWN, logical.UNKNOWN

class LogicalEngine(unittest.TestCase):
    def test_ac_1_6_two_of_three(self):
        m = logical.Model(model(asset("svc", "service", 5), *[asset(x) for x in "abc"], *[rel("svc", x, group="pool", k=2) for x in "abc"]))
        self.assertEqual(m.state({"a": D})["states"]["svc"], logical.UP)
        self.assertEqual(m.state({"a": D, "b": D})["states"]["svc"], D)

    def test_three_valued(self):
        m = logical.Model(model(asset("svc", "service"), asset("a"), asset("b"), rel("svc", "a", group="g"), rel("svc", "b", group="g")))
        self.assertEqual(m.state({"a": D, "b": U})["states"]["svc"], U)
        self.assertEqual(m.state({"a": U})["states"]["svc"], logical.UP)
        self.assertEqual(m.state({"a": D, "b": D})["states"]["svc"], D)

    def test_k_larger_than_group_rejected(self):
        with self.assertRaises(E.ValidationFailed):
            model(asset("svc"), asset("a"), asset("b"), rel("svc", "a", group="g", k=3), rel("svc", "b", group="g", k=3))

    def test_ac_1_43_identity_one_of_two(self):
        items = [asset("dc1"), asset("dc2"), asset("auth", "service", 5), rel("auth", "dc1", group="directory"), rel("auth", "dc2", group="directory")]
        apps = ["crm", "erp", "mail"]
        items += [asset(a, "application", 4) for a in apps] + [rel(a, "auth") for a in apps]
        m = logical.Model(model(*items))
        self.assertTrue(all(m.state({"dc1": D})["states"][a] == logical.UP for a in apps + ["auth"]))
        both = m.state({"dc1": D, "dc2": D})["states"]
        self.assertTrue(all(both[a] == D for a in apps + ["auth"]))

    def test_ac_1_44_anti_affinity_placement(self):
        hv = [asset("hv%d" % i, "hypervisor") for i in (1, 2, 3)]
        vms = [asset("vm%d" % i, "virtual_machine") for i in (1, 2, 3)]
        svc = asset("svc", "service", 5)
        aa = {"kind": "constraint", "id": "spread", "attrs": {"type": "anti_affinity", "members": ["vm1", "vm2", "vm3"]}}
        good = model(*hv, *vms, svc, aa, *[rel("vm%d" % i, "hv%d" % i, "runs_on") for i in (1, 2, 3)], *[rel("svc", "vm%d" % i, group="replicas") for i in (1, 2, 3)])
        m = logical.Model(good)
        self.assertEqual(m.state({"hv1": D})["states"]["svc"], logical.UP)
        self.assertEqual(logical.answer("lint.anti_affinity", None, good)["verdict"], "PASS")
        bad = model(*hv, *vms, svc, aa, rel("vm1", "hv1", "runs_on"), rel("vm2", "hv1", "runs_on"), rel("vm3", "hv3", "runs_on"), *[rel("svc", "vm%d" % i, group="replicas") for i in (1, 2, 3)])
        r = logical.answer("lint.anti_affinity", None, bad)
        self.assertEqual(r["verdict"], "FAIL"); self.assertIn("both run on hv1", r["witness"])

    def test_matches_legacy_propagation_without_unknowns(self):
        from tests.test_reference_f1 import graphs, IDS, oracle
        assets = [asset(i) for i in IDS]
        for rules, c, a in list(graphs())[:12]:
            items = list(assets) + [rel(n, m, group=("g%d" % j) if len(cl) > 1 else "") for n in IDS for j, cl in enumerate(rules[n]) for m in cl]
            items.append(rel(c, a, "connects_to"))
            m = logical.Model(model(*items))
            for size in (1, 2, 3):
                for seeds in itertools.combinations(IDS, size):
                    got = {x for x, s in m.state({x: D for x in seeds})["states"].items() if s == D}
                    self.assertEqual(got, oracle(rules, seeds))

class Checks(unittest.TestCase):
    def pair(self):
        base = model(asset("pay", "service", 5), asset("a"), asset("b"), rel("pay", "a", group="g"), rel("pay", "b", group="g"), survive("pay"))
        cand = model(asset("pay", "service", 5), asset("a"), asset("b"), rel("pay", "a"), survive("pay"))
        return base, cand

    def test_ac_1_7_removing_second_member_fails_with_witness(self):
        base, cand = self.pair()
        for check in ("service.impact", "spof.delta"):
            r = logical.answer(check, base, cand)
            self.assertEqual(r["verdict"], "FAIL", check); self.assertIn("a", r["witness"])
        for check in ("service.impact", "spof.delta"):
            self.assertEqual(logical.answer(check, cand, base)["verdict"], "PASS", check)

    def test_ac_1_8_invariant(self):
        base, cand = self.pair()
        self.assertEqual(logical.answer("invariants", None, base)["verdict"], "PASS")
        r = logical.answer("invariants", None, cand)
        self.assertEqual(r["verdict"], "FAIL"); self.assertIn("pay is down when a fails", r["witness"])

    def test_validation_end_to_end(self):
        base, cand = self.pair()
        bad = runner.validate(base, cand)
        self.assertEqual(bad["aggregate"], "FAIL"); self.assertEqual(bad["exit_code"], 1)
        self.assertEqual(bad["checks"]["invariants"]["verdict"], "FAIL")
        good = runner.validate(cand, base)
        self.assertEqual(good["aggregate"], "PASS"); self.assertEqual(good["checks"]["lint.anti_affinity"]["verdict"], "NOT_APPLICABLE")
        self.assertEqual(good["envelope"]["engines"], [{"name": "logical", "version": "2.0.0"}])

    def test_partial_coverage_is_not_evaluated(self):
        base, cand = self.pair()
        r = runner.validate(cand, base, budget=1)
        self.assertEqual(r["checks"]["service.impact"]["verdict"], "NOT_EVALUATED")
        self.assertTrue(r["checks"]["service.impact"]["reason"].startswith("partial: 1/"))
        self.assertEqual(r["aggregate"], "INCOMPLETE")

class FakeEngine(contract.Engine):
    name, version, capabilities = "fake", "0.1", frozenset({"fake.check"})
    def __init__(self, mode="ok"): self.mode = mode
    def answer(self, check, baseline, candidate, params):
        if self.mode == "crash": raise RuntimeError("boom")
        if self.mode == "oom": raise MemoryError()
        if self.mode == "timeout": time.sleep(2)
        if self.mode == "unavailable": raise contract.EngineUnavailable()
        if self.mode == "malformed": return {"verdict": "MAYBE"}
        return {"verdict": "PASS", "evaluated": 1, "total": 1}

class NewProvider(unittest.TestCase):
    def test_service_impact_sweeps_a_provider_the_candidate_adds(self):
        """Replacing redundant providers with one new mandatory provider is a gating FAIL, not PASS."""
        base = model(asset("svc", "service", 5), asset("a"), asset("b"), rel("svc", "a", group="pool"), rel("svc", "b", group="pool"))
        cand = model(asset("svc", "service", 5), asset("a"), asset("b"), asset("solo"), rel("svc", "solo"))
        r = runner.validate(base, cand)
        self.assertEqual(r["checks"]["service.impact"]["verdict"], "FAIL")
        self.assertIn("solo", r["checks"]["service.impact"]["witness"])
        self.assertEqual(r["checks"]["service.impact"]["total"], 4)
        self.assertEqual(r["aggregate"], "FAIL")

class Contract(unittest.TestCase):
    def setUp(self):
        from cyberforge.validation import profiles
        self.profiles = profiles
        profiles.PROFILES[("fake-profile", 1)] = [{"id": "model.integrity", "gating": True}, {"id": "fake.check", "gating": True}]
    def tearDown(self):
        self.profiles.PROFILES.pop(("fake-profile", 1), None)

    def test_ac_1_21_fake_engine_answers_without_schema_or_route_changes(self):
        cand = model(asset("a"))
        reg = contract.Registry([contract.LogicalEngine(), FakeEngine()])
        r = runner.validate(None, cand, "fake-profile", 1, registry=reg)
        self.assertEqual(r["checks"]["fake.check"]["verdict"], "PASS"); self.assertEqual(r["aggregate"], "PASS")
        self.assertEqual(contract.conformance(FakeEngine(), [(None, cand)]), [])
        self.assertEqual(contract.conformance(contract.LogicalEngine(), [(None, cand), (cand, cand)]), [])
        reg.unregister("fake")
        with self.assertRaises(runner.ProfileNotRunnable) as ctx:
            runner.validate(None, cand, "fake-profile", 1, registry=reg)
        self.assertEqual(ctx.exception.missing[0]["capability"], "fake.check")

    def test_ac_1_38_engine_failures_map_to_not_evaluated(self):
        cand = model(asset("a"))
        for mode in ("crash", "oom", "timeout", "unavailable", "malformed"):
            reg = contract.Registry([contract.LogicalEngine(), FakeEngine(mode)])
            r = runner.validate(None, cand, "fake-profile", 1, registry=reg, timeout=0.5)
            self.assertEqual(r["checks"]["fake.check"]["verdict"], "NOT_EVALUATED", mode)
            self.assertTrue(r["checks"]["fake.check"]["reason"].startswith("engine-failure"), mode)
            self.assertEqual(r["aggregate"], "INCOMPLETE", mode)

    def test_timeout_returns_at_the_deadline_without_waiting_for_the_engine(self):
        cand = model(asset("a"))
        reg = contract.Registry([contract.LogicalEngine(), FakeEngine("timeout")])   # the engine sleeps 2 s
        started = time.monotonic()
        r = runner.validate(None, cand, "fake-profile", 1, registry=reg, timeout=0.05)
        self.assertLess(time.monotonic() - started, 1.0)
        self.assertEqual(r["checks"]["fake.check"]["reason"], "engine-failure: timeout")

    def test_preflight_network_profile_names_missing_engine(self):
        cand = model(asset("a"))
        with self.assertRaises(runner.ProfileNotRunnable) as ctx:
            runner.validate(None, cand, "network-change", 1)
        self.assertEqual([m["capability"] for m in ctx.exception.missing], ["reachability.declared_flows"])
        r = runner.validate(None, cand, "network-change", 1, allow_incomplete=True)
        self.assertEqual(r["aggregate"], "INCOMPLETE"); self.assertEqual(r["exit_code"], 3)
        self.assertEqual(r["checks"]["reachability.declared_flows"]["reason"], "engine not available")

    def test_capability_clash_rejected(self):
        class Other(FakeEngine): name = "other"
        with self.assertRaises(ValueError):
            contract.Registry([FakeEngine(), Other()])

class Aggregation(unittest.TestCase):
    """AC-1.14: every assignment of the five verdicts to 1–6 gating and 0–3 non-gating checks."""
    VERDICTS = ["PASS", "FAIL", "UNKNOWN", "NOT_EVALUATED", "NOT_APPLICABLE"]

    @staticmethod
    def expected(gating):
        if "FAIL" in gating: return "FAIL"
        if "NOT_EVALUATED" in gating: return "INCOMPLETE"
        if "UNKNOWN" in gating: return "UNKNOWN"
        if all(v == "NOT_APPLICABLE" for v in gating): return "INCOMPLETE"
        return "PASS"

    @staticmethod
    def result(v):
        if v == "NOT_APPLICABLE": return {"verdict": v, "evaluated": 0, "total": 0, "scope_proof": "empty"}
        r = {"verdict": v, "evaluated": 1, "total": 1}
        if v == "FAIL": r["witness"] = "w"
        return r

    def test_ac_1_14_truth_table(self):
        cases = 0
        for g in range(1, 7):
            for gating in itertools.combinations_with_replacement(self.VERDICTS, g):
                for n in range(0, 4):
                    for non in itertools.combinations_with_replacement(self.VERDICTS, n):
                        plan, results = [], {}
                        for i, v in enumerate(gating + non):
                            qid = "q%d" % i
                            q = {"id": qid, "total": 0, "scope_proof": "empty"} if v == "NOT_APPLICABLE" else {"id": qid, "total": 1}
                            plan.append({"id": "c%d" % i, "gating": i < g, "questions": [q]})
                            results[qid] = self.result(v)
                        got = V.aggregate(plan, "COMPLETED", results, set())["aggregate"]
                        self.assertEqual(got, self.expected(gating), (gating, non))
                        if got == "PASS":
                            self.assertTrue(all(v in ("PASS", "NOT_APPLICABLE") for v in gating) and "PASS" in gating)
                        cases += 1
        self.assertGreater(cases, 10000)

    def test_order_independent(self):
        for perm in itertools.permutations(["PASS", "UNKNOWN", "NOT_APPLICABLE", "FAIL"]):
            plan = [{"id": "c%d" % i, "gating": True, "questions": [{"id": "q%d" % i, "total": 0, "scope_proof": "empty"} if v == "NOT_APPLICABLE" else {"id": "q%d" % i, "total": 1}]} for i, v in enumerate(perm)]
            results = {"q%d" % i: self.result(v) for i, v in enumerate(perm)}
            self.assertEqual(V.aggregate(plan, "COMPLETED", results, set())["aggregate"], "FAIL")

if __name__ == "__main__":
    unittest.main()
