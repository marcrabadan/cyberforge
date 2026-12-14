"""Validation runs as fenced jobs on PostgreSQL (Increment 1 slice 3).

* ``submit`` plans a run against one model revision: each profile check becomes one question with its scope
  cardinality, and the run envelope pins the revision, its manifest, the profile and the engine versions
  (AC-1.13, AC-1.37). The plan is sealed at creation (``twin.worker.create_run``).
* ``work_once`` claims one job and answers it. Results, cache entries and the final seal go through the fenced
  publication of ``twin.worker``, so an attempt whose lease expired and was re-claimed writes nothing (AC-1.9,
  AC-1.46). An idle cycle performs no write.
* The engine cache is keyed by tenant, manifests, check, engine identity, vendor-profile versions, assumption
  overrides, seed and budget; it lives under workspace row-level security, so two tenants never share an entry
  (AC-1.32). A hit is recorded in the result and listed in ``envelope.cache_hits``.
* ``cancel`` is the single terminal compare-and-set: completed checks stay, the rest read
  ``NOT_EVALUATED (cancelled)`` and the aggregate is INCOMPLETE, or FAIL when a gating FAIL exists (AC-1.36).
* ``report`` renders the sealed record; it never recomputes the aggregate (AC-1.45).
"""
from ..engines import contract
from ..twin import worker as W
from ..twin.canon import digest
from . import profiles
from .runner import ProfileNotRunnable, preflight, scope

# Refusals that mean "this attempt may not write"; any other rejection is about the answer itself.
FENCE_REJECTIONS = {"rejected:unplanned", "rejected:revoked", "rejected:terminal", "rejected:stale-epoch", "rejected:stale-attempt"}


def submit(twin, models, ws, actor, revision, *, baseline=None, profile_id="service-change", version=1, registry=None,
           budget=None, seed=0, overrides=None, vendor_profiles=None, allow_incomplete=False, reproduction_of=None, engines=None):
    registry = registry or contract.DEFAULT
    profile = profiles.get(profile_id, version)
    # Hold the collector lock shared from reading the revisions until the run envelope (their pin) is published, so a
    # retention sweep cannot collect them in between (slice 8).
    with models.pinning(ws):
        rev = models.revision(ws, revision)
        base = models.revision(ws, baseline) if baseline else None
        candidate = models.read(ws, rev["id"])
        base_entities = models.read(ws, base["id"]) if base else None
        # Scope first: a gating check whose scope is proven empty needs no engine (CHANGE_VALIDATION §4.3).
        scopes = {c["id"]: scope(c["id"], base_entities, candidate) for c in profile}
        missing = preflight(profile, registry, scopes)
        if missing and not allow_incomplete:
            raise ProfileNotRunnable(missing)
        plan = []
        for c in profile:
            total, proof = scopes[c["id"]]
            q = {"id": c["id"], "total": total}
            if proof:
                q["scope_proof"] = proof
            plan.append({"id": c["id"], "gating": c["gating"], "questions": [q]})
        envelope = {"revision_id": rev["id"], "manifest_id": rev["manifest_id"],
                    "baseline_revision_id": base["id"] if base else None, "baseline_manifest_id": base["manifest_id"] if base else None,
                    "profile": {"id": profile_id, "version": version}, "engines": registry.pinned(), "budget": budget, "seed": seed,
                    "overrides": overrides or {}, "vendor_profiles": vendor_profiles or {}, "missing": missing}
        if engines is not None:
            envelope["engines"] = engines   # a reproduction pins the original run's engine versions
        if reproduction_of:
            envelope["reproduction_of"] = str(reproduction_of)
        return W.create_run(twin, ws, actor, plan, {c["id"]: {"check": c["id"]} for c in profile}, envelope=envelope)


def _envelope(c, ws, run):
    row = c.execute("SELECT envelope FROM twin.run_envelope WHERE workspace=%s AND run=%s", (ws, run)).fetchone()
    return row[0] if row else None


def cache_key(tenant, env, check, engine):
    return digest({"tenant": tenant, "manifest": env["manifest_id"], "baseline_manifest": env["baseline_manifest_id"],
                   "check": check, "engine": engine.digest if engine else None, "vendor_profiles": env["vendor_profiles"],
                   "overrides": env["overrides"], "seed": env["seed"], "budget": env["budget"]})


