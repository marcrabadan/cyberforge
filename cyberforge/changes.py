"""Change lifecycle on the versioned model: propose, validate, approve or accept risk, record (Increment 1 slice 6;
CHANGE_VALIDATION §1; AC-1.15 – 1.17, 1.27 – 1.29, 1.54).

* A change is a branch forked from the base branch head plus one change set; the candidate is that branch's head.
* Validation submits a fenced run (``validation.jobs``) of the candidate against the base revision. Preflight
  refuses a profile whose gating capability has no engine (``ProfileNotRunnable``, HTTP 422) unless
  ``allow_incomplete``, and then nothing is enqueued.
* An approval or a risk acceptance is refused for a run that is not sealed. It records the binding tuple
  ``{change_set revision, base manifest_id, candidate manifest_id, run_id, sealed aggregate, profile version, engine
  set digest}`` from the sealed record, and the change is ``stale`` whenever any element differs now, for example
  when the base branch head moved. Recording a stale change is refused.
* Risk acceptance never changes the verdict. It needs ``change:accept-risk``, is allowed for UNKNOWN and
  INCOMPLETE, refused for FAIL (always when a critical invariant fails; other FAILs per workspace policy,
  default refused), and it expires.
* Every mutation and every denied action is audited with request ID, actor, tenant and the entity, change set,
  revision and run IDs that apply. The runtime role can only append audit rows.
"""
import json
import uuid
from datetime import datetime, timezone

from .engines import contract, logical
from .twin import outbox
from .model.canon import digest
from .twin.canon import canon
from .validation import jobs
from .validation.runner import ProfileNotRunnable

ROLE_PERMISSIONS = {
    "admin": {"change:propose", "change:validate", "change:approve", "change:accept-risk", "change:record"},
    "editor": {"change:propose", "change:validate", "change:approve", "change:record"},
    "viewer": set(),
}


class Denied(Exception):
    """403: the actor lacks the permission."""


class Refused(Exception):
    """422 or 409: the action is not allowed in the change's current state; ``status`` says which."""
    def __init__(self, message, status=422):
        super().__init__(message)
        self.status = status


def allowed(role, permission):
    return permission in ROLE_PERMISSIONS.get(role, set())


