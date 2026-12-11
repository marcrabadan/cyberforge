# Run from the repository root: PYTHONPATH=. python docs/reviews/phase-3-3-acceptance/independent_probes.py
# Set CYBERFORGE_DATABASE_URL to repeat the verdict cases on PostgreSQL.
"""Independent closure probes for ACC-01..ACC-06 on PR #9 head fbbc328.
Expected values are written by hand from the acceptance matrix, not computed by the model."""
import copy, json, os, sys, tempfile, uuid
from diagnostics.phase3_1 import verdict as V, fencing, kernel as K, authz as A, inventory as I

PG = os.getenv("CYBERFORGE_DATABASE_URL")
fails = []
def check(name, got, want):
    ok = got == want if not callable(want) else want(got)
    print(("PASS " if ok else "FAIL ") + name + f"  got={got!r}")
    if not ok: fails.append(name)

def backends():
    yield "memory", None
    d = tempfile.mkdtemp(); yield "sqlite", fencing.sqlite_store(os.path.join(d, "p.db"))
    if PG: yield "postgres", fencing.postgres_store(PG, "probe_" + uuid.uuid4().hex[:10])

def seal(backend, store, plan, pubs, state="COMPLETED"):
    """pubs: list of (question, verdict, kwargs). Returns (aggregate, exit_code, publish outcomes)."""
    if store is None:
        r = V.Run(plan); outs = [r.publish(q, v, **kw) for q, v, kw in pubs]
        s = r._terminal(state); return s["aggregate"], s["exit_code"], outs
    run, job = "r" + uuid.uuid4().hex[:8], "j" + uuid.uuid4().hex[:8]
    store.create_run(run, job, plan); att = store.claim(job, "w")
    outs = [store.publish_result(job, att, run, q, v, kw.pop("digest", "d-" + q + str(v)), **kw) for q, v, kw in copy.deepcopy(pubs)]
    s = store.seal(run, state)[1]
    return s["aggregate"], s["exit_code"], outs

def is_incomplete(x): return x[:2] == ("INCOMPLETE", 3)

for name, store in backends():
    # ---- ACC-01: unproven NOT_APPLICABLE must not yield PASS
    plan = (V.Check("C", True, ("p", "na")),)
    check(f"ACC-01 {name} unproved NA + PASS -> INCOMPLETE/3",
          seal(name, store, plan, [("p", "PASS", {}), ("na", "NOT_APPLICABLE", {})]), is_incomplete)
    check(f"ACC-01 {name} NA with invented proof on unplanned-empty question -> INCOMPLETE/3",
          seal(name, store, plan, [("p", "PASS", {}), ("na", "NOT_APPLICABLE", {"scope_proof": "trust me", "coverage": (0, 0)})]), is_incomplete)
    plan2c = (V.Check("C1", True, ("a",)), V.Check("C2", True, ("b",)))
    check(f"ACC-01 {name} two gating checks, PASS + unproved NA (Codex thread) -> INCOMPLETE/3",
          seal(name, store, plan2c, [("a", "PASS", {}), ("b", "NOT_APPLICABLE", {})]), is_incomplete)
    planp = (V.Check("C", True, (V.Question("p"), V.Question("na", 0, "proof-123"))),)
    check(f"ACC-01 {name} proved NA + PASS -> PASS/0",
          seal(name, store, planp, [("p", "PASS", {}), ("na", "NOT_APPLICABLE", {"scope_proof": "proof-123", "coverage": (0, 0)})])[:2], ("PASS", 0))
    check(f"ACC-01 {name} wrong proof text -> INCOMPLETE/3",
          seal(name, store, planp, [("p", "PASS", {}), ("na", "NOT_APPLICABLE", {"scope_proof": "proof-999", "coverage": (0, 0)})]), is_incomplete)
    planall = (V.Check("C", True, (V.Question("na", 0, "pr"),)),)
    check(f"ACC-01 {name} all-inapplicable gating -> INCOMPLETE/3",
          seal(name, store, planall, [("na", "NOT_APPLICABLE", {"scope_proof": "pr", "coverage": (0, 0)})]), is_incomplete)
    # ---- ACC-02: malformed coverage must not yield PASS
    plan2 = (V.Check("C", True, (V.Question("q", 2),)),)
    for cov in ([0, 0], [2, 1], [-1, -1], ["1", "1"], [], [True, True], [1.0, 2.0], (3, 3), [2, 2, 2], "22", None):
        check(f"ACC-02 {name} coverage={cov!r} -> not PASS",
              seal(name, store, plan2, [("q", "PASS", {"coverage": cov})]), lambda x: x[0] != "PASS")
    check(f"ACC-02 {name} coverage=[1,2] partial -> INCOMPLETE/3",
          seal(name, store, plan2, [("q", "PASS", {"coverage": [1, 2]})]), is_incomplete)
    check(f"ACC-02 {name} coverage=[2,2] complete -> PASS/0",
          seal(name, store, plan2, [("q", "PASS", {"coverage": [2, 2]})])[:2], ("PASS", 0))
    if store is not None:   # stored inconsistent row written behind the model's back
        run, job = "r" + uuid.uuid4().hex[:8], "j" + uuid.uuid4().hex[:8]
        store.create_run(run, job, plan2); att = store.claim(job, "w")
        store.publish_result(job, att, run, "q", "PASS", "d", coverage=[2, 2])
        c = store.conn(); c.execute(store.q("UPDATE results SET evaluated = 5 WHERE run_id = ?"), (run,))
        if hasattr(c, "commit"): c.commit()
        c.close()
        check(f"ACC-02 {name} stored evaluated>total -> not PASS", store.seal(run, "COMPLETED")[1]["aggregate"], lambda a: a != "PASS")