def work_once(twin, models, ws, worker_id, *, registry=None, lease_s=30, run=None, crash=None, timeout=None):
    """Claim and answer one job. Returns None when there is nothing to do (and nothing was written),
    otherwise {"job", "attempt", "question", "outcome", "cache_hit"}.

    ``crash(point)`` is a test hook: "claimed" (after the claim commits), "answered" (engine done, nothing
    published) and "published" (result committed, run not yet sealed) let a test kill the worker mid-job.
    When nothing is claimable, a run whose jobs are all done but which is still RUNNING is sealed."""
    registry = registry or contract.DEFAULT
    job = W.claim(twin, ws, worker_id, lease_s=lease_s, run=run)
    if job is None:
        _recover(twin, ws, run)
        return None
    if crash:
        crash("claimed")
    check = job["question"]
    with twin.tx(ws) as c:
        env = _envelope(c, ws, job["run"])
        tenant = c.execute("SELECT tenant FROM twin.workspace WHERE id=%s", (ws,)).fetchone()[0]
        plan = c.execute("SELECT plan FROM twin.run WHERE workspace=%s AND id=%s", (ws, job["run"])).fetchone()[0]
    q = next(x for ch in plan for x in ch["questions"] if x["id"] == check)
    total, proof = q["total"], q.get("scope_proof")
    engine = registry.resolve(check, env["engines"])
    key = cache_key(tenant, env, check, engine)
    with twin.tx(ws) as c:
        # A reproduction recomputes every answer: a cache hit would only repeat the first run (AC-1.10).
        hit = None if env.get("reproduction_of") else \
            c.execute("SELECT body FROM twin.engine_cache WHERE workspace=%s AND key=%s", (ws, key)).fetchone()
    if hit:
        r, cached = hit[0], True
    else:
        cached = False
        if engine is None and total == 0 and proof:
            # The planner proved the scope empty: nothing to evaluate, with or without an engine (AC-1.22).
            r = {"verdict": "NOT_APPLICABLE", "evaluated": 0, "total": 0, "scope_proof": proof}
        elif engine is None:
            r = {"verdict": "NOT_EVALUATED", "evaluated": 0, "total": total,
                 "reason": "pinned engine version unavailable" if registry.provider(check) else "engine not available"}
        else:
            candidate = models.read(ws, env["revision_id"])
            baseline = models.read(ws, env["baseline_revision_id"]) if env["baseline_revision_id"] else None
            r = contract.invoke(engine, check, baseline, candidate, {"budget": env["budget"], "seed": env["seed"],
                                                                      "overrides": env["overrides"]}, timeout=timeout)
        if r["verdict"] == "NOT_APPLICABLE" and r.get("scope_proof") != proof:
            r = {"verdict": "NOT_EVALUATED", "evaluated": 0, "total": total, "reason": "scope proof does not match the plan"}
        if total == 0 and proof and r["verdict"] == "PASS" and not r.get("evaluated"):
            # An empty planned scope with its proof: nothing to evaluate, so the check does not apply.
            r = {"verdict": "NOT_APPLICABLE", "evaluated": 0, "total": 0, "scope_proof": proof}
        if r["verdict"] == "NOT_EVALUATED":
            r = {**r, "total": total, "evaluated": min(r.get("evaluated", 0) or 0, total)}
        r = {k: r[k] for k in ("verdict", "evaluated", "total", "witness", "scope_proof", "reason") if r.get(k) is not None}
    if crash:
        crash("answered")
    # Engine failures are not cached: a later run must try again.
    cacheable = not cached and engine is not None and not str(r.get("reason", "")).startswith("engine-failure")
    eng = {"name": engine.name, "version": engine.version} if engine else None
    outcome = W.publish(twin, ws, job["job"], job["attempt"], verdict=r["verdict"], witness=r.get("witness"),
                        evaluated=r.get("evaluated"), total=r.get("total"), scope_proof=r.get("scope_proof"), digest=digest(r),
                        body={"engine": eng, "cache_hit": cached, "reason": r.get("reason")},
                        cache=(key, r) if cacheable else None)
    if outcome.startswith("rejected:") and outcome not in FENCE_REJECTIONS:
        # The answer itself was refused (coverage, witness, scope proof). Retrying would repeat it, so settle the
        # question as NOT_EVALUATED with the reason; it can never become PASS.
        r = {"verdict": "NOT_EVALUATED", "evaluated": 0, "total": total, "reason": "result rejected: " + outcome.split(":", 1)[1]}
        outcome = W.publish(twin, ws, job["job"], job["attempt"], verdict="NOT_EVALUATED", evaluated=0, total=total,
                            digest=digest(r), body={"engine": eng, "cache_hit": False, "reason": r["reason"]})
    if crash:
        crash("published")
    if outcome in ("accepted", "duplicate"):
        _finish_if_done(twin, ws, job["run"])
    return {"job": job["job"], "attempt": job["attempt"], "question": check, "outcome": outcome, "cache_hit": cached}


