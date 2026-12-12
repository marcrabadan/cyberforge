"""F1 logical engine: service dependency and quorum (E06). Three-valued.

A provider serves a client when it is running AND its access to its gateway (L2) holds AND the
client's access to its gateway (L2) holds AND the required flow is permitted in both directions
(L3). A service is UP when at least `quorum` providers are proven to serve, DOWN when even all
unknown providers could not reach the quorum, and UNKNOWN otherwise. Every answer carries the
causal chain of the facts it used.
"""
VERSION = "f1-quorum@1"
YES, NO, UNKNOWN = "YES", "NO", "UNKNOWN"


def conj(values):
    vals = [v for v, _ in values]
    if NO in vals:
        return NO, [why for v, why in values if v == NO]
    if UNKNOWN in vals:
        return UNKNOWN, [why for v, why in values if v == UNKNOWN]
    return YES, [why for _, why in values]


def service_state(providers, quorum):
    """providers: {name: (YES|NO|UNKNOWN, [causes])} -> (UP|DOWN|UNKNOWN, serving, causes)."""
    yes = sorted(p for p, (v, _) in providers.items() if v == YES)
    unk = sorted(p for p, (v, _) in providers.items() if v == UNKNOWN)
    if len(yes) >= quorum:
        state = "UP"
    elif len(yes) + len(unk) < quorum:
        state = "DOWN"
    else:
        state = "UNKNOWN"
    causes = [c for p in sorted(providers) for c in providers[p][1]] if state != "UP" else []
    return state, yes, causes


def both(*states):
    """served = AND of service states (UP/DOWN/UNKNOWN)."""
    if "DOWN" in states:
        return "DOWN"
    if "UNKNOWN" in states:
        return "UNKNOWN"
    return "UP"


class Graph:
    """Requirement graph for incremental F1 re-solve (spike K1).

    nodes: {id: {"quorum": int or None, "requires": [ids]}}. A leaf's state is set directly.
    A node with requirements is UP when at least `quorum` (default: all) requirements are UP,
    DOWN when that is impossible, UNKNOWN otherwise. `set_state` re-solves only the affected
    dependents, in topological order, and returns the nodes whose state changed.
    """

    def __init__(self, nodes):
        self.nodes = nodes
        self.rdeps = {n: [] for n in nodes}
        for n, d in nodes.items():
            for r in d.get("requires", []):
                self.rdeps[r].append(n)
        self.order = self._topo()
        self.rank = {n: i for i, n in enumerate(self.order)}
        self.leaf = {n: d.get("state", "UP") for n, d in nodes.items() if not d.get("requires")}
        self.state = {}
        self.solve_all()

    def _topo(self):
        indeg = {n: len(d.get("requires", [])) for n, d in self.nodes.items()}
        ready = sorted(n for n, k in indeg.items() if k == 0)
        out = []
        import heapq
        heapq.heapify(ready)
        while ready:
            n = heapq.heappop(ready); out.append(n)
            for m in self.rdeps[n]:
                indeg[m] -= 1
                if indeg[m] == 0:
                    heapq.heappush(ready, m)
        if len(out) != len(self.nodes):
            raise ValueError("requirement cycle")
        return out

    def _solve(self, n):
        d = self.nodes[n]
        req = d.get("requires", [])
        if not req:
            return self.leaf[n]
        q = d.get("quorum") or len(req)
        up = sum(self.state[r] == "UP" for r in req)
        unk = sum(self.state[r] == "UNKNOWN" for r in req)
        return "UP" if up >= q else "DOWN" if up + unk < q else "UNKNOWN"

    def solve_all(self):
        for n in self.order:
            self.state[n] = self._solve(n)
        return dict(self.state)

    def set_state(self, leaf, value):
        import heapq
        self.leaf[leaf] = value
        changed, heap, seen = [], [(self.rank[leaf], leaf)], {leaf}
        while heap:
            _, n = heapq.heappop(heap)
            new = self._solve(n)
            if new == self.state[n] and n != leaf:
                continue
            if new != self.state[n]:
                self.state[n] = new; changed.append(n)
            for m in self.rdeps[n]:
                if m not in seen:
                    seen.add(m); heapq.heappush(heap, (self.rank[m], m))
        return changed