class Changes:
    def __init__(self, models, twin, registry=None):
        self.models, self.twin, self.registry = models, twin, registry or contract.DEFAULT

    # ---- audit ------------------------------------------------------------------------------
    def audit(self, ws, ctx, action, *, outcome="ok", entity=None, change=None, revision=None, run=None, detail=None):
        with self.twin.tx(ws) as c:
            c.execute("INSERT INTO twin.audit(workspace, actor, action, detail, request_id, tenant, entity, change_set, revision, run) "
                      "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (ws, ctx["actor"], action + ":" + outcome, canon(detail or {}), ctx["request_id"], ctx["tenant"],
                       entity, str(change) if change else None, str(revision) if revision else None, str(run) if run else None))

    def _transition(self, c, ws, cid, old, new, *, base, candidate, run):
        """Enqueue ``change.state_changed`` in the transaction ``c`` that moves the change (AC-1.26)."""
        if old == new:
            return
        mb = self.models.revision(ws, base)["manifest_id"] if base else None
        mc = self.models.revision(ws, candidate)["manifest_id"] if candidate else None
        outbox.enqueue(c, ws, "change.state_changed", {"change": str(cid), "from": old, "to": new, "run": str(run) if run else None,
                                                       "revision": str(candidate) if candidate else None, "manifest_id": mc,
                                                       "baseline_revision": str(base) if base else None, "baseline_manifest_id": mb})

    def _require(self, ws, ctx, permission, action, change=None):
        if not allowed(ctx["role"], permission):
            self.audit(ws, ctx, action, outcome="denied", change=change, detail={"missing": permission})
            raise Denied(permission)

    # ---- lifecycle ---------------------------------------------------------------------------
    def propose(self, ws, ctx, ops, *, base_branch="main", profile=("service-change", 1)):
        self._require(ws, ctx, "change:propose", "change.propose")
        from .model import entities as E
        E.admit(ops)   # AC-1.29: before anything is written, including the change branch
        cid = uuid.uuid4()
        base = self.models.head(ws, base_branch)
        if base is None:
            raise Refused("the base branch has no revision", 409)
        branch = "change/" + str(cid)
        self.models.fork(ws, branch, base)
        r = self.models.commit(ws, ops, author=ctx["actor"], expected_head=base, branch=branch, idempotency_key="change:" + str(cid))
        candidate = r["revision"]
        with self.twin.tx(ws) as c:
            c.execute("INSERT INTO twin.change(workspace,id,branch,base_branch,base_revision,candidate_revision,profile,state,author) "
                      "VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb,'materialized',%s)",
                      (ws, cid, branch, base_branch, base, candidate, json.dumps(list(profile)), ctx["actor"]))
            self._transition(c, ws, cid, None, "materialized", base=base, candidate=candidate, run=None)
        self.audit(ws, ctx, "change.propose", change=cid, revision=candidate,
                   detail={"base_revision": base, "status": r["status"], "operations": len(ops)})
        return self.get(ws, str(cid))

    def _row(self, ws, cid):
        try:
            cid = uuid.UUID(str(cid))
        except ValueError:
            raise KeyError("change") from None
        with self.twin.tx(ws) as c:
            row = c.execute("SELECT id, branch, base_branch, base_revision, candidate_revision, run, profile, state, author "
                            "FROM twin.change WHERE workspace=%s AND id=%s", (ws, cid)).fetchone()
        if row is None:
            raise KeyError("change")
        keys = ("id", "branch", "base_branch", "base_revision", "candidate_revision", "run", "profile", "state", "author")
        out = dict(zip(keys, row))
        for k in ("id", "base_revision", "candidate_revision", "run"):
            out[k] = str(out[k]) if out[k] else None
        return out

    def validate(self, ws, ctx, cid, *, allow_incomplete=False, budget=None, drain=False):
        self._require(ws, ctx, "change:validate", "change.validate", change=cid)
        ch = self._row(ws, cid)
        profile_id, version = ch["profile"]
        try:
            run = jobs.submit(self.twin, self.models, ws, ctx["actor"], ch["candidate_revision"], baseline=ch["base_revision"],
                              profile_id=profile_id, version=version, registry=self.registry, allow_incomplete=allow_incomplete,
                              budget=budget)
        except ProfileNotRunnable as e:
            self.audit(ws, ctx, "change.validate", outcome="refused", change=cid, revision=ch["candidate_revision"],
                       detail={"reason": "profile-not-runnable", "missing": e.missing})
            raise
        with self.twin.tx(ws) as c:
            old = c.execute("SELECT state FROM twin.change WHERE workspace=%s AND id=%s FOR UPDATE", (ws, uuid.UUID(ch["id"]))).fetchone()[0]
            c.execute("UPDATE twin.change SET run=%s, state='validating' WHERE workspace=%s AND id=%s", (uuid.UUID(run), ws, uuid.UUID(ch["id"])))
            self._transition(c, ws, ch["id"], old, "validating", base=ch["base_revision"], candidate=ch["candidate_revision"], run=run)
        self.audit(ws, ctx, "change.validate", change=cid, revision=ch["candidate_revision"], run=run,
                   detail={"profile": [profile_id, version], "allow_incomplete": allow_incomplete})
        if drain:
            jobs.drain(self.twin, self.models, ws, "inline:" + ctx["request_id"], registry=self.registry)
        return self.get(ws, cid)

    def binding(self, ws, ch):
        """The binding tuple of CHANGE_VALIDATION §1.2 as it stands now, or None while the run is not sealed."""
        if not ch["run"]:
            return None
        rep = jobs.report(self.twin, ws, ch["run"])
        if "aggregate" not in rep:
            return None
        env = rep["envelope"]
        return {"change_set_revision": ch["candidate_revision"], "base_manifest_id": env["baseline_manifest_id"],
                "candidate_manifest_id": env["manifest_id"], "run_id": ch["run"], "sealed_aggregate": rep["aggregate"],
                "profile": env["profile"], "engine_set_digest": digest(env["engines"]),
                "base_head": self.models.head(ws, ch["base_branch"]), "candidate_head": self.models.head(ws, ch["branch"])}

    def _sealed_or_refuse(self, ws, ctx, ch, action):
        b = self.binding(ws, ch)
        if b is None:
            self.audit(ws, ctx, action, outcome="refused", change=ch["id"], run=ch["run"], detail={"reason": "run not sealed"})
            raise Refused("the validation run is not sealed", 409)
        if b["base_head"] != ch["base_revision"]:
            self.audit(ws, ctx, action, outcome="refused", change=ch["id"], run=ch["run"], detail={"reason": "base moved"})
            raise Refused("the base branch moved; rebase and revalidate", 409)
        return b

    def approve(self, ws, ctx, cid):
        self._require(ws, ctx, "change:approve", "change.approve", change=cid)
        ch = self._row(ws, cid)
        b = self._sealed_or_refuse(ws, ctx, ch, "change.approve")
        if b["sealed_aggregate"] != "PASS":
            self.audit(ws, ctx, "change.approve", outcome="refused", change=cid, run=ch["run"], detail={"aggregate": b["sealed_aggregate"]})
            raise Refused("only a PASS can be approved; use risk acceptance for UNKNOWN or INCOMPLETE")
        self._decide(ws, ctx, ch, "approval", b)
        return self.get(ws, cid)

    def accept_risk(self, ws, ctx, cid, *, checks, reason, expires_at, allow_fail=False):
        self._require(ws, ctx, "change:accept-risk", "change.accept_risk", change=cid)
        ch = self._row(ws, cid)
        b = self._sealed_or_refuse(ws, ctx, ch, "change.accept_risk")
        agg = b["sealed_aggregate"]
        if agg == "PASS":
            raise Refused("a PASS needs approval, not risk acceptance")
        if agg == "FAIL" and (self._critical_invariant_fails(ws, ch) or not allow_fail):
            self.audit(ws, ctx, "change.accept_risk", outcome="refused", change=cid, run=ch["run"],
                       detail={"aggregate": agg, "reason": "FAIL is not acceptable under this policy"})
            raise Refused("risk acceptance is forbidden for this FAIL")
        if not isinstance(reason, str) or not reason.strip():
            raise Refused("a reason is required")
        try:
            expires = datetime.fromisoformat(expires_at) if isinstance(expires_at, str) else None
        except ValueError:
            expires = None
        if expires is None:
            raise Refused("expires_at must be an ISO 8601 time with a time zone")
        if expires.tzinfo is None or expires <= datetime.now(timezone.utc):
            raise Refused("expires_at must be a future time with a time zone")
        self._decide(ws, ctx, ch, "risk_acceptance", b, reason=reason, checks=checks, expires=expires)
        return self.get(ws, cid)

    def _critical_invariant_fails(self, ws, ch):
        cand = self.models.read(ws, ch["candidate_revision"])
        crit = [e for e in cand.values() if e["kind"] == "invariant" and e["attrs"]["severity"] == "critical"]
        if not crit:
            return False
        r = logical.answer("invariants", self.models.read(ws, ch["base_revision"]), {**{k: v for k, v in cand.items() if v["kind"] != "invariant"},
                                                                                      **{"invariant:" + e["id"]: e for e in crit}})
        return r["verdict"] == "FAIL"

    def _decide(self, ws, ctx, ch, kind, b, reason=None, checks=None, expires=None, check=None):
        """Write one decision. ``check(c)``, when given, runs first in the same transaction with the change row
        locked, so concurrent lifecycle mutations of one change are serialized and the check sees the latest one."""
        binding = {k: v for k, v in b.items() if k not in ("base_head", "candidate_head")}
        with self.twin.tx(ws) as c:
            old = c.execute("SELECT state FROM twin.change WHERE workspace=%s AND id=%s FOR UPDATE", (ws, uuid.UUID(ch["id"]))).fetchone()[0]
            if check is not None:
                check(c, binding)
            c.execute("INSERT INTO twin.decision(workspace,id,change,kind,binding,actor,role,reason,accepted_checks,expires_at) "
                      "VALUES (%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s::jsonb,%s)",
                      (ws, uuid.uuid4(), uuid.UUID(ch["id"]), kind, canon(binding), ctx["actor"], ctx["role"], reason,
                       json.dumps(checks) if checks is not None else None, expires))
            state = "approved" if kind == "approval" else "risk_accepted" if kind == "risk_acceptance" else "recorded"
            c.execute("UPDATE twin.change SET state=%s WHERE workspace=%s AND id=%s", (state, ws, uuid.UUID(ch["id"])))
            self._transition(c, ws, ch["id"], old, state, base=ch["base_revision"], candidate=ch["candidate_revision"], run=ch["run"])
        self.audit(ws, ctx, "change." + kind, change=ch["id"], revision=ch["candidate_revision"], run=ch["run"],
                   detail={"binding": binding, "reason": reason, "accepted_checks": checks, "expires_at": expires.isoformat() if expires else None})

    def record(self, ws, ctx, cid):
        self._require(ws, ctx, "change:record", "change.record", change=cid)
        ch = self._row(ws, cid)
        refusal = {}

        def fresh(c, binding):
            # Under the change row lock: the latest decision must be a live approval or risk acceptance whose binding
            # is exactly the binding as it stands now.
            last = c.execute("SELECT kind, binding, expires_at FROM twin.decision WHERE workspace=%s AND change=%s "
                             "ORDER BY created_at DESC LIMIT 1", (ws, uuid.UUID(ch["id"]))).fetchone()
            if last is None or last[0] not in ("approval", "risk_acceptance"):
                refusal["state"] = last[0] if last else ch["state"]
            elif last[1] != binding:
                refusal["state"] = "stale"
            elif last[0] == "risk_acceptance" and last[2] is not None and last[2] <= datetime.now(timezone.utc):
                refusal["state"] = "expired"
            if refusal:
                raise Refused("only an approved or risk-accepted change that is not stale can be recorded", 409)

        try:
            # Hold the base and change branch writer locks while checking freshness and writing the decision: neither
            # head can move between the check and the record (AC-1.28).
            with self.models.hold(ws, [ch["base_branch"], ch["branch"]]) as heads:
                b = self.binding(ws, ch)
                if b is None or heads[ch["base_branch"]] != ch["base_revision"] or heads[ch["branch"]] != ch["candidate_revision"]:
                    refusal["state"] = "stale" if b is not None else ch["state"]
                    raise Refused("only an approved or risk-accepted change that is not stale can be recorded", 409)
                self._decide(ws, ctx, ch, "recorded", b, check=fresh)
        except Refused:
            self.audit(ws, ctx, "change.record", outcome="refused", change=cid, run=ch["run"], detail=refusal)
            raise
        return self.get(ws, cid)

    # ---- reads -------------------------------------------------------------------------------
    def get(self, ws, cid):
        """The change with its derived state: ``stale`` when the binding tuple of its last decision no longer holds,
        and a risk acceptance past its expiry no longer counts."""
        ch = self._row(ws, cid)
        with self.twin.tx(ws) as c:
            last = c.execute("SELECT kind, binding, expires_at, actor, reason, accepted_checks FROM twin.decision "
                             "WHERE workspace=%s AND change=%s ORDER BY created_at DESC LIMIT 1", (ws, uuid.UUID(ch["id"]))).fetchone()
        state = ch["state"]
        out = {**ch, "verdict": None, "decision": None}
        now = self.binding(ws, ch)
        if now is not None:
            rep = jobs.report(self.twin, ws, ch["run"])
            out["verdict"] = {"aggregate": rep["aggregate"], "exit_code": rep["exit_code"], "checks": rep["checks"]}
            if state == "validating":
                state = "validated"
        if last is not None:
            kind, binding, expires, actor, reason, checks = last
            out["decision"] = {"kind": kind, "binding": binding, "actor": actor, "reason": reason, "accepted_checks": checks,
                               "expires_at": expires.isoformat() if expires else None}
            current = {k: v for k, v in (now or {}).items() if k not in ("base_head", "candidate_head")}
            moved = now is None or now["base_head"] != ch["base_revision"] or now["candidate_head"] != ch["candidate_revision"]
            if state in ("approved", "risk_accepted") and (moved or current != binding):
                state = "stale"
            elif kind == "risk_acceptance" and expires is not None and expires <= datetime.now(timezone.utc) and state == "risk_accepted":
                state = "expired"
        out["state"] = state
        return out