# ---- ACC-03: corrupted warm cache must not hide the outage
sc = json.load(open("tests/fixtures/phase3_1/simulation_timelines.json"))["single_path"]
def states(k): return [(e["t"], e["state"]) for e in k.epochs]
cold = K.Kernel(copy.deepcopy(sc)); cache = {}; cold.run(cache=cache)
check("ACC-03 cold run outage at t=10", states(cold), [(0, "UP"), (10, "DOWN"), (20, "UP")])
for label in ("BOGUS", None, "fail", 0):
    c2 = copy.deepcopy(cache)
    for key, v in c2.items():
        if v["verdict"] == "FAIL": v["verdict"] = label
    warm = K.Kernel(copy.deepcopy(sc)); warm.run(cache=c2)
    check(f"ACC-03 warm cache with FAIL->{label!r} still shows outage", states(warm), [(0, "UP"), (10, "DOWN"), (20, "UP")])
c3 = {k: v["verdict"] for k, v in cache.items()}   # legacy bare-string cache format
warm = K.Kernel(copy.deepcopy(sc)); warm.run(cache=c3)
check("ACC-03 legacy bare-string cache entries are not trusted", states(warm), [(0, "UP"), (10, "DOWN"), (20, "UP")])
c4 = {k: {**v, "engine": "ref-l3@1"} for k, v in cache.items()}  # wrong engine version under right key
warm = K.Kernel(copy.deepcopy(sc)); warm.run(cache=c4)
check("ACC-03 entry with mismatched engine inside envelope rejected", states(warm), [(0, "UP"), (10, "DOWN"), (20, "UP")])

# ---- ACC-04: UNKNOWN / missing evidence must not be UP
def deliver_all(v): return lambda k, pending: [{**r, "verdict": v} for r in pending]
for v, want in (("UNKNOWN", "UNKNOWN"), ("NOT_EVALUATED", "NOT_EVALUATED"), ("NOT_APPLICABLE", "NOT_EVALUATED")):
    k = K.Kernel(copy.deepcopy(sc)); k.run(deliver=deliver_all(v))
    check(f"ACC-04 all-{v} single provider -> never UP", {s for _, s in states(k)}, {want})
