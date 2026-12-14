"""Synchronous validation of a candidate against a baseline (Increment 1 slice 2).

1. Preflight: every gating check needs a registered engine; otherwise ``ProfileNotRunnable`` (HTTP 422) unless
   ``allow_incomplete``.
2. Plan: each check gets its scope cardinality before any engine runs; an empty scope records its proof.
3. Answers: engines are called through the contract, so a fault becomes NOT_EVALUATED (engine-failure).
4. Aggregate: the total verdict function of SIMULATION_FIDELITY §5.2 (``cyberforge.twin.verdict``, frozen
   truth table T01 – T22) on the sealed plan.

The job queue, fencing and sealing in the database are slice 3; this runner is their in-process core."""
from ..engines import contract, logical
from ..twin import verdict as V
from . import profiles, scoping

class ProfileNotRunnable(Exception):
    def __init__(self, missing):
        super().__init__("profile-not-runnable")
        self.missing = missing

def scope(check, baseline, candidate):
    """(total, scope_proof) for a check, from the candidate model, before any engine answers."""
    m = logical.Model(candidate)
    if check == "model.integrity":
        return 1, None
    if check == "spof.delta":
        return (len(m.ids), None) if m.ids else (0, "empty model")
    if check == "service.impact":
        return (len(m.ids), None) if m.ids else (0, "empty model")
    if check == "invariants":
        n = sum(1 for e in candidate.values() if e["kind"] == "invariant")
        return (n, None) if n else (0, "no invariants declared")
    if check == "lint.anti_affinity":
        n = sum(1 for e in candidate.values() if e["kind"] == "constraint")
        return (n, None) if n else (0, "no constraints declared")
    if scoping.is_network_scoped(check):
        return scoping.network_scope(baseline, candidate)
    return 1, None

def preflight(profile, registry, scopes=None):
    """Missing capabilities of the applicable gating checks (CHANGE_VALIDATION §4.3). A check whose scope the planner
    proved empty (``scopes[check] == (0, proof)``) needs no engine: it is NOT_APPLICABLE whatever is installed."""
    scopes = scopes or {}
    return [{"check": c["id"], "capability": c["id"], "min_fidelity": c.get("min_fidelity", "F1")}
            for c in profile if c["gating"] and registry.provider(c["id"]) is None
            and not (scopes.get(c["id"], (1, None))[0] == 0 and scopes.get(c["id"], (1, None))[1])]

def validate(baseline, candidate, profile_id="service-change", version=1, *, registry=None, allow_incomplete=False, budget=None, timeout=None):
    registry = registry or contract.DEFAULT
    profile = profiles.get(profile_id, version)
    scopes = {c["id"]: scope(c["id"], baseline, candidate) for c in profile}
    missing = preflight(profile, registry, scopes)
    if missing and not allow_incomplete:
        raise ProfileNotRunnable(missing)
    pinned = registry.pinned()
    plan, results, details = [], {}, {}
    for c in profile:
        total, proof = scopes[c["id"]]
        q = {"id": c["id"], "total": total}
        if proof:
            q["scope_proof"] = proof
        plan.append({"id": c["id"], "gating": c["gating"], "questions": [q]})
        engine = registry.provider(c["id"])
        if engine is None and total == 0 and proof:
            # The planner proved the scope empty: nothing to evaluate, with or without an engine (AC-1.22).
            r = {"verdict": "NOT_APPLICABLE", "evaluated": 0, "total": 0, "scope_proof": proof}
        else:
            r = contract.invoke(engine, c["id"], baseline, candidate, {"budget": budget}, timeout=timeout)
        if r["verdict"] == "NOT_APPLICABLE" and r.get("scope_proof") != proof:
            r = {"verdict": "NOT_EVALUATED", "evaluated": 0, "total": total, "reason": "scope proof does not match the plan"}
        r = {**r, "total": total} if r["verdict"] == "NOT_EVALUATED" else r
        results[c["id"]] = r
        details[c["id"]] = {"engine": engine.name if engine else None, "reason": r.get("reason") or r.get("scope_proof"), "witness": r.get("witness"),
                            "evaluated": r.get("evaluated"), "total": total, "gating": c["gating"]}
    agg = V.aggregate(plan, "COMPLETED", results, set())
    checks = {k: {"verdict": v, **details[k]} for k, v in agg["checks"].items()}
    for k, d in checks.items():
        if d["verdict"] == "NOT_EVALUATED" and not d["reason"]:
            ev, tot = d["evaluated"], d["total"]
            d["reason"] = "partial: " + str(ev) + "/" + str(tot) if isinstance(ev, int) and ev < tot else "result rejected"
    return {"aggregate": agg["aggregate"], "exit_code": agg["exit_code"], "checks": checks,
            "envelope": {"profile": {"id": profile_id, "version": version}, "engines": [{"name": n, "version": v} for n, v in sorted(pinned.items())],
                         "fidelity": {c["id"]: "F1" for c in profile if registry.provider(c["id"])},
                         "not_evaluated": [{"check": k, "reason": d["reason"], "gating": d["gating"]} for k, d in checks.items() if d["verdict"] == "NOT_EVALUATED"],
                         "missing": missing}}
