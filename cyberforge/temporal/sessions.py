"""Private exercise journals within the project's existing transactional document.

Keep the latest checkpoint and a digest per decision. Restore older checkpoints by
replaying the pinned prefix and verifying every digest before creating a new run.
"""
import json
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .. import access, designer
from ..model.canon import canon, digest
from .flow import Flow, specification
from .kernel import ReplayRefused


class Inputs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Selection(Inputs):
    app: str = Field(min_length=1, max_length=64)
    database: str = Field(min_length=1, max_length=64)
    firewall: str = Field(min_length=1, max_length=64)


class Request(Inputs):
    key: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    revision: str = Field(pattern=r"^[0-9a-f]{64}$")
    reason: str = Field(min_length=1, max_length=500)


class Start(Request):
    seed: int = Field(default=1, ge=0, le=2147483647)
    delay: int = Field(default=1, ge=1, le=3600)
    duration: int = Field(default=10, ge=7, le=3600)
    max_events: int = Field(default=64, ge=1, le=128)
    selection: Selection | None = None


class Decision(Request):
    version: int = Field(ge=0)
    action: Literal["step", "finish", "restore", "cancel", "branch"]
    checkpoint: int | None = Field(default=None, ge=0)


def own(project, collection="flow_runs"):
    actor = access.current.get()
    return [r for r in project.get(collection, [])
            if r["tenant"] == actor.tenant == project.get("tenant", "default")
            and r["project"] == project["id"] and r["participant"] == actor.user]


def find(project, rid, collection="flow_runs"):
    for run in own(project, collection):
        if run["id"] == rid:
            return run
    raise HTTPException(404, "Exercise not found")


def summary(run):
    cp = run["checkpoint"]
    return {**{k: run[k] for k in ("id", "project", "tenant", "participant", "created", "parent", "spec")},
            "title": "PostgreSQL flow interruption", "spec_digest": digest(run["spec"]),
            "version": len(run["journal"]) - 1,
            "state": cp["status"].lower(), "time": cp["log"][-1]["t"],
            "aggregate": "COMPLETE" if cp["status"] == "COMPLETED" else "INCOMPLETE",
            "metrics": cp["overlay"]["metrics"], "coverage": cp.get("coverage"),
            "log_digest": digest({"log": cp["log"], "intervals": cp["intervals"]})}


def view(run):
    cp = run["checkpoint"]
    return {**summary(run), "log": cp["log"], "intervals": cp["intervals"],
            "decisions": run["journal"], "pending": cp["queue"],
            "services": {a: cp["intervals"][idx][3] for a, idx in cp["current"]}}


def reconstruct(run, index):
    kernel = Flow.open(run["spec"])
    for i, decision in enumerate(run["journal"][:index + 1]):
        if i:
            kernel.decide(decision["action"])
        if digest(json.loads(kernel.checkpoint())) != decision["digest"]:
            raise ReplayRefused("Checkpoint replay diverged at decision " + str(i))
    return kernel


def verify(run):
    kernel = reconstruct(run, len(run["journal"]) - 1)
    if json.loads(kernel.checkpoint()) != run["checkpoint"]:
        raise ReplayRefused("Stored state differs from replay")
    return {"identical": True, "log_digest": summary(run)["log_digest"], "events": kernel.seq}


def compare(left, right):
    if left["spec"] != right["spec"]:
        raise ReplayRefused("Compare runs with identical inventory, flow, seed and scenario settings")
    a, b = left["checkpoint"]["log"], right["checkpoint"]["log"]
    shared = 0
    for x, y in zip(a, b):
        if x != y:
            break
        shared += 1
    return {"shared_events": shared, "identical": summary(left)["log_digest"] == summary(right)["log_digest"],
            "runs": [{**summary(r), "first_difference": log[shared] if len(log) > shared else None}
                     for r, log in ((left, a), (right, b))]}


def create(project, spec, parent=None, journal=None):
    rows = project.setdefault("flow_runs", [])
    if len(rows) >= 128:
        raise HTTPException(409, "Project exercise limit reached (128 flow runs)")
    actor = access.current.get()
    if actor.tenant != project.get("tenant", "default"):
        raise HTTPException(404, "Project not found")
    run = {"id": uuid4().hex, "tenant": actor.tenant, "participant": actor.user,
           "project": project["id"], "spec": spec, "created": datetime.now(timezone.utc).isoformat(),
           "parent": parent, "journal": journal or [], "requests": {}}
    rows.append(run)
    return run


class Duplicate(Exception):
    """Roll back without appending another project or operator audit entry."""


def apply(project, request, rid=None):
    current = find(project, rid) if rid else None
    fingerprint = digest([rid, request.model_dump()])
    for run in own(project):
        previous = run["requests"].get(request.key)
        if previous is not None:
            if previous != fingerprint:
                raise ReplayRefused("Request key already used for a different decision")
            raise Duplicate(view(run))
    if request.revision != designer.revision(project):
        raise ReplayRefused("Inventory changed. Reload the project and start a new exercise.")
    if current is None:
        spec = specification(project, request.revision, request.seed, request.delay, request.duration,
                             request.max_events, request.selection.model_dump() if request.selection else None)
        kernel = Flow.open(spec)
        run = create(project, spec)
        action = "schedule"
    else:
        if current["spec"]["revision"] != request.revision:
            raise ReplayRefused("Historical inventory. Start a new exercise.")
        if request.version != len(current["journal"]) - 1:
            raise ReplayRefused("Decision already superseded. Reopen this run.")
        action = request.action
        if action == "branch":
            idx = request.checkpoint
            if idx is None or idx > request.version:
                raise ReplayRefused("Select a saved checkpoint")
            kernel = reconstruct(current, idx)
            if kernel.status != "RUNNING":
                raise ReplayRefused("Select an active checkpoint before the terminal event")
            parent = {"id": rid, "checkpoint": idx, "reason": request.reason}
            run = create(project, current["spec"], parent, current["journal"][:idx + 1])
        else:
            if request.checkpoint is not None:
                raise ReplayRefused("Only branches accept a checkpoint")
            if current["checkpoint"]["status"] != "RUNNING":
                raise ReplayRefused("Closed attempt. Branch from an active checkpoint.")
            if digest(current["checkpoint"]) != current["journal"][-1]["digest"]:
                raise ReplayRefused("Invalid checkpoint")
            kernel = Flow.open(current["spec"], canon(current["checkpoint"]))
            kernel.decide(action)
            run = current
    run["checkpoint"] = json.loads(kernel.checkpoint())
    if action != "branch":
        run["journal"].append({"action": action, "reason": request.reason, "t": kernel.log[-1]["t"],
                               "through": kernel.seq, "state": kernel.status.lower(),
                               "digest": digest(run["checkpoint"])})
    run["requests"][request.key] = fingerprint
    return view(run)


def guarded(fn):
    try:
        return fn()
    except Duplicate as exc:
        return exc.args[0]
    except ReplayRefused as exc:
        raise HTTPException(409, str(exc)) from exc
