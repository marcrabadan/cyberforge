"""Logical engine v2 (F1): k-of-n requirements, three-valued states, single-failure sweeps (ADR-0014).

Each asset's prerequisites are mandatory links and redundancy groups. A group with ``k`` holds while at least
``k`` members are up (k = 1 is "any one"). Inputs set assets DOWN or UNKNOWN; everything else starts UP.

The result is the least fixpoint of the failure rules, computed twice: once with UNKNOWN treated as up
(what is certainly down) and once with UNKNOWN treated as down (what may be down). An asset is DOWN in the
first, UNKNOWN when only in the second, and UP otherwise. With no UNKNOWN input this is exactly the legacy
propagation (members of a cycle that only need each other stay up), and the F1 reference suite still holds."""
from .. import core
from ..model import entities as E

NAME, VERSION = "logical", "2.0.0"
CAPABILITIES = {"service.impact", "spof.delta", "invariants", "model.integrity", "lint.anti_affinity"}
UP, DOWN, UNKNOWN = "UP", "DOWN", "UNKNOWN"

class Model:
    """Dependency structure of one revision's entities."""
    def __init__(self, entities):
        self.entities = entities
        self.assets, rels = E.legacy_view(entities)
        self.ids = [a["asset_id"] for a in self.assets]
        self.by_id = {a["asset_id"]: a for a in self.assets}
        self.mandatory, self.groups = core.dependency_model(rels, set(self.ids))
        self.k = E.quorums(entities)
        self.dependents = core.dependents_index(self.mandatory, self.groups)

    def _down(self, seeds):
        """Least fixpoint from `seeds`; returns {asset: failure path}."""
        paths = {a: [a] for a in sorted(seeds)}
        queue = list(paths)
        for node in queue:
            for child, g in self.dependents.get(node, ()):
                if child in paths:
                    continue
                if g:
                    members = self.groups[(child, g)]
                    up = sum(1 for m in members if m not in paths)
                    if up >= self.k.get((child, g), 1):
                        continue
                paths[child] = paths[node] + [child]
                queue.append(child)
        return paths

    def state(self, inputs):
        """inputs: {asset: DOWN|UNKNOWN}. Returns {"states", "paths", "unknown_paths"}."""
        bad = [a for a, v in inputs.items() if a not in self.by_id or v not in (DOWN, UNKNOWN)]
        if bad:
            raise ValueError("Unknown asset or state in inputs: " + ", ".join(sorted(map(str, bad))[:5]))
        certain = self._down([a for a, v in inputs.items() if v == DOWN])
        possible = self._down(list(inputs))
        states = {a: DOWN if a in certain else UNKNOWN if a in possible else UP for a in self.ids}
        return {"states": states, "paths": certain, "unknown_paths": {a: p for a, p in possible.items() if a not in certain}}

    def critical(self):
        return [a for a in self.ids if self.by_id[a]["criticality"] >= 4]

def spofs(model, targets=None):
    """{asset: [critical assets it takes down]} for single failures; targets default to critical assets."""
    targets = set(targets if targets is not None else model.critical())
    out = {}
    for a in model.ids:
        down = model.state({a: DOWN})["paths"]
        hit = sorted(t for t in targets if t != a and t in down)
        if hit:
            out[a] = hit
    return out

