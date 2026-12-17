"""API v2: changes on the versioned model (Increment 1 slice 6). Mounted at /api/v2 behind the same authentication
as /api. Needs PostgreSQL (``CYBERFORGE_DATABASE_URL``); without it every route answers 503.

Workspaces are tenant-scoped: a workspace of another tenant is indistinguishable from a missing one (404). The
caller needs a grant on the workspace (none answers 404); the caller's role, capped at viewer by a viewer grant, maps
to change permissions (``changes.ROLE_PERMISSIONS``). Read-only callers are refused there, not by the shared
dependency, so every denied change action is audited. Every response carries the server's
``X-Request-ID`` (set by ``httpguard``); the same ID is in the audit rows the request wrote.
"""
import os
import threading
import uuid

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import access, changes, report, settings
from .core import valid_id
from .model import entities as E
from .model import store as model_store
from .twin import authz
from .twin import store as twin_store
from .validation import jobs
from .validation.runner import ProfileNotRunnable

router = APIRouter(prefix="/api/v2")
_lock = threading.Lock()
_service = {}


def service():
    with _lock:
        if "changes" not in _service:
            if settings.production() and not all(os.getenv(k) for k in
                    ("CYBERFORGE_MODEL_APP_PASSWORD", "CYBERFORGE_TWIN_APP_PASSWORD")):
                raise HTTPException(503, "Versioned model runtime credentials are not configured")
            owner, model_app, _ = model_store.default_dsns()
            _, twin_app, _ = twin_store.default_dsns()
            if not owner:
                raise HTTPException(503, "The versioned model needs PostgreSQL (CYBERFORGE_DATABASE_URL)")
            # The project schema alone does not provision v2. Avoid opening retrying pools on
            # installations without the separate versioned schemas and restricted runtime roles.
            import psycopg
            try:
                for dsn, query in ((model_app, "SELECT id FROM model.workspace LIMIT 0"),
                                   (twin_app, "SELECT id FROM twin.workspace LIMIT 0")):
                    with psycopg.connect(dsn, connect_timeout=5) as conn:
                        conn.execute(query)
            except psycopg.Error:
                raise HTTPException(503, "Versioned model storage unavailable. Check schemas and runtime roles.") from None
            _service["changes"] = changes.Changes(model_store.ModelStore(model_app), twin_store.Twin(twin_app))
        return _service["changes"]


def reset():
    """Close the pools (tests and shutdown)."""
    with _lock:
        svc = _service.pop("changes", None)
    if svc:
        svc.models.close(); svc.twin.close()


class Profile(BaseModel):
    id: str = "service-change"
    version: int = 1


class Propose(BaseModel):
    ops: list = Field(min_length=1)
    base_branch: str = "main"
    profile: Profile = Profile()


class Validate(BaseModel):
    allow_incomplete: bool = False
    budget: int | None = Field(default=None, ge=0)
    sync: bool = False


class AcceptRisk(BaseModel):
    checks: list[str] = Field(min_length=1)
    reason: str = Field(min_length=1, max_length=2000)
    expires_at: str


def context(request: Request, ws: str):
    p = access.current.get()
    if p is None:
        raise HTTPException(401, "Unauthorized")
    if not valid_id(ws):
        raise HTTPException(404, "Workspace not found")
    svc = service()
    with svc.twin.tx(ws) as c:
        row = c.execute("SELECT tenant FROM twin.workspace WHERE id=%s AND NOT deleted", (ws,)).fetchone()
    # Track O-1: tenant data never crosses tenants, not even for a legacy global administrator; a workspace of
    # another tenant answers exactly like a missing one, whatever grant rows exist.
    if row is None or row[0] != p.tenant:
        raise HTTPException(404, "Workspace not found")
    # C13: the caller needs a grant on this workspace; without one (never granted, revoked, workspace deleted) the
    # workspace is indistinguishable from a missing one. A viewer grant caps the caller's role at viewer.
    grant = authz.role_of(svc.twin, p.user, ws)
    if grant is None:
        raise HTTPException(404, "Workspace not found")
    role = "viewer" if grant == "viewer" else p.role
    rid = getattr(request.state, "request_id", None) or uuid.uuid4().hex
    return svc, {"actor": p.user, "tenant": row[0], "role": role, "request_id": rid}


def respond(request, body, status=200):
    return JSONResponse(body, status_code=status)


def guarded(fn):
    try:
        return fn()
    except changes.Denied as e:
        raise HTTPException(403, "Missing permission " + str(e))
    except changes.Refused as e:
        raise HTTPException(e.status, str(e))
    except ProfileNotRunnable as e:
        raise HTTPException(422, {"error": "profile-not-runnable", "missing": e.missing})
    except E.ValidationFailed as e:
        raise HTTPException(422, {"error": "invalid-change-set", "errors": e.errors[:50]})
    except model_store.HeadMoved:
        raise HTTPException(409, "The branch head moved")
    except report.NotSealed as e:
        raise HTTPException(409, str(e))
    except (KeyError, model_store.NotFound, twin_store.NotFound):
        raise HTTPException(404, "Not found")


