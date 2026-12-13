"""AC-0.8: the audit's F1 reference suite (48 graphs × 63 failure sets = 3,024 cases), see tests/reference/f1."""
import unittest
from itertools import combinations
from random import Random
from cyberforge import core

IDS = list("abcdef")

def graphs(seed=1501, count=48):
    rng = Random(seed)
    for _ in range(count):
        # Each tuple is one clause: losing all its members disables the dependent.
        rules = {i: [] for i in IDS}
        order = IDS.copy()
        rng.shuffle(order)
        a, b, c, d, e, f = order
        rules[a] = [(b,), (c, d), (e, f)]
        rules[b] = [(a,)]
        for node in order[2:]:
            candidates = [i for i in IDS if i != node]
            rng.shuffle(candidates)
            for width in (2, 1, 2):
                part, candidates = candidates[:width], candidates[width:]
                if rng.randrange(2):
                    rules[node].append(tuple(part))
        yield rules, c, a

def oracle(rules, seeds):
    down = set(seeds)
    while True:
        following = down | {s for s in IDS if any(set(g) <= down for g in rules[s])}
        if following == down:
            return down
        down = following

class F1ReferenceSuite(unittest.TestCase):
    def test_3024_cases_match_the_independent_oracle(self):
        assets = [{"asset_id": i, "type": "server", "hostname": i, "zone": "demo", "criticality": 1} for i in IDS]
        checks, mismatches = 0, []
        for n, (rules, c, a) in enumerate(graphs()):
            edges = [core.relation(node, member, "depends_on", f"g{j}" if len(clause) > 1 else "")
                     for node in IDS for j, clause in enumerate(rules[node]) for member in clause]
            edges.append(core.relation(c, a, "connects_to"))
            edges = core.normalize_relations(edges, {x["asset_id"]: x for x in assets})
            self.assertEqual(core.model_errors(assets, edges), [])
            for size in range(1, len(IDS) + 1):
                for seeds in combinations(IDS, size):
                    checks += 1
                    got = set(core.impact(assets, edges, list(seeds))["affected"])
                    if got != oracle(rules, seeds):
                        mismatches.append((n, seeds))
        self.assertEqual(checks, 3024)
        self.assertEqual(mismatches, [])

if __name__ == "__main__":
    unittest.main()