def _finish_if_done(twin, ws, run):
    with twin.tx(ws) as c:
        open_jobs = c.execute("SELECT count(*) FROM twin.job j JOIN twin.run r ON r.workspace=j.workspace AND r.id=j.run "
                              "WHERE j.workspace=%s AND j.run=%s AND j.epoch=r.epoch AND j.state<>'DONE' AND r.state='RUNNING'",
                              (ws, run)).fetchone()[0]
        running = c.execute("SELECT state FROM twin.run WHERE workspace=%s AND id=%s", (ws, run)).fetchone()[0] == "RUNNING"
    if running and open_jobs == 0:
        W.terminal(twin, ws, run, "COMPLETED")


def _recover(twin, ws, run=None):
    """Seal runs whose every current job is done but that are still RUNNING, e.g. because the worker died between
    publishing the last result and sealing. Reads only, unless such a run exists."""
    with twin.tx(ws) as c:
        stranded = [str(x[0]) for x in c.execute(
            "SELECT r.id FROM twin.run r WHERE r.workspace=%s AND r.state='RUNNING' AND (%s::uuid IS NULL OR r.id=%s) "
            "AND NOT EXISTS (SELECT 1 FROM twin.job j WHERE j.workspace=r.workspace AND j.run=r.id AND j.epoch=r.epoch AND j.state<>'DONE')",
            (ws, run, run))]
    for r in stranded:
        W.terminal(twin, ws, r, "COMPLETED")


def drain(twin, models, ws, worker_id, **kw):
    """Work until no job is claimable. Returns the number of jobs answered."""
    n = 0
    while work_once(twin, models, ws, worker_id, **kw) is not None:
        n += 1
    return n


def cancel(twin, ws, run):
    return W.terminal(twin, ws, run, "CANCELLED")


def report(twin, ws, run):
    """The sealed record with its envelope; a running run reports its state only."""
    with twin.tx(ws) as c:
        row = c.execute("SELECT state, sealed FROM twin.run WHERE workspace=%s AND id=%s", (ws, run)).fetchone()
        if row is None:
            from ..twin.store import NotFound
            raise NotFound("run")
        env = _envelope(c, ws, run)
        results = {q: ({**(b or {}), **({"scope_proof": sp} if sp else {}), **({"witness": w} if w else {})}, v, e, t)
                   for q, b, v, e, t, sp, w in c.execute(
            "SELECT r.question, r.body, r.verdict, r.evaluated, r.total, r.scope_proof, r.witness FROM twin.result r JOIN twin.run x ON x.workspace=r.workspace "
            "AND x.id=r.run AND x.epoch=r.epoch WHERE r.workspace=%s AND r.run=%s", (ws, run))}
        conflicts = {x[0] for x in c.execute("SELECT question FROM twin.conflict WHERE workspace=%s AND run=%s", (ws, run))}
    state, sealed = row
    envelope = {**env, "cache_hits": sorted(q for q, (b, *_rest) in results.items() if b.get("cache_hit"))}
    if sealed is None:
        return {"state": state, "envelope": envelope}
    checks = {}
    for check, verdict in sealed["checks"].items():
        d = {"verdict": verdict}
        if verdict == "NOT_EVALUATED":
            if check in conflicts:
                d["reason"] = "conflict"
            elif check not in results:
                d["reason"] = "cancelled" if sealed["state"] == "CANCELLED" else "no result"
            else:
                body, v, ev, tot = results[check]
                d["reason"] = body.get("reason") or ("partial " + str(ev) + "/" + str(tot) if ev < tot else "result rejected")
        elif verdict == "NOT_APPLICABLE" and check in results and results[check][0].get("scope_proof"):
            d["reason"] = results[check][0]["scope_proof"]   # AC-1.22: why the check does not apply
        if check in results and results[check][0].get("witness") and verdict != "NOT_EVALUATED":
            d["witness"] = results[check][0]["witness"]   # the persisted evidence, part of the verdict body (slice 9)
        checks[check] = d
    envelope["not_evaluated"] = [{"check": k, "reason": d["reason"]} for k, d in checks.items() if d["verdict"] == "NOT_EVALUATED"]
    return {"state": sealed["state"], "aggregate": sealed["aggregate"], "exit_code": sealed["exit_code"], "checks": checks,
            "envelope": envelope}
