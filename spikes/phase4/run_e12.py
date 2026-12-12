"""E12 (PHASE_4_PROOF_OF_CONCEPT): local cost and envelope of the model, revision store, F1 and
orchestration paths on a fixed synthetic workload at 50 / 500 / 5,000 nodes, plus 50,000 entities for
inventory and revision operations only. F2 (Batfish) scale is measured separately by spike S2.

Integrity is checked in every sample against references that do not use the code under test:
  * F1: an independent recursive evaluator written here (not engines.f1).
  * import/edit/diff: the generator knows the one edited entity; the diff must name exactly it.
  * orchestration: every planned question is published once; the sealed aggregate equals the one
    derived from the independent F1 answers.
Cold samples run in a fresh process each (3); warm samples repeat in one process after one
unrecorded warm-up (5). CPU and peak RSS are this process's (getrusage); PostgreSQL backend CPU is
summed from /proc over the postgres processes.

Usage: python spikes/phase4/run_e12.py OUT.json     (needs CYBERFORGE_DATABASE_URL)
"""
import json
import os
import random
import resource
import statistics
import subprocess
import sys
import threading
import time
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

SIZES = [50, 500, 5000]
ENTITY_ONLY = 50_000
COLD, WARM = 3, 5
PAGE = 1000
DEGREE = 3


def pg_cpu_s():
    tot = 0
    tick = os.sysconf("SC_CLK_TCK")
    for p in os.listdir("/proc"):
        if not p.isdigit():
            continue
        try:
            with open(f"/proc/{p}/stat") as f:
                s = f.read()
        except OSError:
            continue
        comm = s[s.index("(") + 1:s.rindex(")")]
        if comm.startswith("postgres"):
            parts = s[s.rindex(")") + 2:].split()
            tot += int(parts[11]) + int(parts[12]) + int(parts[13]) + int(parts[14])
    return tot / tick


def estate(n, seed):
    """n devices, ~DEGREE links per device, n/10 services and n/50 business services."""
    rng = random.Random(seed)
    items = [{"key": f"dev:{i}", "kind": "device", "name": f"d{i}", "attrs": {"role": "host", "site": f"site:{i % 7}"}} for i in range(n)]
    links = set()
    while len(links) < n * DEGREE // 2:
        a, b = rng.randrange(n), rng.randrange(n)
        if a != b:
            links.add((min(a, b), max(a, b)))
    items += [{"key": f"link:{a}-{b}", "kind": "link", "name": f"d{a}-d{b}", "attrs": {"a": f"dev:{a}", "b": f"dev:{b}"}}
              for a, b in sorted(links)]
    nodes = {f"dev:{i}": {"state": rng.choices(["UP", "DOWN", "UNKNOWN"], [90, 7, 3])[0]} for i in range(n)}
    svc = max(1, n // 10)
    for s in range(svc):
        req = rng.sample([f"dev:{i}" for i in range(n)], min(4, n))
        nodes[f"svc:{s}"] = {"requires": req, "quorum": rng.choice([1, 2])}
    for b in range(max(1, n // 50)):
        nodes[f"biz:{b}"] = {"requires": rng.sample([f"svc:{s}" for s in range(svc)], min(5, svc)), "quorum": None}
    return items, nodes


def entities_only(n, seed):
    return [{"key": f"ent:{i}", "kind": "device", "name": f"e{i}", "attrs": {"role": "host", "site": f"site:{i % 31}", "serial": f"S{seed}-{i}"}}
            for i in range(n)]


def pages_of(items, snapshot):
    chunks = [items[i:i + PAGE] for i in range(0, len(items), PAGE)]
    return [{"source": "cmdb-e12", "snapshot": snapshot, "scope": "site:all", "page": k + 1, "pages": len(chunks),
             "authoritative": True, "total": len(items), "items": c} for k, c in enumerate(chunks)]


def reference_f1(nodes):
    """Independent evaluator: recursion with memo; quorum None means all requirements."""
    memo = {}

    def ev(n):
        if n in memo:
            return memo[n]
        d = nodes[n]
        if not d.get("requires"):
            memo[n] = d.get("state", "UP")
            return memo[n]
        vals = [ev(r) for r in d["requires"]]
        q = d.get("quorum") or len(vals)
        up, unk = vals.count("UP"), vals.count("UNKNOWN")
        memo[n] = "UP" if up >= q else ("UNKNOWN" if up + unk >= q else "DOWN")
        return memo[n]
    return {n: ev(n) for n in nodes}


def p95(xs):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(0.95 * (len(xs) - 1))))]


