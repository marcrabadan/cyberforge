"""Run orchestration on PostgreSQL: sealed plans, fenced jobs, single terminal seal
(contracts C1, C2, C4, C8; E07, E11).

* A run's plan is sealed at creation. One job per (run, question, epoch).
* A claim increments the job's attempt and sets a lease. An expired lease can be re-claimed; the
  previous attempt is then *stale*.
* Publication is fenced under row locks: the job must be CLAIMED by the caller's attempt, the run
  must be RUNNING and the job's epoch must be the run's current epoch. A replay of an identical
  result is idempotent; a different result for the same question records a CONFLICT.
* The terminal transition is one compare-and-set from RUNNING, in the transaction that computes the
  aggregate from the stored results. A later terminal request returns the existing seal.
"""
import json
import uuid

from .canon import canon
from .verdict import aggregate, effective, validate_plan

TERMINAL = {"COMPLETED", "CANCELLED", "ERROR"}


def create_run(twin, ws, actor, plan, payloads=None, envelope=None):
    questions = validate_plan(plan)
    rid = uuid.uuid4()
    with twin.tx(ws) as c:
        if not _authorized(c, ws, actor):
            from .store import NotFound
            raise NotFound("workspace")
        c.execute("INSERT INTO twin.run(workspace,id,actor,plan,state) VALUES (%s,%s,%s,%s::jsonb,'RUNNING')", (ws, rid, actor, canon(plan)))
        for q in questions:
            c.execute("INSERT INTO twin.job(workspace,id,run,question,epoch,payload,state,actor) VALUES (%s,%s,%s,%s,0,%s::jsonb,'QUEUED',%s)",
                      (ws, uuid.uuid4(), rid, q, canon((payloads or {}).get(q, {})), actor))
        if envelope is not None:
            c.execute("INSERT INTO twin.run_envelope(workspace,run,envelope) VALUES (%s,%s,%s::jsonb)", (ws, rid, canon(envelope)))
    return str(rid)


def _authorized(c, ws, actor):
    """C13: the run's actor must still hold an editor grant on a live workspace. Checked at run
    creation, at claim and at publication, so a revocation stops queued and in-flight work."""
    return c.execute("SELECT " + _GRANT.format(a="%s", ws="%s"), (actor, ws)).fetchone()[0]


_GRANT = """EXISTS (SELECT 1 FROM twin.grants g JOIN twin.workspace w ON w.id=g.workspace
               WHERE g.principal={a} AND g.workspace={ws} AND g.role='editor' AND NOT w.deleted)"""


def _log(c, ws, run, what, q=None):
    c.execute("INSERT INTO twin.event_log(workspace,run,what,question) VALUES (%s,%s,%s,%s)", (ws, run, what, q))


def claim(twin, ws, worker, lease_s=30, question=None, run=None):
    """Claim one queued job or one whose lease expired. Returns (job_id, attempt, question, epoch, payload) or None."""
    with twin.tx(ws) as c:
        # C13: only jobs whose actor still holds an editor grant on the live workspace are claimable.
        actors = [x[0] for x in c.execute("SELECT g.principal FROM twin.grants g JOIN twin.workspace w ON w.id=g.workspace "
                                          "WHERE g.workspace=%s AND g.role='editor' AND NOT w.deleted", (ws,))]
        if not actors:
            return None
        r = c.execute("""SELECT j.id FROM twin.job j JOIN twin.run r ON r.workspace=j.workspace AND r.id=j.run
                         WHERE j.workspace=%s AND r.state='RUNNING' AND j.epoch=r.epoch
                           AND (j.state='QUEUED' OR (j.state='CLAIMED' AND j.lease_until < clock_timestamp()))
                           AND (%s::text IS NULL OR j.question=%s) AND (%s::uuid IS NULL OR j.run=%s)
                           AND j.actor = ANY(%s)
                         ORDER BY j.question LIMIT 1 FOR UPDATE OF j SKIP LOCKED""", (ws, question, question, run, run, actors)).fetchone()
        if not r:
            return None
        row = c.execute("""UPDATE twin.job SET state='CLAIMED', attempt=attempt+1, owner=%s,
                           lease_until=clock_timestamp() + make_interval(secs => %s)
                           WHERE workspace=%s AND id=%s RETURNING id, attempt, question, epoch, payload, run""",
                        (worker, lease_s, ws, r[0])).fetchone()
        _log(c, ws, row[5], f"claim:{worker}:{row[1]}", row[2])
    return {"job": str(row[0]), "attempt": row[1], "question": row[2], "epoch": row[3], "payload": row[4], "run": str(row[5])}


