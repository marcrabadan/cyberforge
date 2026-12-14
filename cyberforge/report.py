"""Change report (Increment 1 slice 9; AC-1.10, CHANGE_VALIDATION §8).

``build`` returns the report of a change's sealed validation run:

* **page 1**: the aggregate verdict and the approval or risk state, shown separately; fidelity per check;
  the engines' assumptions; unknowns; not-evaluated items. Each item carries its reason.
* the per-check verdicts with witnesses, the baseline and candidate ``revision_id`` and ``manifest_id``,
  the profile, the pinned engine versions, risk acceptances, and the reproduction command.

The **verdict body** is every part of the report that follows from the run's pinned inputs. It excludes the run id,
the approval state and timestamps. Its digest is printed in the report. ``reproduce`` validates the same candidate
against the same baseline again, with the same profile, budget, seed, overrides and engine versions, and without the
engine cache. It returns the new run's verdict body digest, which equals the original whenever the engines are
deterministic.
"""
from .engines import contract
from .model.canon import digest
from .validation import jobs

COMMAND = "python -m cyberforge.cli reproduce --url URL --workspace {ws} --run {run}"


class NotSealed(Exception):
    pass


def verdict_body(registry, rep):
    """The part of a sealed run report that its pinned inputs determine."""
    env = rep["envelope"]
    fidelity, assumptions = {}, []
    for check in sorted(rep["checks"]):
        engine = registry.resolve(check, env["engines"])
        fidelity[check] = engine.fidelity if engine else None
        if engine:
            for a in engine.assumptions:
                item = {"engine": engine.name + "@" + engine.version, "assumption": a}
                if item not in assumptions:
                    assumptions.append(item)
    checks = {k: {key: v[key] for key in ("verdict", "reason", "witness") if v.get(key) is not None} for k, v in sorted(rep["checks"].items())}
    return {
        "aggregate": rep["aggregate"], "exit_code": rep["exit_code"], "checks": checks,
        "fidelity": fidelity, "assumptions": assumptions,
        "unknowns": [{"check": k, "reason": v.get("reason")} for k, v in checks.items() if v["verdict"] == "UNKNOWN"],
        "not_evaluated": [{"check": k, "reason": v.get("reason")} for k, v in checks.items() if v["verdict"] == "NOT_EVALUATED"],
        "baseline": {"revision_id": env.get("baseline_revision_id"), "manifest_id": env.get("baseline_manifest_id")},
        "candidate": {"revision_id": env["revision_id"], "manifest_id": env["manifest_id"]},
        "profile": env["profile"], "engines": env["engines"],
        "inputs": {k: env.get(k) for k in ("budget", "seed", "overrides", "vendor_profiles")},
    }


def build(svc, ws, cid):
    """The report of a change's sealed validation run. Raises NotSealed before the run is sealed."""
    ch = svc.get(ws, cid)
    if not ch.get("run"):
        raise NotSealed("the change has not been validated")
    rep = jobs.report(svc.twin, ws, ch["run"])
    if "aggregate" not in rep:
        raise NotSealed("the validation run is not sealed")
    body = verdict_body(svc.registry, rep)
    decision = ch.get("decision") or {}
    return {
        "schema": "cyberforge/change-report/v1",
        "change": ch["id"], "run": ch["run"],
        "page1": {"aggregate": body["aggregate"], "exit_code": body["exit_code"],
                  "approval": {"state": ch["state"], "decision": decision.get("kind"), "actor": decision.get("actor"),
                               "expires_at": decision.get("expires_at"), "accepted_checks": decision.get("accepted_checks")},
                  "fidelity": body["fidelity"], "assumptions": body["assumptions"],
                  "unknowns": body["unknowns"], "not_evaluated": body["not_evaluated"]},
        "checks": body["checks"], "baseline": body["baseline"], "candidate": body["candidate"],
        "profile": body["profile"], "engines": body["engines"],
        "risk_acceptances": [decision] if decision.get("kind") == "risk_acceptance" else [],
        "body_digest": digest(body),
        "reproduce": COMMAND.format(ws=ws, run=ch["run"]),
    }


def reproduce(twin, models, ws, actor, run, *, registry=None):
    """Validate a sealed run's inputs again, without the cache, and compare verdict bodies.
    Returns {"run", "reproduction", "body_digest", "original_digest", "identical"}."""
    registry = registry or contract.DEFAULT
    rep = jobs.report(twin, ws, run)
    if "aggregate" not in rep:
        raise NotSealed("the validation run is not sealed")
    env = rep["envelope"]
    again = jobs.submit(twin, models, ws, actor, env["revision_id"], baseline=env.get("baseline_revision_id"),
                        profile_id=env["profile"]["id"], version=env["profile"]["version"], registry=registry,
                        budget=env.get("budget"), seed=env.get("seed", 0), overrides=env.get("overrides"),
                        vendor_profiles=env.get("vendor_profiles"), allow_incomplete=True, reproduction_of=run,
                        engines=env["engines"])
    jobs.drain(twin, models, ws, "reproduce:" + str(again), registry=registry, run=again)
    first, second = digest(verdict_body(registry, rep)), digest(verdict_body(registry, jobs.report(twin, ws, again)))
    return {"run": run, "reproduction": again, "original_digest": first, "body_digest": second, "identical": first == second}
