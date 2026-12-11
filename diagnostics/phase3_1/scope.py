"""NET-01 reference model: conservative question universe for network checks.

Contract (CHANGE_VALIDATION §4.2 as corrected in Project Phase 3.1):
  * A network check's universe is a versioned set of questions. Each question names a declared
    flow, direction, quantifier and the state (baseline or candidate) it is asked in.
  * Project Phase 4 rule: the universe is ALL declared in-scope flows (required and prohibited),
    asked in BOTH baseline and candidate. No pruning by touched entities or endpoints.
  * A pruned universe is admissible only with an independently verified superset proof; none is
    accepted in Project Phase 4, so pruning requests fall back to the full universe.
  * A flow whose answer cannot be computed within budget is NOT_EVALUATED -> gating INCOMPLETE.

The reachability function is a deliberately tiny reference: nodes, undirected up/down links and
first-match ACLs at filtering nodes. It is a test oracle helper, not an F2 engine.
"""
from collections import deque

EXISTS_PATH = "exists_permitted_path"      # required flow: some admitted path delivers it
NO_PATH = "no_permitted_path"              # prohibited flow: no admitted path delivers it


def legacy_selector(flows, changed_entities):
    """The Phase 2 rule NET-01 refuted: keep flows whose endpoints/providers were touched."""
    return sorted(f["id"] for f in flows if {f["src"], f["dst"]} & set(changed_entities))


def question_universe(flows, pruning_proof=None):
    """Corrected rule. Returns (questions, note)."""
    note = "full declared universe"
    if pruning_proof is not None:
        note = "pruning rejected: no independently verified superset proof is accepted in Project Phase 4"
    questions = []
    for f in sorted(flows, key=lambda f: f["id"]):
        quant = EXISTS_PATH if f["kind"] == "required" else NO_PATH
        for state in ("baseline", "candidate"):
            questions.append({"flow": f["id"], "state": state, "direction": f.get("direction", "forward"),
                              "quantifier": quant, "proto": f["proto"], "port": f["port"]})
    return questions, note


def _permits(node, flow, acls):
    rules = acls.get(node)
    if rules is None:
        return True
    for r in rules:
        if r["src"] in (flow["src"], "any") and r["dst"] in (flow["dst"], "any") and r["port"] in (flow["port"], "any"):
            return r["action"] == "permit"
    return False  # filtering nodes default-deny


def reachable(topology, flow, budget=10_000):
    """True/False, or None if the search budget is exhausted."""
    adj = {}
    for a, b, *rest in topology["links"]:
        if (rest[0] if rest else "up") == "up":
            adj.setdefault(a, set()).add(b)
            adj.setdefault(b, set()).add(a)
    acls = topology.get("acls", {})
    seen, todo, steps = {flow["src"]}, deque([flow["src"]]), 0
    while todo:
        steps += 1
        if steps > budget:
            return None
        n = todo.popleft()
        for m in sorted(adj.get(n, ())):
            if m in seen:
                continue
            if m == flow["dst"]:
                return True
            if _permits(m, flow, acls):
                seen.add(m)
                todo.append(m)
    return False


def evaluate(questions, flows, states, budget=10_000):
    """Return {(flow, state): PASS|FAIL|NOT_EVALUATED}."""
    by_id = {f["id"]: f for f in flows}
    out = {}
    for q in questions:
        r = reachable(states[q["state"]], by_id[q["flow"]], budget)
        if r is None:
            out[(q["flow"], q["state"])] = "NOT_EVALUATED"
        elif q["quantifier"] == EXISTS_PATH:
            out[(q["flow"], q["state"])] = "PASS" if r else "FAIL"
        else:
            out[(q["flow"], q["state"])] = "FAIL" if r else "PASS"
    return out