def answer(check, baseline, candidate, budget=None):
    """One check on a baseline and a candidate entity set. Returns a result dict for the verdict layer:
    {"verdict", "evaluated", "total", "witness", "unknowns"}."""
    b, c = Model(baseline) if baseline is not None else None, Model(candidate)
    if check == "model.integrity":
        try:
            E.validate(candidate)
            return {"verdict": "PASS", "evaluated": 1, "total": 1}
        except E.ValidationFailed as e:
            return {"verdict": "FAIL", "evaluated": 1, "total": 1, "witness": "; ".join(x["entity"] + ": " + x["error"] for x in e.errors[:5])}
    if check == "spof.delta":
        # Sweep candidate assets in a fixed order; a budget stops the sweep early (AC-1.35: partial coverage).
        ids = sorted(c.ids)
        limit = len(ids) if budget is None else max(0, min(budget, len(ids)))
        targets, old_targets = set(c.critical()), set(b.critical()) if b else set()
        for n, a in enumerate(ids[:limit]):
            down = c.state({a: DOWN})["paths"]
            was = b.state({a: DOWN})["paths"] if b and a in b.by_id else {}
            hit = {t for t in targets if t != a and t in down}
            before = {t for t in old_targets if t != a and t in was}
            if hit - before:
                return {"verdict": "FAIL", "evaluated": n + 1, "total": len(ids),
                        "witness": "new single point of failure: " + a + " takes down " + ", ".join(sorted(hit)),
                        "details": {"added": {a: sorted(hit)}}}
        return {"verdict": "PASS", "evaluated": limit, "total": len(ids)}
    if check == "service.impact":
        # A critical asset that survived a single failure in the baseline must survive it in the candidate.
        # Every candidate asset is a failure to sweep, including providers the change adds: a provider absent
        # from the baseline had no baseline impact, so anything it now takes down is new.
        crit = [a for a in c.critical() if b is None or a in b.by_id]
        failures = sorted(c.ids)
        limit = len(failures) if budget is None else min(budget, len(failures))
        for n, f in enumerate(failures[:limit]):
            now = c.state({f: DOWN})
            before = b.state({f: DOWN})["paths"] if b and f in b.by_id else {}
            for t in crit:
                if t != f and t in now["paths"] and t not in before:
                    return {"verdict": "FAIL", "evaluated": n + 1, "total": len(failures),
                            "witness": "failure of " + f + " now takes down " + t + " (" + " → ".join(now["paths"][t]) + ")"}
        return {"verdict": "PASS", "evaluated": limit, "total": len(failures)}
    if check == "invariants":
        invs = sorted((e for e in candidate.values() if e["kind"] == "invariant"), key=lambda e: e["id"])
        if not invs:
            return {"verdict": "NOT_APPLICABLE", "evaluated": 0, "total": 0, "scope_proof": "no invariants declared"}
        evaluated = 0
        unknown = []
        for inv in invs:
            svc = inv["attrs"]["service"]
            for f in c.ids:
                if f == svc:
                    continue
                st = c.state({f: DOWN})["states"][svc]
                if st == DOWN:
                    return {"verdict": "FAIL", "evaluated": evaluated + 1, "total": len(invs),
                            "witness": "invariant " + inv["id"] + ": " + svc + " is down when " + f + " fails (" + " → ".join(c.state({f: DOWN})["paths"][svc]) + ")",
                            "severity": inv["attrs"]["severity"]}
            evaluated += 1
        return {"verdict": "PASS", "evaluated": evaluated, "total": len(invs)}
    if check == "lint.anti_affinity":
        hosts = {}
        for r in E.legacy_view(candidate)[1]:
            if r["relation_type"] == "runs_on" and not r.get("group"):
                hosts[r["source_id"]] = r["target_id"]
        cons = sorted((e for e in candidate.values() if e["kind"] == "constraint"), key=lambda e: e["id"])
        if not cons:
            return {"verdict": "NOT_APPLICABLE", "evaluated": 0, "total": 0, "scope_proof": "no constraints declared"}
        for con in cons:
            seen = {}
            for m in con["attrs"]["members"]:
                h = hosts.get(m)
                if h and h in seen:
                    return {"verdict": "FAIL", "evaluated": 1, "total": len(cons),
                            "witness": "anti-affinity " + con["id"] + ": " + seen[h] + " and " + m + " both run on " + h}
                if h:
                    seen[h] = m
        return {"verdict": "PASS", "evaluated": len(cons), "total": len(cons)}
    raise KeyError(check)