def sample(size, mode, twin, admin=None):
    from cyberforge.twin import model, worker
    from cyberforge.twin.engines import f1
    from cyberforge.twin.store import NotFound
    out, ok = {}, {}
    seed = 1000 + size
    ws = f"e12-{uuid.uuid4()}"
    if admin is not None:   # C13: runs need an editor grant on a live workspace
        from cyberforge.twin import authz
        authz.create_workspace(admin, ws, "e12")
        authz.grant(admin, "e12", ws, "editor")
    t = time.perf_counter()
    if mode == "entities":
        items, nodes = entities_only(size, seed), None
    else:
        items, nodes = estate(size, seed)
    out["generate_s"] = time.perf_counter() - t
    out["entities"] = len(items)

    t = time.perf_counter()
    st, rep = model.import_pages(model.State(), pages_of(items, "s1"), revision_label="r1")
    out["import_s"] = time.perf_counter() - t
    ok["import_complete"] = rep["status"] == "COMPLETE" and len(rep["created"]) == len(items)

    t = time.perf_counter()
    r1 = twin.commit(ws, st, "r1", expected_head=None)
    out["commit_s"] = time.perf_counter() - t

    edited = dict(items[len(items) // 2]); edited["attrs"] = {**edited["attrs"], "site": "site:edited"}
    items2 = list(items); items2[len(items) // 2] = edited
    t = time.perf_counter()
    st2, rep2 = model.import_pages(st, pages_of(items2, "s2"), revision_label="r2")
    r2 = twin.commit(ws, st2, "r2", expected_head=r1)
    out["edit_s"] = time.perf_counter() - t
    target = model.asset_id("cmdb-e12", edited["key"])
    ok["edit_one_update"] = rep2["updated"] == [target] and not rep2["created"]

    t = time.perf_counter()
    listed = twin.read(ws, r2)
    out["list_s"] = time.perf_counter() - t
    ok["list_count"] = len(listed.facts) == len(items)

    t = time.perf_counter()
    a, b = twin.read(ws, r1), twin.read(ws, r2)
    diff = sorted(k for k in set(a.facts) | set(b.facts) if a.facts.get(k) != b.facts.get(k))
    out["diff_s"] = time.perf_counter() - t
    ok["diff_exact"] = diff == [target]

    with twin.tx(ws) as c:
        out["stored_blob_bytes"] = c.execute("SELECT coalesce(sum(pg_column_size(body)),0) FROM twin.blob WHERE workspace=%s", (ws,)).fetchone()[0]
        out["stored_rows"] = sum(c.execute(f"SELECT count(*) FROM twin.{tb} WHERE workspace=%s", (ws,)).fetchone()[0]
                                 for tb in ("blob", "revision", "head"))

    if nodes is not None:
        ref = reference_f1(nodes)
        t = time.perf_counter()
        g = f1.Graph({k: dict(v) for k, v in nodes.items()})
        out["f1_sweep_s"] = time.perf_counter() - t
        ok["f1_sweep_equals_reference"] = g.state == ref
        rng = random.Random(seed + 1)
        leaves = [k for k, v in nodes.items() if not v.get("requires")]
        lat = []
        for _ in range(200):
            leaf, val = rng.choice(leaves), rng.choice(["UP", "DOWN", "UNKNOWN"])
            nodes[leaf]["state"] = val
            t = time.perf_counter(); g.set_state(leaf, val); lat.append(time.perf_counter() - t)
        out["f1_incremental_p95_ms"] = p95(lat) * 1000
        ref = reference_f1(nodes)
        ok["f1_incremental_equals_reference"] = g.state == ref

        qs = sorted(k for k in nodes if k.startswith("svc:"))
        plan = [{"id": q, "gating": True, "questions": [q]} for q in qs]
        verdict = {"UP": "PASS", "DOWN": "FAIL", "UNKNOWN": "UNKNOWN"}
        expect = "FAIL" if any(ref[q] == "DOWN" for q in qs) else "UNKNOWN" if any(ref[q] == "UNKNOWN" for q in qs) else "PASS"
        for label, workers in (("single", 1), ("concurrent4", 4)):
            t0 = time.perf_counter()
            run = worker.create_run(twin, ws, "e12", plan)
            created = time.perf_counter()
            delays, accepted = [], []
            lk = threading.Lock()

            def work(wid):
                while True:
                    j = worker.claim(twin, ws, f"w{wid}", 60, run=run)
                    if j is None:
                        return
                    d = time.perf_counter() - created
                    q = j["question"]
                    # Contract C1: a FAIL must carry a witness; name the requirements that are not UP.
                    wit = ("requires-not-up:" + ",".join(r for r in nodes[q]["requires"] if ref[r] != "UP")) if ref[q] == "DOWN" else None
                    res = worker.publish(twin, ws, j["job"], j["attempt"], verdict=verdict[ref[q]], witness=wit)
                    with lk:
                        delays.append(d); accepted.append(res)
            ths = [threading.Thread(target=work, args=(i,)) for i in range(workers)]
            for th in ths:
                th.start()
            for th in ths:
                th.join()
            seal = worker.terminal(twin, ws, run, "COMPLETED")
            out[f"jobs_{label}_s"] = time.perf_counter() - t0
            out[f"jobs_{label}_queue_delay_p95_s"] = p95(delays)
            out[f"jobs_{label}_questions"] = len(qs)
            ok[f"jobs_{label}_all_published_once"] = accepted.count("accepted") == len(qs) == len(accepted)
            ok[f"jobs_{label}_aggregate_equals_reference"] = seal["aggregate"] == expect

    # One failed request of each kind: a malformed plan and a read of another workspace's revision.
    t = time.perf_counter()
    try:
        worker.create_run(twin, ws, "e12", [{"id": "", "gating": True}])
        ok["failed_request_rejected"] = False
    except ValueError:
        ok["failed_request_rejected"] = True
    try:
        twin.read(f"e12-other-{uuid.uuid4()}", r2)
        ok["cross_workspace_read_not_found"] = False
    except NotFound:
        ok["cross_workspace_read_not_found"] = True
    out["failed_request_s"] = time.perf_counter() - t
    return out, ok


def child(size, mode, kind):
    from cyberforge.twin.store import Twin, default_dsns, owner_admin
    owner, app, _ = default_dsns()
    twin = Twin(app, pool_size=6)
    admin = owner_admin(owner)
    samples = []
    reps = 1 if kind == "cold" else WARM + 1
    for i in range(reps):
        pg0, r0, w0 = pg_cpu_s(), resource.getrusage(resource.RUSAGE_SELF), time.perf_counter()
        out, ok = sample(size, mode, twin, admin)
        r1 = resource.getrusage(resource.RUSAGE_SELF)
        out["wall_s"] = time.perf_counter() - w0
        out["cpu_s"] = (r1.ru_utime - r0.ru_utime) + (r1.ru_stime - r0.ru_stime)
        out["pg_cpu_s"] = pg_cpu_s() - pg0
        out["peak_rss_mib"] = r1.ru_maxrss / 1024
        out["integrity"] = ok
        if kind == "cold" or i > 0:
            samples.append(out)
    twin.close(); admin.close()
    print(json.dumps(samples))


def summarize(samples):
    keys = [k for k, v in samples[0].items() if isinstance(v, (int, float)) and not isinstance(v, bool)]
    s = {}
    for k in keys:
        vals = [x[k] for x in samples]
        s[k] = {"median": round(statistics.median(vals), 4), "max": round(max(vals), 4)}
    s["integrity_all"] = all(all(x["integrity"].values()) for x in samples)
    s["integrity_failures"] = sorted({k for x in samples for k, v in x["integrity"].items() if not v})
    return s


def main(outp):
    from cyberforge.twin.store import default_dsns, migrate
    owner, _, pw = default_dsns()
    if not owner:
        sys.exit("needs CYBERFORGE_DATABASE_URL")
    migrate(owner, pw)
    result = {"experiment": "E12", "host": {"cpus": os.cpu_count(), "mem_gib": round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)},
              "workloads": {}}
    for size, mode in [(n, "estate") for n in SIZES] + [(ENTITY_ONLY, "entities")]:
        label = f"{mode}-{size}"
        cold = []
        for _ in range(COLD):
            p = subprocess.run([sys.executable, __file__, "--child", str(size), mode, "cold"], capture_output=True, text=True, check=True)
            cold += json.loads(p.stdout.strip().splitlines()[-1])
        p = subprocess.run([sys.executable, __file__, "--child", str(size), mode, "warm"], capture_output=True, text=True, check=True)
        warm = json.loads(p.stdout.strip().splitlines()[-1])
        result["workloads"][label] = {"cold": summarize(cold), "warm": summarize(warm), "samples": {"cold": cold, "warm": warm}}
        print(label, "cold wall", result["workloads"][label]["cold"]["wall_s"], "warm wall", result["workloads"][label]["warm"]["wall_s"],
              "integrity", result["workloads"][label]["cold"]["integrity_all"] and result["workloads"][label]["warm"]["integrity_all"], flush=True)
    w = result["workloads"]
    result["checks"] = {
        "integrity_constant_across_sizes": all(v[k]["integrity_all"] for v in w.values() for k in ("cold", "warm")),
        "small_run_under_120s": w["estate-50"]["cold"]["wall_s"]["max"] <= 120,
        "f1_5k_sweep_under_60s": w["estate-5000"]["cold"]["f1_sweep_s"]["max"] <= 60,
        "f1_incremental_p95_under_200ms_at_5k": w["estate-5000"]["warm"]["f1_incremental_p95_ms"]["max"] <= 200,
    }
    with open(outp, "w") as f:
        json.dump(result, f, indent=1, sort_keys=True)
    print(json.dumps(result["checks"]))


if __name__ == "__main__":
    if sys.argv[1] == "--child":
        child(int(sys.argv[2]), sys.argv[3], sys.argv[4])
    else:
        main(sys.argv[1])