@router.post("/workspaces/{ws}/changes")
def propose(ws: str, body: Propose, request: Request):
    svc, ctx = context(request, ws)
    out = guarded(lambda: svc.propose(ws, ctx, body.ops, base_branch=body.base_branch, profile=(body.profile.id, body.profile.version)))
    return respond(request, out, 201)


@router.get("/workspaces/{ws}/changes/{cid}")
def get_change(ws: str, cid: str, request: Request):
    svc, ctx = context(request, ws)
    return respond(request, guarded(lambda: svc.get(ws, cid)))


@router.post("/workspaces/{ws}/changes/{cid}/validate")
def validate(ws: str, cid: str, body: Validate, request: Request):
    svc, ctx = context(request, ws)
    return respond(request, guarded(lambda: svc.validate(ws, ctx, cid, allow_incomplete=body.allow_incomplete, budget=body.budget, drain=body.sync)))


@router.post("/workspaces/{ws}/changes/{cid}/approve")
def approve(ws: str, cid: str, request: Request):
    svc, ctx = context(request, ws)
    return respond(request, guarded(lambda: svc.approve(ws, ctx, cid)))


@router.post("/workspaces/{ws}/changes/{cid}/accept-risk")
def accept_risk(ws: str, cid: str, body: AcceptRisk, request: Request):
    svc, ctx = context(request, ws)
    return respond(request, guarded(lambda: svc.accept_risk(ws, ctx, cid, checks=body.checks, reason=body.reason, expires_at=body.expires_at)))


@router.post("/workspaces/{ws}/changes/{cid}/record")
def record(ws: str, cid: str, request: Request):
    svc, ctx = context(request, ws)
    return respond(request, guarded(lambda: svc.record(ws, ctx, cid)))


@router.get("/workspaces/{ws}/changes/{cid}/report")
def change_report(ws: str, cid: str, request: Request):
    svc, ctx = context(request, ws)
    return respond(request, guarded(lambda: report.build(svc, ws, cid)))


@router.post("/workspaces/{ws}/runs/{run}/reproduce")
def reproduce(ws: str, run: str, request: Request):
    svc, ctx = context(request, ws)
    try:
        run = str(uuid.UUID(run))
    except ValueError:
        raise HTTPException(404, "Not found")

    def go():
        svc._require(ws, ctx, "change:validate", "run.reproduce")
        out = report.reproduce(svc.twin, svc.models, ws, ctx["actor"], run, registry=svc.registry)
        svc.audit(ws, ctx, "run.reproduce", run=out["reproduction"], detail={"of": run, "identical": out["identical"]})
        return out
    return respond(request, guarded(go))


@router.get("/workspaces/{ws}/runs/{run}")
def run_report(ws: str, run: str, request: Request):
    svc, ctx = context(request, ws)
    try:
        run = str(uuid.UUID(run))
    except ValueError:
        raise HTTPException(404, "Not found")
    return respond(request, guarded(lambda: jobs.report(svc.twin, ws, run)))


@router.get("/workspaces/{ws}/revisions/{rid}/export")
def export_revision(ws: str, rid: str, request: Request):
    """The revision with per-attribute-group provenance (AC-1.24). Any workspace grant may read; every export is audited."""
    svc, ctx = context(request, ws)

    def go():
        out = svc.models.export(ws, rid)
        svc.audit(ws, ctx, "model.export", revision=out["revision"], detail={"manifest_id": out["manifest_id"], "entities": len(out["entities"])})
        return out
    return respond(request, guarded(go))


@router.get("/workspaces/{ws}/diff")
def diff_revisions(ws: str, request: Request, base: str = Query(max_length=64), candidate: str = Query(max_length=64)):
    """Entity and attribute-group diff between two revisions, with the provenance of each changed group (AC-1.24)."""
    svc, ctx = context(request, ws)
    return respond(request, guarded(lambda: svc.models.diff(ws, base, candidate, groups=True)))


@router.get("/workspaces/{ws}/revisions/{rid}/exposure")
def exposure(ws: str, rid: str, request: Request, fixed_version: str = Query(min_length=1, max_length=200),
             order: str | None = Query(default=None, max_length=4000), asset: list[str] | None = Query(default=None, max_length=500)):
    """Exposure on the *active* software version of each asset at a revision (AC-1.52): installed is not running."""
    svc, ctx = context(request, ws)
    from .model import inventory
    versions = [v for v in order.split(",") if v] if order else None
    return respond(request, guarded(lambda: inventory.exposure_report(svc.models.read(ws, rid), fixed_version, versions, set(asset) if asset else None)))