def publish(twin, ws, job_id, attempt, *, verdict, witness=None, evaluated=None, total=None, digest=None,
            scope_proof=None, body=None, fail_before_commit=None, cache=None):
    """Fenced publication. Returns 'accepted', 'duplicate', 'conflict' or 'rejected:<reason>'.

    ``cache=(key, body)`` stores an engine-cache entry in the same fenced transaction, so a stale attempt
    can publish no cache entry either (AC-1.46)."""
    with twin.tx(ws) as c:
        j = c.execute("SELECT run, question, epoch, state, attempt, actor FROM twin.job WHERE workspace=%s AND id=%s FOR UPDATE",
                      (ws, job_id)).fetchone()
        if not j:
            return "rejected:unplanned"
        run, question, epoch, jstate, jattempt, actor = j
        if not _authorized(c, ws, actor):
            _log(c, ws, run, "rejected:revoked", question); return "rejected:revoked"
        r = c.execute("SELECT state, epoch, plan FROM twin.run WHERE workspace=%s AND id=%s FOR UPDATE", (ws, run)).fetchone()
        if r[0] != "RUNNING":
            _log(c, ws, run, "rejected:terminal", question); return "rejected:terminal"
        if epoch != r[1]:
            _log(c, ws, run, "rejected:stale-epoch", question); return "rejected:stale-epoch"
        if jattempt != attempt or jstate not in ("CLAIMED", "DONE"):
            _log(c, ws, run, "rejected:stale-attempt", question); return "rejected:stale-attempt"
        q = validate_plan(r[2])[question]
        if evaluated is None:
            evaluated = int(q["total"] == 1 and verdict in ("PASS", "FAIL"))
        if total is None:
            total = q["total"]
        rec = {"verdict": verdict, "witness": witness, "evaluated": evaluated, "total": total, "scope_proof": scope_proof}
        try:
            effective(q, rec)
        except ValueError as e:
            _log(c, ws, run, str(e), question); return str(e)
        prior = c.execute("SELECT verdict, witness, evaluated, total, digest, scope_proof FROM twin.result WHERE workspace=%s AND run=%s AND question=%s AND epoch=%s",
                          (ws, run, question, epoch)).fetchone()
        if prior:
            if tuple(prior) == (verdict, witness, evaluated, total, digest, scope_proof):
                _log(c, ws, run, "duplicate", question); return "duplicate"
            c.execute("INSERT INTO twin.conflict VALUES (%s,%s,%s) ON CONFLICT DO NOTHING", (ws, run, question))
            _log(c, ws, run, "conflict", question); return "conflict"
        c.execute("""INSERT INTO twin.result(workspace,run,question,epoch,verdict,digest,witness,evaluated,total,attempt,body,scope_proof)
                     VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s)""",
                  (ws, run, question, epoch, verdict, digest, witness, evaluated, total, attempt, canon(body or {}), scope_proof))
        if cache is not None:
            c.execute("INSERT INTO twin.engine_cache(workspace,key,body,run,attempt) VALUES (%s,%s,%s::jsonb,%s,%s) ON CONFLICT DO NOTHING",
                      (ws, cache[0], canon(cache[1]), run, attempt))
        if fail_before_commit:
            fail_before_commit()          # crash-point injection for E11: raises, the transaction rolls back
        c.execute("UPDATE twin.job SET state='DONE' WHERE workspace=%s AND id=%s", (ws, job_id))
        _log(c, ws, run, "accepted", question)
    return "accepted"


def advance_epoch(twin, ws, run):
    """The effective state changed: results of the old epoch can no longer be published."""
    with twin.tx(ws) as c:
        r = c.execute("UPDATE twin.run SET epoch=epoch+1 WHERE workspace=%s AND id=%s AND state='RUNNING' RETURNING epoch, actor", (ws, run)).fetchone()
        if not r:
            return None
        for (q, payload) in c.execute("SELECT question, payload FROM twin.job WHERE workspace=%s AND run=%s AND epoch=%s", (ws, run, r[0] - 1)).fetchall():
            c.execute("INSERT INTO twin.job(workspace,id,run,question,epoch,payload,state,actor) VALUES (%s,%s,%s,%s,%s,%s::jsonb,'QUEUED',%s)",
                      (ws, uuid.uuid4(), run, q, r[0], canon(payload), r[1]))
        _log(c, ws, run, f"epoch:{r[0]}")
    return r[0]


def terminal(twin, ws, run, state):
    """Single terminal compare-and-set. Returns the seal (new or existing)."""
    if state not in TERMINAL:
        raise ValueError(state)
    with twin.tx(ws) as c:
        r = c.execute("SELECT state, sealed, plan, epoch FROM twin.run WHERE workspace=%s AND id=%s FOR UPDATE", (ws, run)).fetchone()
        if r is None:
            from .store import NotFound
            raise NotFound("run")
        if r[0] != "RUNNING":
            _log(c, ws, run, f"terminal-rejected:{state}")
            return r[1]
        results = {q: {"verdict": v, "witness": w, "evaluated": e, "total": t, "scope_proof": sp}
                   for q, v, w, e, t, sp in c.execute("SELECT question, verdict, witness, evaluated, total, scope_proof FROM twin.result WHERE workspace=%s AND run=%s AND epoch=%s",
                                                  (ws, run, r[3]))}
        conflicts = {x[0] for x in c.execute("SELECT question FROM twin.conflict WHERE workspace=%s AND run=%s", (ws, run))}
        sealed = {"state": state, **aggregate(r[2], state, results, conflicts)}
        c.execute("UPDATE twin.run SET state=%s, sealed=%s::jsonb WHERE workspace=%s AND id=%s AND state='RUNNING'",
                  (state, json.dumps(sealed), ws, run))
        _log(c, ws, run, f"terminal:{state}")
        # AC-1.26: the run's events commit with its seal, or not at all.
        from . import outbox
        outbox.sealed_events(c, ws, run, sealed, results)
    return sealed


def sealed(twin, ws, run):
    with twin.tx(ws) as c:
        r = c.execute("SELECT sealed FROM twin.run WHERE workspace=%s AND id=%s", (ws, run)).fetchone()
    return r[0] if r else None


def ledger(twin, ws, run):
    with twin.tx(ws) as c:
        return [tuple(x) for x in c.execute("SELECT question, epoch, verdict, attempt FROM twin.result WHERE workspace=%s AND run=%s ORDER BY question, epoch", (ws, run))]