k = K.Kernel(copy.deepcopy(sc)); k.run(deliver=lambda k, p: [None])
check("ACC-04 no answers before deadline -> NOT_EVALUATED", {s for _, s in states(k)}, {"NOT_EVALUATED"})
mixed = lambda k, p: [{**r, "verdict": "PASS" if r["question"] == "Q1" else "UNKNOWN"} for r in p]
k = K.Kernel(copy.deepcopy(sc)); k.run(deliver=mixed)
check("ACC-04 one flow PASS, return flow UNKNOWN -> not UP", {s for _, s in states(k)}, lambda s: "UP" not in s)
red = copy.deepcopy(sc); red["service"] = {"providers": {"a": ["Q1"], "b": ["Q2"]}, "min_providers": 1}
k = K.Kernel(red); k.run(deliver=mixed)
check("ACC-04 redundant quorum 1: one provider proven UP -> UP", {s for _, s in states(k)}, {"UP"})
red["service"]["min_providers"] = 2
k = K.Kernel(copy.deepcopy(red)); k.run(deliver=mixed)
check("ACC-04 quorum 2 with one UNKNOWN provider -> UNKNOWN", {s for _, s in states(k)}, {"UNKNOWN"})

# ---- ACC-05: immutable job ownership
w = A.World({"ws1": "t1", "ws2": "t1"}, [("alice", "ws1", "editor"), ("bob", "ws1", "editor"), ("bob", "ws2", "editor")])
check("ACC-05 alice enqueues j", w.enqueue("j", "alice", "ws1", [], 0), "ALLOW")
before = copy.deepcopy(w.jobs)
check("ACC-05 bob reuses j in same workspace -> DENY", w.enqueue("j", "bob", "ws1", [], 1), "DENY")
check("ACC-05 bob reuses j in other workspace -> DENY", w.enqueue("j", "bob", "ws2", [], 1), "DENY")
check("ACC-05 binding unchanged after collisions", w.jobs, before)
check("ACC-05 identical replay idempotent", w.enqueue("j", "alice", "ws1", [], 2), "ALLOW")
w.claim("j", 3); check("ACC-05 publish art1", w.publish("j", "art1", [], 4), "ALLOW")
w.enqueue("k", "bob", "ws2", [], 5); w.claim("k", 5)
check("ACC-05 other job cannot overwrite art1", w.publish("k", "art1", [], 6), "DENY")
check("ACC-05 art1 still owned by ws1/j", w.artifacts["art1"], {"workspace": "ws1", "job": "j"})
check("ACC-05 re-enqueue finished j does not reset state", (w.enqueue("j", "alice", "ws1", [], 7), w.jobs["j"]["state"]), ("ALLOW", "done"))

# ---- ACC-06: duplicate paginated records
def batch(pages, items, total, **extra):
    return {"id": "b1", "source_instance": "s1", "snapshot_id": "snap", "authority_scope": ["dc"],
            "items": [{"id": i, "scope": "dc"} for i in items],
            "completeness": {"terminal_marker": True, "pages_expected": len(pages), "declared_total": total, "scope": ["dc"],
                             "pages_received": [{"number": n + 1, "source_instance": "s1", "snapshot_id": "snap", "in_scope_ids": p} for n, p in enumerate(pages)]},
            **extra}
existing = {"A": "dc", "B": "dc"}
for desc, b in (("pages A/A items A/A", batch([["A"], ["A"]], ["A", "A"], 2)),
                ("pages A/B items A/A", batch([["A"], ["B"]], ["A", "A"], 2)),
                ("pages A/A items A/B", batch([["A"], ["A"]], ["A", "B"], 2)),
                ("pages A/B items A only", batch([["A"], ["B"]], ["A"], 2)),):
    r = I.import_batch(existing, b)
    check(f"ACC-06 {desc} -> zero removals", (r["completeness"], r["proposed_deletions"]), ("PARTIAL", []))
b = batch([["A"], []], ["A"], 1)
r = I.import_batch(existing, b)
check("ACC-06 control: genuine complete A-only proposes removing B", [d["id"] for d in r["proposed_deletions"]], ["B"])
b = batch([["A"], ["B"]], ["A", "B"], 2); b["completeness"]["pages_received"][1]["snapshot_id"] = "other"
check("ACC-06 page from another snapshot -> PARTIAL", I.completeness(b), "PARTIAL")
b = batch([["A"]], ["A"], 1, tombstones=[{"id": "B", "scope": "dc", "source_instance": "other-source"}])
b["completeness"]["terminal_marker"] = False
check("ACC-06 tombstone from another source ignored", I.import_batch(existing, b)["proposed_deletions"], [])

print(f"\n{len(fails)} failing probes"); sys.exit(1 if fails else 0)
