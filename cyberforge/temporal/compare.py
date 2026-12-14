"""Run comparison (Increment 1 slice 9; AC-1.41, FR-121, CHANGE_VALIDATION §7).

Two runs of the same scenario on two revisions are compared when their denominators match: the same events,
horizon, seed, bounds and failover timers, and both runs complete. Otherwise the comparison says "not comparable",
with the reasons, and shows no delta. A comparable pair reports, per asset present in both models, the service
intervals that differ, the downtime delta, and the entity changes that can cause the difference: changed entities
that are the asset itself or one of its prerequisites (transitively, in either model), or a relationship that touches
one of those.
"""
from .. import core
from ..engines import logical
from ..validation.scoping import changed

DENOMINATOR = ("events", "horizon", "seed", "bounds", "failover")


def _intervals(result, asset):
    return [(f, to, s) for a, f, to, s, _ in result["intervals"] if a == asset]


def _downtime(result, asset, horizon):
    """Seconds DOWN within the observation horizon; None when an interval stays DOWN and there is no horizon to end
    it (the downtime is unbounded, not zero)."""
    total = 0
    for f, to, s in _intervals(result, asset):
        if s == "DOWN":
            if to is None and horizon is None:
                return None
            total += (to if to is not None else horizon) - f
    return total


def _upstream(entities, asset):
    """The asset and every asset it depends on, directly or transitively, through propagating relationships
    (redundant prerequisites included: losing one changes the asset's state even when it does not take it down)."""
    deps = {}
    for e in entities.values():
        if e["kind"] == "relationship":
            source, target, relation = e["id"].split("|")
            if relation in core.PROPAGATING:
                deps.setdefault(source, set()).add(target)
    out, stack = set(), [asset]
    while stack:
        x = stack.pop()
        if x not in out:
            out.add(x)
            stack.extend(deps.get(x, ()))
    return out


def compare(scenario_a, entities_a, result_a, scenario_b, entities_b, result_b):
    reasons = [k + " differs" for k in DENOMINATOR if scenario_a.get(k) != scenario_b.get(k)]
    for name, r in (("A", result_a), ("B", result_b)):
        if r["status"] != "COMPLETED":
            reasons.append("run " + name + " is " + r["status"] + (" (" + r["coverage"]["reason"] + ")" if r.get("coverage") else ""))
    if reasons:
        return {"comparable": False, "verdict": "not comparable", "reasons": reasons}
    horizon = scenario_a.get("horizon")
    ma, mb = logical.Model(entities_a), logical.Model(entities_b)
    changes = [k for k, _before, _after in changed(entities_a, entities_b)]
    common = sorted(set(ma.ids) & set(mb.ids))
    differences = []
    for asset in common:
        ia, ib = _intervals(result_a, asset), _intervals(result_b, asset)
        if ia == ib:
            continue
        near = _upstream(entities_a, asset) | _upstream(entities_b, asset)
        causes = [k for k in changes if (k.split(":", 1)[0] == "asset" and k.split(":", 1)[1] in near) or
                  (k.split(":", 1)[0] == "relationship" and set(k.split(":", 1)[1].split("|")[:2]) & near)]
        da, db = _downtime(result_a, asset, horizon), _downtime(result_b, asset, horizon)
        differences.append({"asset": asset, "intervals_a": ia, "intervals_b": ib,
                            # Undefined (None) when either side is DOWN until the end of a run without a horizon.
                            "downtime_delta": db - da if da is not None and db is not None else None,
                            "causes": causes})
    return {"comparable": True, "verdict": "same" if not differences else "different",
            "status": {"a": result_a["status"], "b": result_b["status"]},
            "differences": differences,
            "only_in_a": sorted(set(ma.ids) - set(mb.ids)), "only_in_b": sorted(set(mb.ids) - set(ma.ids))}
