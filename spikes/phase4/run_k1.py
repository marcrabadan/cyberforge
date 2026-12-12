"""Spike K1 (TECHNICAL_FEASIBILITY_PLAN §5) on the product kernel and F1 graph.
Go hypotheses: >= 50k events/s; p95 re-solve <= 200 ms; checkpoint round trip <= 2 s; deterministic."""
import hashlib, json, random, statistics, sys, time, tracemalloc
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from cyberforge.twin import estate, kernel, model
from cyberforge.twin.engines import f1

out = {}
st, _ = model.import_pages(model.State(), estate.load_inventory(), revision_label="r1")
cfg = estate.configs()
L3 = {f"c1->{p} {pr}/{po}": {"verdict": "PERMIT"} for p, pr, po in [("a1", "tcp", 443), ("a2", "tcp", 443), ("d1", "udp", 53), ("d2", "udp", 53)]}
l3 = lambda fid, eff: L3.get(fid)


def synthetic_events(n, seed):
    rng = random.Random(seed)
    kinds = [("maintenance_start", "maintenance_end", "a1"), ("maintenance_start", "maintenance_end", "a2"),
             ("node_down", "node_up", "d1"), ("node_down", "node_up", "d2"), ("vlan_prune", "vlan_restore", "s1:Ethernet48:120")]
    ev, t = [], 0
    for i in range(n // 2):
        a, b, target = rng.choice(kinds)
        t += 1; ev.append([t, a, target]); t += rng.randint(1, 3); ev.append([t, b, target])
    return ev


def run_once(n, seed=1, cp_at=None):
    sc = estate.scenario(st, cfg, synthetic_events(n, seed))
    k = kernel.Kernel(sc, l3=l3)
    t = time.perf_counter(); k.run(); dt = time.perf_counter() - t
    return k, dt


# throughput and determinism at 1M events (3 runs)
digests, rates = [], []
for i in range(3):
    k, dt = run_once(1_000_000)
    digests.append(hashlib.sha256(k.canonical_log().encode()).hexdigest()); rates.append(round(1_000_000 / dt))
out["throughput_events_per_s"] = rates
out["deterministic_1M"] = len(set(digests)) == 1
out["log_sha256_1M"] = digests[0]
out["intervals_1M"] = len(k.intervals)
tracemalloc.start(); k2, _ = run_once(200_000); cur, peak = tracemalloc.get_traced_memory(); tracemalloc.stop()
out["peak_python_heap_MiB_200k"] = round(peak / 2**20, 1)

# checkpoint round trip at 100k events
sc = estate.scenario(st, cfg, synthetic_events(200_000, 3))
k = kernel.Kernel(sc, l3=l3); k.run(until=sc["events"][99_999][0])
t = time.perf_counter(); blob = k.checkpoint(); t_ser = time.perf_counter() - t
t = time.perf_counter(); k2 = kernel.Kernel.restore(sc, blob, l3=l3); t_res = time.perf_counter() - t
k2.run(); full = kernel.Kernel(sc, l3=l3); full.run()
out["checkpoint"] = {"events_before": len([e for e in k.log if e["kind"] not in ("vlan_gateway_reach",)]), "bytes": len(blob),
                     "serialize_s": round(t_ser, 3), "restore_s": round(t_res, 3), "round_trip_s": round(t_ser + t_res, 3),
                     "resumed_equals_uninterrupted": k2.canonical_log() == full.canonical_log()}

# incremental F1 re-solve: 5,000 entities, 20,000 requirements
rng = random.Random(11)
N_LEAF, N_MID, N_TOP = 3000, 1500, 500
nodes = {f"leaf{i}": {} for i in range(N_LEAF)}
reqs = 0
for i in range(N_MID):
    r = rng.sample([f"leaf{j}" for j in range(N_LEAF)], 8); nodes[f"svc{i}"] = {"requires": r, "quorum": rng.choice([1, 2, 8])}; reqs += 8
for i in range(N_TOP):
    r = rng.sample([f"svc{j}" for j in range(N_MID)], 9); nodes[f"biz{i}"] = {"requires": r, "quorum": rng.choice([1, 9])}; reqs += 9
g = f1.Graph(nodes)
lat, mism = [], 0
for i in range(2000):
    leaf = f"leaf{rng.randrange(N_LEAF)}"; val = rng.choice(["UP", "DOWN", "UNKNOWN"])
    t = time.perf_counter(); g.set_state(leaf, val); lat.append(time.perf_counter() - t)
    if i % 200 == 0:
        inc = dict(g.state); full = f1.Graph({**nodes, **{k: {"state": v} for k, v in g.leaf.items()}}).state
        mism += inc != full
lat.sort()
out["resolve"] = {"entities": len(nodes), "requirements": reqs, "transitions": len(lat),
                  "p50_ms": round(lat[len(lat) // 2] * 1000, 3), "p95_ms": round(lat[int(len(lat) * .95)] * 1000, 3),
                  "max_ms": round(lat[-1] * 1000, 3), "incremental_equals_full_checks": 10, "mismatches": mism}
out["go"] = {"events_per_s>=50k": min(rates) >= 50_000, "p95_resolve<=200ms": out["resolve"]["p95_ms"] <= 200,
             "checkpoint<=2s": out["checkpoint"]["round_trip_s"] <= 2, "deterministic": out["deterministic_1M"] and out["checkpoint"]["resumed_equals_uninterrupted"]}
Path(sys.argv[1]).write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1))
