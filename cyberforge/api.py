import base64
import binascii
import hashlib
import hmac
import json
import re
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from uuid import uuid4
from dataclasses import replace
from fastapi import FastAPI, Depends, Header, HTTPException, Request, Query
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from typing import Literal
from . import sbom, core, store, labs, intelligence, scenarios, access, correlation, training, evidence as triage, mentor, settings, incidents, designer, authoring, collaboration, resilience, investigation, learning, iac, regression, controls, organization, lab_sdk, telemetry, provisioning, webhooks, ai_providers, envelope, retired
from .httpguard import HTTPGuard
from .temporal import sessions as flows
from . import case_coach, estate_practice, operator_cases
from contextlib import asynccontextmanager
from starlette.concurrency import run_in_threadpool

@asynccontextmanager
async def lifespan(app):
    settings.validate()
    try:
        await run_in_threadpool(store.start_api)
        telemetry.configure()
        try: yield
        finally:
            await run_in_threadpool(telemetry.shutdown)
            await run_in_threadpool(api_v2.reset)
    finally:
        await run_in_threadpool(store.close_pools)

app = FastAPI(title="CyberForge", version="1.0.0-rc.1", lifespan=lifespan,
              docs_url=None if settings.production() else "/docs",
              redoc_url=None if settings.production() else "/redoc",
              openapi_url=None if settings.production() else "/openapi.json")
app.add_middleware(HTTPGuard)
app.add_exception_handler(provisioning.SCIMError,provisioning.error_handler)
app.include_router(provisioning.router)
ROOT = Path(__file__).parent / "static"
# Reuse the public, standalone drills without serving the rest of the site.
TRAINING = ROOT.parents[1] / "website"
TRAINING_ASSETS = frozenset({
    "labs.html", "labs.js", "local-formats.js", "labs.css", "operations.js",
    "chaos.html", "chaos.css", "chaos.js", "demo.html", "demo.css", "demo.js",
    "practice.js", "scenarios.js", "assessment.js", "assessments.js", "site.css", "mark.svg",
    "fonts/inter.woff2", "fonts/space-grotesk.woff2", "fonts/inter-OFL.txt", "fonts/space-grotesk-OFL.txt",
})

@app.get("/static/training/{asset:path}", include_in_schema=False)
def training_asset(asset: str):
    if asset not in TRAINING_ASSETS:
        raise HTTPException(404, "Training asset not found")
    return FileResponse(TRAINING / asset)

app.mount("/static", StaticFiles(directory=ROOT), name="static")

@app.middleware("http")
async def retired_features(request: Request, call_next):
    """ADR-0013 removals: deprecation headers in release N, 410 Gone with the export link in release N+1."""
    hit=retired.match(request.method,request.url.path)
    if hit is None: return await call_next(request)
    feature,pid=hit
    if retired.FEATURES[feature]["stage"]=="gone":
        status,headers,body=retired.gone(feature,pid)
        return Response(body,status_code=status,headers=headers,media_type="application/json")
    response=await call_next(request)
    response.headers.update(retired.deprecation_headers(feature,pid))
    return response

@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if settings.production(): response.headers["Strict-Transport-Security"] = "max-age=31536000"
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        config=settings.browser_oidc()
        extra=" "+config["origin"] if config else ""
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'"+extra+"; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    return response

@app.get("/metrics",include_in_schema=False)
def metrics(authorization:str=Header(default="")):
    secret=os.getenv("CYBERFORGE_METRICS_TOKEN","")
    if not secret: raise HTTPException(404,"Metrics disabled")
    if not hmac.compare_digest(authorization.encode(),("Bearer "+secret).encode()): raise HTTPException(401,"Unauthorized")
    return Response(telemetry.metrics(),media_type="text/plain; version=0.0.4; charset=utf-8")

@app.get("/auth/config")
def browser_auth_config():
    return settings.browser_oidc() or {"enabled":False}

async def auth(request: Request, authorization: str = Header(default="")):
    try: principal=await run_in_threadpool(access.authenticate,authorization)
    except (ValueError,TypeError,KeyError): raise HTTPException(503,"Invalid operator authentication configuration")
    if principal is None: raise HTTPException(401,"Unauthorized")
    if not await run_in_threadpool(provisioning.allowed,principal.tenant,principal.user): raise HTTPException(403,"Identity is not provisioned or active")
    if settings.production():
        if not await run_in_threadpool(store.allow_request,principal.tenant,principal.user,request.method):
            raise HTTPException(429,"Rate limit exceeded",headers={"Retry-After":"60"})
    # /api/v2 refuses read-only callers per action in changes.Changes, where each denial is audited (AC-1.27).
    if principal.role=="viewer" and request.method not in ("GET","HEAD","OPTIONS") and not request.url.path.startswith("/api/v2/"):
        raise HTTPException(403,"Viewer is read-only")
    pid=request.path_params.get("pid")
    if pid:
        try: project_access=await run_in_threadpool(store.project_access,pid)
        except KeyError: raise HTTPException(404,"Project not found")
        role=organization.role(principal,project_access)
        if role is None: raise HTTPException(404,"Project not found")
        if role=="viewer" and request.method not in ("GET","HEAD","OPTIONS"): raise HTTPException(403,"Project is read-only")
        principal=replace(principal,role=role)
    token=access.current.set(principal)
    op=access.operation.set(request.method+" "+request.scope["route"].path)
    try: yield principal
    finally:
        access.operation.reset(op)
        access.current.reset(token)

def now(): return datetime.now(timezone.utc).isoformat()
def uid(): return uuid4().hex

def get(pid):
    try:
        p=store.get(pid)
        principal=access.current.get()
        if principal and organization.role(principal,p) is None: raise HTTPException(404,"Project not found")
        return p
    except KeyError: raise HTTPException(404, "Project not found")

def mutate(pid, fn):
    def audited(p):
        principal=access.current.get()
        if principal and organization.role(principal,p) not in ("admin","editor"): raise HTTPException(403,"Project write access revoked")
        result=fn(p)
        op=access.operation.get()
        if principal and op and not op.startswith("GET "):
            events=p.setdefault("audit",[])
            events.append({"at":now(),"actor":principal.user,"operation":op})
            del events[:-2000]
        return result
    try: return store.change(pid, audited, audit_actor=access.current.get(), audit_operation=access.operation.get())
    except KeyError: raise HTTPException(404, "Project not found")
    except ValueError as e: raise HTTPException(422, str(e))

class Project(BaseModel):
    name: str = Field(min_length=1,max_length=100)

class Import(BaseModel):
    text: str = Field(max_length=2_000_000)
    commit: bool = False
    revision: str = Field(default="",max_length=64)

class Advisory(BaseModel):
    id: str = Field(min_length=1,max_length=100)
    component: Literal["os","firmware","software"]
    product: str = Field(min_length=1,max_length=100)
    affected_version: str = Field(min_length=1,max_length=100)
    fixed_version: str = Field(default="",max_length=100)
    severity: float = Field(ge=0,le=10)
    known_exploited: bool = False
    source: str = Field(min_length=1,max_length=500)
    fixed_patch: str = Field(default="",max_length=64)
    fixed_build: str = Field(default="",max_length=64,pattern=r"^([0-9]+(\.[0-9]+){1,5})?$")
    @field_validator("affected_version")
    @classmethod
    def exact_version(cls,v):
        # Versions are compared as exact text until ecosystem-aware ranges arrive in Increment 3 (ADR-0010).
        if core.looks_like_range(v): raise ValueError("Version ranges such as <2.0 are not supported yet; list each affected version exactly")
        return v

class Advisories(BaseModel):
    items: list[Advisory] = Field(max_length=1000)

class Simulation(BaseModel):
    snapshot_id: str
    failed: list[str] = Field(min_length=1,max_length=100)

class LabStart(BaseModel):
    template: str
    snapshot_id: str | None = None
    target: str | None = None

class CVELookup(BaseModel):
    cve: str = Field(max_length=32)

class PackageLookup(BaseModel):
    ecosystem: str = Field(max_length=32)
    name: str = Field(max_length=200)
    version: str = Field(max_length=100)

class Correlate(BaseModel):
    consent_public_lookup: bool = False

class TrainingStart(BaseModel):
    template: str = Field(max_length=100)

class MissionDecision(BaseModel):
    step: int = Field(ge=0,le=30)
    choice: str = Field(max_length=100)

class RecoveryChange(BaseModel):
    failed: list[str] = Field(max_length=12)

class Behavior(BaseModel):
    events: list[dict] = Field(max_length=1000)

class MentorQuestion(BaseModel):
    question: str = Field(min_length=1,max_length=4000)
    provider: str = Field(default="legacy",max_length=40)
    consent: bool = False

class IncidentStart(BaseModel):
    template: str = Field(max_length=100)
    team: bool = False
    snapshot_id: str | None = Field(default=None,max_length=64)
    target: str | None = Field(default=None,max_length=64)

class ScenarioGenerate(BaseModel):
    topic: str = Field(min_length=3,max_length=200)
    sector: Literal["enterprise","industrial","financial","critical-infrastructure"]
    consent: bool = False
    provider: str = Field(default="legacy",max_length=40)

class ScenarioPublish(BaseModel):
    draft: authoring.ScenarioText
    reviewed: bool = False

class MemberChange(BaseModel):
    user: str = Field(min_length=1,max_length=200)
    role: Literal["commander","analyst","containment","recovery","observer"] | None = None

class AlternateGroup(BaseModel):
    dependent: str = Field(max_length=64)
    alternatives: list[str] = Field(min_length=2,max_length=10)
class ArchitectureComparison(BaseModel):
    baseline: str = Field(max_length=64)
    candidate: str = Field(max_length=64)
    failed: list[str] = Field(min_length=1,max_length=20)
    alternates: list[AlternateGroup] = Field(default_factory=list,max_length=20)
class EvidenceImport(BaseModel):
    records: list[investigation.ImportedEvent] = Field(min_length=1,max_length=250)
    authorized: bool = False

class InvestigationNote(BaseModel):
    event_ids: list[str] = Field(min_length=1,max_length=20)
    conclusion: str = Field(min_length=1,max_length=2000)
class LearningAssignment(BaseModel):
    user: str = Field(min_length=1,max_length=200)
    path: str = Field(max_length=64)
class IaCImport(BaseModel):
    format: Literal["kubernetes","helm","compose","terraform","ansible"]
    text: str=Field(min_length=1,max_length=1000000)
    commit: bool=False
    revision: str=Field(default="",max_length=64)
class RegressionPlan(BaseModel):
    baseline: str=Field(max_length=64)
    candidate: str=Field(max_length=64)
    failures: list[str]=Field(min_length=1,max_length=30)
    max_drop: int=Field(default=0,ge=0,le=100)
    min_availability: int=Field(default=0,ge=0,le=100)
    interval_minutes: int=Field(default=60,ge=15,le=10080)
class ScheduleState(BaseModel):
    enabled: bool
class ControlEvidence(BaseModel):
    status: Literal["unknown","gap","reviewed"]
    evidence: str=Field(default="",max_length=2000)
class SDKPublish(BaseModel):
    text: str=Field(min_length=1,max_length=100000)
    reviewed: bool=False
class ProjectPolicy(BaseModel):
    restricted: bool=False
    members: dict[str,Literal["viewer","editor"]]=Field(default_factory=dict,max_length=100)
    retention_days: int=Field(default=0,ge=0,le=3650)
    webhook_enabled: bool=False
class RecoveryCheckpoint(BaseModel):
    label: str=Field(min_length=1,max_length=80)
class IncidentDecision(BaseModel):
    reason: str = Field(default="", max_length=500)
    revision: int = Field(ge=0,le=12)
    action: str = Field(max_length=40)

class DesignAsset(BaseModel):
    asset_id: str = Field(max_length=64)
    type: str = Field(max_length=32)
    hostname: str = Field(min_length=1,max_length=255)
    zone: str = Field(min_length=1,max_length=255)
    criticality: int = Field(ge=1,le=5)
    os: str = Field(default="",max_length=1024)
    os_version: str = Field(default="",max_length=1024)
    vendor: str = Field(default="",max_length=1024)
    model: str = Field(default="",max_length=1024)
    firmware_version: str = Field(default="",max_length=1024)
    environment: str = Field(default="",max_length=32)
    site: str = Field(default="",max_length=200)
    owner: str = Field(default="",max_length=200)
    ip_address: str = Field(default="",max_length=400)
    vlan: str = Field(default="",max_length=16)
    software: str = Field(default="",max_length=200)
    software_version: str = Field(default="",max_length=200)
    attributes: dict = Field(default_factory=dict,max_length=40)

class DesignRelation(BaseModel):
    source_id: str = Field(max_length=64)
    target_id: str = Field(max_length=64)
    relation_type: Literal["depends_on","runs_on","attached_to","connects_to","hosts"]
    group: str = Field(default="",max_length=64)

class Position(BaseModel):
    x: int = Field(ge=0,le=10000)
    y: int = Field(ge=0,le=10000)

class Controls(BaseModel):
    mfa: Literal["yes","no","unknown"] = "unknown"
    backup: Literal["yes","no","unknown"] = "unknown"
    monitoring: Literal["yes","no","unknown"] = "unknown"
    segmentation: Literal["yes","no","unknown"] = "unknown"

class Design(BaseModel):
    revision: str = Field(max_length=64)
    assets: list[DesignAsset] = Field(max_length=1000)
    relationships: list[DesignRelation] = Field(max_length=5000)
    layout: dict[str,Position] = Field(default_factory=dict,max_length=1000)
    controls: dict[str,Controls] = Field(default_factory=dict,max_length=1000)
    cascade_components: bool = False  # also remove software components of assets deleted in this save

class Answer(BaseModel):
    choice: int = Field(ge=0,le=2)

class Evidence(BaseModel):
    kind: Literal["file","email"]
    content_base64: str = Field(max_length=340000)

@app.get("/")
def index(): return FileResponse(ROOT / "index.html")

@app.get("/health")
def health(): return {"status":"ok"}

@app.get("/ready")
def readiness():
    try: store.ready()
    except Exception: raise HTTPException(503,"Database unavailable")
    return {"status":"ready"}

from fastapi import APIRouter
api=APIRouter(prefix="/api", dependencies=[Depends(auth)])

@api.get("/projects")
def projects():
    p=access.current.get()
    return [{"id":r["id"],"name":r["name"]} for r in store.list_projects(None if p.global_admin else p.tenant) if organization.role(p,r) is not None]

@api.post("/projects", status_code=201)
def create(p: Project):
    actor=access.current.get()
    try: return store.create(uid(),p.name,tenant=actor.tenant,actor=actor.user)
    except ValueError as e: raise HTTPException(422,str(e))

@api.get("/projects/{pid}")
def project(pid: str):
    p=get(pid)
    private = {"snapshots", "audit", "incidents", "flow_runs", "operator_runs", "authored_scenarios", "learning_assignments",
               "project_acl", "control_evidence", "regression_plans", "sdk_labs", "webhook_outbox",
               "webhook_enabled", "webhook_overflow"}
    return {k: v for k, v in p.items() if k not in private} | {
        "my_cases": [operator_cases.summary(r) for r in operator_cases.own(p)],
        "my_flows": [flows.summary(r) for r in flows.own(p)],
        "snapshots": [{"id": k, "created": v["created"], "digest": snapshot_digest(v)}
                      for k, v in p["snapshots"].items()],
        "findings": correlation.findings(p), "revision": designer.revision(p), "model_digest": model_digest(p),
    }

@api.post("/projects/{pid}/assets/import")
def import_assets(pid:str, body:Import):
    def action(p):
        check_revision(p,body,required=False)
        info={}
        rows, errors=core.assets_csv(body.text,info)
        assets={a["asset_id"]:a for a in p["assets"]}
        updates=sum(1 for a in rows if a["asset_id"] in assets)
        prospective=dict(assets)
        if not errors:
            # Existing assets are updated column by column, so older or partial files never erase other data.
            try: prospective.update({a["asset_id"]:core.merge_asset(assets[a["asset_id"]],a,info) if a["asset_id"] in assets else a for a in rows})
            except ValueError as e: errors.append({"row":None,"error":str(e)})
            if len(prospective)>10000: errors.append({"row":None,"error":"Project asset limit (10,000 assets)"})
        if not errors:
            # The prospective model is validated as a whole, so a row that is valid on its own cannot break
            # a relationship that already exists (audit D1). Nothing is written when it fails.
            errors.extend(entity_errors(core.model_errors(list(prospective.values()),p["relationships"]),info.get("lines",{})))
        committed=body.commit and not errors
        if committed: p["assets"]=list(prospective.values())
        return {"rows":len(rows),"updates":updates,"ignored_columns":info.get("ignored",[]),"errors":errors,"committed":committed,"preview":rows[:20],"revision":designer.revision(p)}
    return mutate(pid,action)

def entity_errors(errors,lines):
    """Model errors as import errors: the row of the imported asset they concern, when there is one."""
    out=[]
    for e in errors:
        ids=e["entity"].split(" → ")
        row=next((lines[i] for i in reversed(ids) if i in lines),None)
        label=e["entity"]+(" ("+e["relation_type"]+")" if e.get("relation_type") else "")
        out.append({"row":row,**e,"error":label+": "+e["error"]})
    return sorted(out,key=lambda x:(x["row"] is None,x["row"] or 0))

def check_revision(p,body,required):
    """Optimistic concurrency for imports: a commit names the model revision it was prepared against."""
    if not body.commit: return
    if not body.revision:
        if required: raise HTTPException(409,"Model revision required; preview the import again and commit with its revision")
        return
    if body.revision!=designer.revision(p): raise HTTPException(409,"Model changed since the preview; preview the import again")

@api.post("/projects/{pid}/relationships/import")
def import_relations(pid:str, body:Import):
    def action(p):
        # The relationship file replaces every relationship, so a commit must name the revision it replaces (audit, stale import).
        check_revision(p,body,required=True)
        rows, errors=core.relations_csv(body.text,p["assets"])
        if not errors: errors.extend(entity_errors(core.model_errors(p["assets"],rows),{}))
        committed=body.commit and not errors
        if committed: p["relationships"]=rows
        return {"rows":len(rows),"errors":errors,"committed":committed,"preview":rows[:20],"revision":designer.revision(p)}
    return mutate(pid,action)

@api.put("/projects/{pid}/advisories")
def advisories(pid:str, body:Advisories):
    def action(p):
        # One CVE often affects several products or versions, so an ID may repeat with a different product or version.
        if len({(a.id,a.component,a.product.casefold(),a.affected_version) for a in body.items}) != len(body.items): raise ValueError("Duplicate advisory: same ID, product and version")
        p["advisories"]=[x.model_dump() for x in body.items]
        return core.findings(p["assets"],p["advisories"])
    return mutate(pid,action)

def model_digest(p): return designer.digest(p)
def snapshot_digest(snap): return snap.get("digest") or designer.digest(snap)

def save_snapshot(p):
    if len(p["snapshots"])>=25: raise ValueError("Snapshot limit reached")
    key=uid()
    p["snapshots"][key]={"created":now(),"assets":p["assets"],"relationships":p["relationships"],"controls":p.get("controls",{})}
    p["snapshots"][key]["digest"]=designer.digest(p["snapshots"][key])
    return {"id":key,"digest":p["snapshots"][key]["digest"]}

@api.post("/projects/{pid}/snapshots")
def snapshot(pid:str):
    return mutate(pid,save_snapshot)

@api.post("/projects/{pid}/examples/{example_id}")
def load_example(pid:str, example_id:str):
    """Load only bundled examples. Commit the entire model and its first snapshot together."""
    directory = ROOT / "samples"
    catalog = json.loads((directory / "catalog.json").read_text())
    entry = next((e for e in catalog["examples"] if e["id"] == example_id), None)
    if entry is None:
        raise HTTPException(404, "Unknown example")
    sample = json.loads((directory / entry["file"]).read_text())
    today = datetime.now(timezone.utc).date()
    text = re.sub(r"\{\{days_ago:(\d+)\}\}", lambda m: (today - timedelta(days=int(m[1]))).isoformat(),
                  sample["assets_csv"])
    assets, errors = core.assets_csv(text)
    links, link_errors = core.relations_csv(sample["relationships_csv"], assets)
    components, component_errors = correlation.parse_components(sample["components_csv"], assets)
    if errors or link_errors or component_errors or core.model_errors(assets, links):
        raise HTTPException(422, "Example failed validation. No changes were saved.")
    items = Advisories(items=sample["advisories"]).items

    def action(p):
        if any(p.get(k) for k in ("assets", "relationships", "components", "advisories", "snapshots")):
            raise HTTPException(409, "Existing model or advisories. Load the example into a new project.")
        p.update(assets=assets, relationships=links, components=components,
                 advisories=[a.model_dump() for a in items])
        return save_snapshot(p)
    return mutate(pid,action)

def snapshot_model(snap):
    """The topology a historical result was computed on, so views never join it with the current model (A12)."""
    return {"assets":[{k:a.get(k) for k in ("asset_id","hostname","type","zone","criticality")} for a in snap["assets"]],"relationships":snap["relationships"]}

def simulation_view(p,result):
    snap=p["snapshots"].get(result["snapshot_id"])
    out=dict(result)
    if snap is None:
        out["model"]=None
        out["model_status"]="snapshot_deleted"
    else:
        out["model"]=snapshot_model(snap)
        digest=snapshot_digest(snap)
        recorded=result.get("snapshot_digest")
        out["snapshot_digest"]=recorded or digest
        out["model_status"]="current" if digest==model_digest(p) else "historical"
        if recorded and recorded!=digest: out["model_status"]="snapshot_mismatch"
    out.setdefault("envelope",envelope.legacy("simulation",inputs={"snapshot_id":result["snapshot_id"],"snapshot_digest":out.get("snapshot_digest")},assumptions=result.get("assumptions",[])))
    return out

@api.post("/projects/{pid}/simulations")
def simulate(pid:str, body:Simulation):
    def action(p):
        snap=p["snapshots"].get(body.snapshot_id)
        if snap is None: raise ValueError("Unknown snapshot")
        if len(p["simulations"])>=100: raise ValueError("Simulation limit reached")
        result=core.impact(snap["assets"],snap["relationships"],body.failed)
        digest=snapshot_digest(snap)
        result.update(id=uid(),snapshot_id=body.snapshot_id,snapshot_digest=digest,created=now())
        result["envelope"]=envelope.legacy("simulation",inputs={"snapshot_id":body.snapshot_id,"snapshot_digest":digest,"failed":result["failed"]},assumptions=result["assumptions"])
        p["simulations"].append(result)
        return simulation_view(p,result)
    return mutate(pid,action)

@api.get("/projects/{pid}/simulations")
def simulation_list(pid:str):
    p=get(pid)
    return [{"id":r["id"],"created":r["created"],"snapshot_id":r["snapshot_id"],"failed":r["failed"],"affected":len(r["affected"])} for r in reversed(p["simulations"])]

@api.get("/projects/{pid}/simulations/{sid}")
def simulation_read(pid:str,sid:str):
    p=get(pid)
    r=next((x for x in p["simulations"] if x.get("id")==sid),None)
    if r is None: raise HTTPException(404,"Simulation not found")
    return simulation_view(p,r)

@api.get("/lab-templates")
def templates(): return labs.public_templates()

def locate(p, rid):
    for run in p["labs"]:
        if run["id"]==rid: return run
    raise ValueError("Unknown lab run")

@api.post("/projects/{pid}/labs")
def start(pid:str, body:LabStart):
    if body.template not in labs.TEMPLATES: raise HTTPException(422,"Unknown template")
    if bool(body.snapshot_id) != bool(body.target): raise HTTPException(422,"Provide both snapshot and target")
    # Reserve ID before external creation; uncertain jobs can expire by active deadline/TTL.
    def reserve(p):
        if len(p["labs"])>=100 or sum(r["state"] in ("requested","ready","provisioning","stopping") for r in p["labs"])>=3: raise ValueError("Lab quota reached")
        run={"id":uid(),"template":body.template,"created":now(),"state":"requested"}
        if body.snapshot_id:
            snap=p["snapshots"].get(body.snapshot_id)
            if snap is None: raise ValueError("Unknown snapshot")
            run["scenario"]=scenarios.build(snap,body.template,body.target)
            run["snapshot_id"]=body.snapshot_id
        p["labs"].append(run)
        return run
    run=mutate(pid,reserve)
    if labs.controller_mode(): return run
    try: result=labs.start(run["id"])
    except Exception:
        result={"state":"failed","error":"Lab provisioning failed; inspect operator logs"}
    def finish(p):
        target=locate(p,run["id"])
        target.update(result)
        return target
    return mutate(pid,finish)

@api.get("/projects/{pid}/labs/{rid}")
def lab_status(pid:str,rid:str):
    def action(p):
        run=locate(p,rid)
        if not labs.controller_mode() and run["state"] in ("ready","provisioning"):
            run["state"]=labs.status(run)
        return run
    # Read-only endpoint: controller persists its own status; legacy mode computes a view.
    try: return action(get(pid))
    except ValueError as e: raise HTTPException(404,str(e))

@api.post("/projects/{pid}/labs/{rid}/answer")
def answer(pid:str,rid:str,body:Answer):
    def action(p):
        run=locate(p,rid)
        if (run["state"]!="ready" if labs.controller_mode() else labs.status(run)!="ready"): raise ValueError("Lab not ready")
        template=labs.TEMPLATES[run["template"]]
        run.update(state="completed",score=100 if body.choice==template["correct"] else 0,debrief=template["debrief"],choice=body.choice)
        return run
    return mutate(pid,action)

@api.post("/projects/{pid}/labs/{rid}/stop")
def stop(pid:str,rid:str):
    def action(p):
        run=locate(p,rid)
        if labs.controller_mode():
            if run["state"] not in ("completed","stopped","expired","failed"): run["state"]="stopping"
            return run
        if run["state"]=="requested": raise ValueError("Provisioning in progress")
        labs.stop(run)
        if run["state"]!="completed": run["state"]="stopped"
        return run
    return mutate(pid,action)

@api.post("/projects/{pid}/evidence")
def analyze(pid:str,body:Evidence):
    try: data=base64.b64decode(body.content_base64,validate=True)
    except binascii.Error: raise HTTPException(422,"Invalid base64")
    def action(p):
        if len(p["evidence"])>=100: raise ValueError("Evidence limit")
        result=core.evidence(data,body.kind)
        if body.kind=="email": result["triage"]=triage.email_triage(data.decode("utf-8",errors="replace")[:200000])
        p["evidence"].append(result)
        return result
    return mutate(pid,action)

@api.get("/projects/{pid}/flows")
def flow_list(pid: str):
    return [flows.summary(r) for r in flows.own(get(pid))]


@api.post("/projects/{pid}/flows")
def flow_start(pid: str, body: flows.Start):
    return flows.guarded(lambda: mutate(pid, lambda p: flows.apply(p, body)))


@api.get("/projects/{pid}/flows/{rid}")
def flow_read(pid: str, rid: str):
    return flows.view(flows.find(get(pid), rid))


@api.post("/projects/{pid}/flows/{rid}/decisions")
def flow_decide(pid: str, rid: str, body: flows.Decision):
    return flows.guarded(lambda: mutate(pid, lambda p: flows.apply(p, body, rid)))


@api.get("/projects/{pid}/flows/{rid}/replay")
def flow_replay(pid: str, rid: str):
    return flows.guarded(lambda: flows.verify(flows.find(get(pid), rid)))


@api.get("/projects/{pid}/flows/{rid}/compare/{other}")
def flow_compare(pid: str, rid: str, other: str):
    p = get(pid)
    return flows.guarded(lambda: flows.compare(flows.find(p, rid), flows.find(p, other)))


@api.get("/operator-cases")
def operator_catalog():
    return operator_cases.catalog()


@api.get("/projects/{pid}/operator-cases/targets")
def operator_targets(pid: str):
    return [{"key": key, "asset": item["asset_id"], "advisory": item["advisory_id"],
             "product": item["product"], "version": item["version"], "fixed": item["fixed_version"]}
            for key, item in estate_practice.candidates(get(pid)).items()]


@api.post("/projects/{pid}/operator-cases")
def operator_start(pid: str, body: operator_cases.Start):
    return flows.guarded(lambda: mutate(pid, lambda p: operator_cases.apply(p, body)))


@api.get("/projects/{pid}/operator-cases/{rid}")
def operator_read(pid: str, rid: str):
    return operator_cases.view(operator_cases.find(get(pid), rid))


@api.post("/projects/{pid}/operator-cases/{rid}/reflection")
def operator_reflection(pid: str, rid: str, body: case_coach.Request):
    # No project lock during inference. Recheck permissions before returning.
    result = case_coach.select(operator_cases.find(get(pid), rid), body)
    operator_cases.find(get(pid), rid)
    return result


@api.post("/projects/{pid}/operator-cases/{rid}/decisions")
def operator_decide(pid: str, rid: str, body: operator_cases.Decision):
    return flows.guarded(lambda: mutate(pid, lambda p: operator_cases.apply(p, body, rid)))


def report_exercises(p):
    """Use the incident read ACL. Never copy a private scenario, team roster or answer key."""
    actor = access.current.get()
    visible = []
    for run in scoped_incidents(p):
        if collaboration.role(run, actor) is None:
            continue
        view = incident_view(run)
        entry = {k: view[k] for k in ("id", "title", "template", "actor", "state", "target",
                                      "assessment_scope", "team_role", "timeline", "metrics")}
        entry.update(created=run["created"], completed_at=run.get("completed_at"),
                     investigation=investigation.search(run))
        if run["state"] == "completed":
            entry.update(scores=view["scores"], sdk_weighted_score=view["sdk_weighted_score"],
                         debrief=view["debrief"])
        visible.append(entry)
    missions = []
    for run in p.get("missions", []):
        spec = training.MISSIONS.get(run["template"])
        entry = {**run, "title": spec["title"] if spec else run["template"]}
        if run["state"] == "completed" and spec and "score" not in entry:
            entry["score"] = training.mission_view(run).get("score")
        missions.append(entry)
    recovery = []
    for run in p.get("recovery", []):
        entry = dict(run)
        if run["state"] != "completed":
            entry["progress"] = entry.pop("assessment", None)
            entry.pop("score", None)
        recovery.append(entry)
    flow_runs = [flows.view(r) for r in flows.own(p)]
    cases = [operator_cases.view(r) for r in operator_cases.own(p)]
    runs = visible + missions + recovery + flow_runs + cases
    finished = sum(r["state"] == "completed" for r in runs)
    return {"operator_cases": cases, "incidents": visible, "missions": missions, "recovery": recovery, "flow_runs": flow_runs,
            "exercise_summary": {"completed": finished, "incomplete": len(runs) - finished,
                                 "scope": "Personal incidents, operator cases and flow exercises, project missions and recovery labs. Completion does not imply success. Progress is provisional."}}

@api.get("/projects/{pid}/report")
def report(pid:str, printable:bool=False):
    # All sections refer to one project read, even during concurrent edits.
    p = get(pid)
    out = {k:p.get(k, []) for k in ("assets","relationships","advisories","components","simulations","labs","evidence")}
    out.update(project=p["name"], project_id=pid, generated=now(), revision=designer.revision(p),
               controls=p.get("controls",{}), intelligence=p.get("intelligence",{}),
               package_evidence=p.get("package_evidence",{}), findings=correlation.findings(p),
               limitations="Findings require vendor verification. Simulations and recovery scores describe the model. Imported evidence is unverified.",
               **report_exercises(p))
    if printable:
        out["plan"] = training.patch_plan(p, limit=10)
        out["review"] = designer.validate(p)
        if p["snapshots"]:
            sid = next(reversed(p["snapshots"]))
            snap = p["snapshots"][sid]
            out["snapshot"] = {"id": sid, "created": snap["created"], "digest": snapshot_digest(snap),
                               "historical": snapshot_digest(snap) != model_digest(p)}
            try:
                out["resilience"] = resilience.assess(snap)
                names = {a["asset_id"]: a["hostname"] for a in snap["assets"]}
                for case in out["resilience"]["cases"]:
                    case["hostname"] = names[case["failed"]]
            except ValueError as exc:
                out["analysis_error"] = str(exc)
    return out

@api.post("/projects/{pid}/intelligence/cve")
def cve_lookup(pid:str,body:CVELookup):
    get(pid)
    try: result=intelligence.lookup_cve(body.cve)
    except ValueError as e: raise HTTPException(422,str(e))
    def action(p):
        items=p.setdefault("intelligence",{})
        if len(items)>=250 and result["id"] not in items: raise ValueError("Intelligence lookup limit")
        items[result["id"]]=result
        return result
    return mutate(pid,action)

@api.post("/projects/{pid}/intelligence/package")
def package_lookup(pid:str,body:PackageLookup):
    get(pid)
    try: result=intelligence.lookup_package(body.ecosystem,body.name,body.version)
    except ValueError as e: raise HTTPException(422,str(e))
    except OSError: raise HTTPException(502,"OSV unavailable")
    def action(p):
        items=p.setdefault("intelligence",{})
        key="osv:"+body.ecosystem+":"+body.name+":"+body.version
        if len(items)>=250 and key not in items: raise ValueError("Intelligence lookup limit")
        items[key]=result
        return result
    return mutate(pid,action)

@api.post("/projects/{pid}/components/import")
def import_components(pid:str,body:Import):
    def action(p):
        check_revision(p,body,required=bool(p.get("components")))
        rows,errors=correlation.parse_components(body.text,p["assets"])
        if not rows and not errors and p.get("components"):
            errors.append({"row":None,"error":"Empty file would erase the project software inventory"})
        if body.commit and not errors:
            p["components"]=rows
        return {"rows":len(rows),"errors":errors,"committed":body.commit and not errors,
                "preview":rows[:20],"revision":designer.revision(p)}
    return mutate(pid,action)

class SoftwareImport(BaseModel):
    revision: str = Field(default="",max_length=64)
    format: Literal["sbom","installed"]
    text: str = Field(max_length=3_900_000)
    public: bool = False
    private_prefixes: list[str] = Field(default_factory=list,max_length=50)  # names starting with these are never sent to OSV
    commit: bool = False
    apply_metadata: bool = False

def metadata_hints(metadata,asset):
    """SBOM hints for attributes the asset does not have yet; hints that fail validation are reported, not applied."""
    current=asset.get("attributes") or {}
    hints,rejected={},[]
    for k,v in metadata.items():
        if not v or current.get(k): continue
        try: hints.update(core.validate_attributes({k:v}))
        except ValueError as e: rejected.append(str(e))
    if hints.get("container_image") and not current.get("deployment"): hints["deployment"]="container"
    return hints,rejected

@api.post("/projects/{pid}/assets/{aid}/software")
def import_software(pid:str,aid:str,body:SoftwareImport):
    """Replace one asset's software inventory from an SBOM (CycloneDX or SPDX JSON) or an installed-software CSV."""
    private=body.private_prefixes
    try: parsed=sbom.parse(body.text,body.public,private) if body.format=="sbom" else sbom.installed(body.text,body.public,private)
    except ValueError as e: raise HTTPException(422,str(e))
    def action(p):
        asset=next((a for a in p["assets"] if a["asset_id"]==aid),None)
        if asset is None: raise ValueError("Unknown asset")
        errors=parsed.get("errors",[])
        hints,rejected=metadata_hints(parsed["metadata"],asset)
        replaced=sum(1 for c in p.get("components",[]) if c["asset_id"]==aid)
        check_revision(p,body,required=bool(replaced))
        if not parsed["components"] and not errors:
            errors.append({"row":None,"error":"No supported software found. Existing inventory retained."})
        committed=body.commit and not errors
        if committed:
            others=[c for c in p.get("components",[]) if c["asset_id"]!=aid]
            if len(others)+len(parsed["components"])>correlation.MAX_COMPONENTS: raise ValueError("Component limit "+str(correlation.MAX_COMPONENTS))
            p["components"]=others+[{"asset_id":aid,**c} for c in parsed["components"]]
            if body.apply_metadata and hints:
                asset["attributes"]=core.validate_attributes({**(asset.get("attributes") or {}),**hints})
        return {"revision":designer.revision(p),"format":parsed["format"],"rows":len(parsed["components"]),"replaced":replaced,"by_ecosystem":parsed["by_ecosystem"],"skipped":parsed["skipped"],"skipped_reasons":parsed["skipped_reasons"],
                "public":parsed["public"],"private_kept":parsed["private_kept"],"metadata":hints,"rejected_metadata":rejected,
                "applied_metadata":committed and body.apply_metadata and bool(hints),"errors":errors,"committed":committed,"preview":parsed["components"][:20]}
    return mutate(pid,action)

@api.post("/projects/{pid}/intelligence/correlate")
def correlate(pid:str,body:Correlate):
    if not body.consent_public_lookup: raise HTTPException(422,"Explicit public lookup consent required")
    before=get(pid)
    results=correlation.refresh(before)
    def action(p):
        if p.get("components",[])!=before.get("components",[]): raise ValueError("Inventory changed; retry")
        cache=p.setdefault("package_evidence",{})
        cache.update(results["cache"])
        # Keep only currently inventoried package coordinates.
        keys={correlation.key(c) for c in p.get("components",[]) if c["public"]}
        p["package_evidence"]={k:v for k,v in cache.items() if k in keys}
        return {"queried":results["queried"],"remaining":results["remaining"],"details_pending":results.get("details_pending",0),"truncated":results.get("truncated",0),"errors":results["errors"],"findings":correlation.findings(p)}
    return mutate(pid,action)

@api.get("/projects/{pid}/audit")
def audit(pid:str):
    if access.current.get().role=="viewer": raise HTTPException(403,"Audit requires editor or admin")
    return store.audit_events(pid) if settings.production() else get(pid).get("audit",[])

@api.get("/training/catalog")
def training_catalog(): return training.catalog()

@api.get("/projects/{pid}/patch-plan")
def patch_plan(pid:str,sort:Literal["score","blast_radius"]="score",offset:int=0,limit:int=500):
    p=get(pid)
    try: plan=training.patch_plan(p,sort,offset,limit)
    except ValueError as e: raise HTTPException(422,str(e))
    plan["envelope"]=envelope.legacy("patch_plan",inputs={"model_digest":model_digest(p),"advisories":envelope.digest(p.get("advisories",[])),"components":envelope.digest(p.get("components",[])),"package_evidence":envelope.digest(p.get("package_evidence",{})),"intelligence":envelope.digest(p.get("intelligence",{})),"sort":sort,"offset":offset,"limit":limit})
    return plan

@api.post("/projects/{pid}/missions")
def mission_start(pid:str,body:TrainingStart):
    if body.template not in training.MISSIONS: raise HTTPException(422,"Unknown mission")
    def action(p):
        runs=p.setdefault("missions",[])
        if len(runs)>=100: raise ValueError("Mission limit")
        run={"id":uid(),"template":body.template,"state":"active","step":0,"points":0,"history":[],"created":now(),"actor":access.current.get().user}
        runs.append(run)
        return training.mission_view(run)
    return mutate(pid,action)

def training_run(p,kind,rid):
    run=next((r for r in p.get(kind,[]) if r["id"]==rid),None)
    if run is None: raise HTTPException(404,"Training run not found")
    return run

@api.get("/projects/{pid}/missions/{rid}")
def mission_read(pid:str,rid:str): return training.mission_view(training_run(get(pid),"missions",rid))

@api.post("/projects/{pid}/missions/{rid}/decision")
def mission_decide(pid:str,rid:str,body:MissionDecision):
    def action(p):
        run = training_run(p,"missions",rid)
        result = training.decide(run,body.step,body.choice)
        run["history"][-1].update(actor=access.current.get().user, at=now())
        if run["state"] == "completed":
            run.update(score=result["score"], completed_at=now())
        return result
    return mutate(pid,action)

@api.post("/projects/{pid}/recovery")
def recovery_start(pid:str,body:TrainingStart):
    try: spec=training.scenario(body.template)
    except ValueError as e: raise HTTPException(422,str(e))
    def action(p):
        runs=p.setdefault("recovery",[])
        if len(runs)>=100 or sum(r["state"] in ("active","requested","ready","provisioning","stopping") for r in runs)>=3: raise ValueError("Recovery limit")
        live=labs.controller_mode()
        run={"id":uid(),"template":body.template,"spec":spec,"failed":list(spec["initial_failures"]),"actor":access.current.get().user,"state":"requested" if live else "active","mode":"kubernetes" if live else "local","created":now(),"timeline":[],"observed":{}}
        run["assessment"]=training.evaluate(spec,run["failed"])
        runs.append(run)
        return run
    return mutate(pid,action)

@api.get("/projects/{pid}/recovery/{rid}")
def recovery_read(pid:str,rid:str): return training_run(get(pid),"recovery",rid)

@api.post("/projects/{pid}/recovery/{rid}/change")
def recovery_change(pid:str,rid:str,body:RecoveryChange):
    def action(p):
        run=training_run(p,"recovery",rid)
        if run["state"] not in ("active","ready","provisioning"): raise ValueError("Recovery exercise not active")
        if len(run["timeline"])>=100: raise ValueError("Decision limit reached")
        failed=sorted(set(body.failed))
        result=training.evaluate(run["spec"],failed)
        run.update(failed=failed,assessment=result)
        run["timeline"].append({"at":now(),"actor":access.current.get().user,"failed":failed,"score":result["score"]})
        if run["mode"]=="kubernetes":
            run["state"]="provisioning"
            run["observed"]={}
        return run
    return mutate(pid,action)

@api.post("/projects/{pid}/recovery/{rid}/finish")
def recovery_finish(pid:str,rid:str):
    def action(p):
        run=training_run(p,"recovery",rid)
        if run["state"] not in ("active","ready"): raise ValueError("Recovery exercise not ready")
        run["state"]="completed"
        run.update(score=run["assessment"]["score"], completed_at=now(), completed_by=access.current.get().user)
        return run
    return mutate(pid,action)

@api.post("/projects/{pid}/recovery/{rid}/stop")
def recovery_stop(pid:str,rid:str):
    def action(p):
        run=training_run(p,"recovery",rid)
        if run["state"] not in ("completed","stopped","expired","failed"):
            run["state"]="stopping" if run["mode"]=="kubernetes" else "stopped"
        return run
    return mutate(pid,action)

@api.post("/projects/{pid}/evidence/behavior")
def behavior(pid:str,body:Behavior):
    def action(p):
        if len(p["evidence"])>=100: raise ValueError("Evidence limit")
        result=triage.behavior_triage(body.events)
        p["evidence"].append(result)
        return result
    return mutate(pid,action)

@api.get("/projects/{pid}/ai-providers")
def ai_catalog(pid:str):
    p=get(pid)
    return ai_providers.visible(p.get("tenant","default"))

@api.post("/projects/{pid}/mentor")
def mentor_ask(pid:str,body:MentorQuestion):
    p=get(pid)
    try:
        if ai_providers.configuration() or body.provider!="legacy":
            provider=ai_providers.select(p.get("tenant","default"),body.provider)
            if not body.consent: raise ValueError("Explicit consent to send the typed question is required")
            return ai_providers.ask(provider,body.question)
        legacy=settings.authoring_provider()
        if legacy:
            if not body.consent: raise ValueError("Explicit consent to send the typed question is required")
            url,model,key=legacy
            return ai_providers.ask({"id":"legacy","type":"ollama","model":model,"url":url,"api_key":key},body.question)
        if settings.production(): raise ValueError("Configure an approved AI provider")
        return mentor.ask(body.question)
    except ValueError as e: raise HTTPException(422,str(e))
    except (OSError,KeyError,TypeError,RuntimeError): raise HTTPException(502,"AI mentor unavailable")

@api.get("/incident-catalog")
def incident_catalog(): return incidents.catalog()

def scoped_incidents(p):
    for r in p.get("incidents",[]):
        r.setdefault("owner_tenant",p.get("tenant","default"))
        yield r

@api.get("/projects/{pid}/incidents")
def incident_list(pid:str):
    actor=access.current.get()
    return [{"id":r["id"],"title":r["title"],"state":r["state"],"team_role":collaboration.role(r,actor)} for r in scoped_incidents(get(pid)) if collaboration.role(r,actor) is not None]

def own_incident(p,rid):
    actor=access.current.get()
    r=next((x for x in scoped_incidents(p) if x["id"]==rid and collaboration.role(x,actor) is not None),None)
    if r is None: raise HTTPException(404,"Incident not found")
    return r

def incident_view(r):
    return collaboration.view(r,access.current.get(),incidents.view(r))

@api.get("/projects/{pid}/scenarios")
def authored_scenarios(pid:str):
    a=access.current.get()
    return [{"id":r["id"],"title":r["draft"]["title"],"topic":r["draft"]["topic"]} for r in get(pid).get("authored_scenarios",[]) if r["actor"]==a.user and r["tenant"]==a.tenant]

@api.post("/projects/{pid}/scenarios/generate")
def generate_scenario(pid:str,body:ScenarioGenerate):
    p=get(pid)
    try:
        if ai_providers.configuration() or body.provider!="legacy":
            provider=ai_providers.select(p.get("tenant","default"),body.provider)
            if not body.consent: raise ValueError("Explicit consent to send the fictional topic is required")
            return authoring.generate(body.topic,body.sector,ask=lambda prompt:ai_providers.ask(provider,prompt,json_mode=True),consent=True,configured=True)
        return authoring.generate(body.topic,body.sector,consent=body.consent)
    except ValueError as e: raise HTTPException(422,str(e))
    except (OSError,KeyError,TypeError,RuntimeError): raise HTTPException(502,"Scenario generator unavailable")

@api.post("/projects/{pid}/scenarios")
def publish_scenario(pid:str,body:ScenarioPublish):
    if not body.reviewed: raise HTTPException(422,"Human review required")
    def action(p):
        a=access.current.get()
        rows=p.setdefault("authored_scenarios",[])
        if len(rows)>=50: raise ValueError("Scenario limit reached")
        draft=authoring.validate(body.draft.model_dump())
        r={"id":"authored-"+uid(),"draft":draft,"actor":a.user,"tenant":a.tenant,"created":now()}
        rows.append(r)
        return {"id":r["id"],"title":draft["title"],"topic":draft["topic"]}
    return mutate(pid,action)

@api.post("/projects/{pid}/incidents")
def incident_start(pid:str,body:IncidentStart):
    def action(p):
        runs=p.setdefault("incidents",[])
        if len(runs)>=50: raise ValueError("Incident limit reached")
        snap=p["snapshots"].get(body.snapshot_id) if body.snapshot_id else None
        if body.snapshot_id and snap is None: raise ValueError("Unknown snapshot")
        actor=access.current.get()
        if body.team and p.get("tenant","default")!=actor.tenant: raise HTTPException(403,"Team exercises require the project tenant")
        authored=None
        if body.template.startswith("sdk-"):
            entry=next((x for x in p.get("sdk_labs",[]) if x["id"]==body.template),None)
            if entry is None: raise HTTPException(404,"SDK lab not found")
            spec=entry["spec"]
            if body.snapshot_id or body.target: raise ValueError("SDK lab uses its published snapshot and target")
            snap=p["snapshots"].get(spec["snapshot_id"]); body.target=spec["target"]
            authored=lab_sdk.engine_spec(spec)
        if body.template.startswith("authored-"):
            entry=next((x for x in p.get("authored_scenarios",[]) if x["id"]==body.template and x["actor"]==actor.user and x["tenant"]==actor.tenant),None)
            if entry is None: raise HTTPException(404,"Scenario not found")
            authored=authoring.spec(entry["draft"])
        r=incidents.start(body.template,uid(),actor.user,now(),snap,body.target,authored=authored)
        r.update(owner_tenant=actor.tenant,team_enabled=body.team,team={})
        if authored and authored.get("sdk_evidence"):
            r["timeline"].extend({"minute":0,"category":"context","asset":r["target"],"event":x} for x in authored["sdk_evidence"])
        runs.append(r)
        return incident_view(r)
    return mutate(pid,action)

@api.get("/projects/{pid}/incidents/{rid}")
def incident_read(pid:str,rid:str): return incident_view(own_incident(get(pid),rid))

@api.post("/projects/{pid}/incidents/{rid}/decision")
def incident_decide(pid:str,rid:str,body:IncidentDecision):
    def action(p):
        r=own_incident(p,rid)
        actor=access.current.get()
        if not collaboration.allowed(r,actor,body.action): raise HTTPException(403,"Action not permitted for exercise role")
        before=len(r["timeline"])
        incidents.decide(r,body.revision,body.action)
        if r["state"]=="completed":
            r["completed_at"]=now()
            webhooks.enqueue(p,"incident.completed",r["id"],datetime.now(timezone.utc))
        event = r["timeline"][before]
        event["actor"] = actor.user
        if r.get("team_enabled"):
            event["role"] = collaboration.role(r, actor)
            if body.reason.strip():
                event["reason"] = body.reason.strip()
        return incident_view(r)
    return mutate(pid,action)

@api.put("/projects/{pid}/incidents/{rid}/members")
def member_change(pid:str,rid:str,body:MemberChange):
    def action(p):
        r=own_incident(p,rid)
        if any(ord(c)<32 for c in body.user) or not body.user.strip(): raise ValueError("Invalid user ID")
        try: collaboration.assign(r,access.current.get(),body.user,body.role)
        except PermissionError as e: raise HTTPException(403,str(e))
        return incident_view(r)
    return mutate(pid,action)

@api.get("/projects/{pid}/competency")
def competency(pid:str):
    actor=access.current.get()
    return incidents.competency([r for r in scoped_incidents(get(pid)) if collaboration.owner(r,actor) and not r.get("team_enabled")],actor.user)

@api.get("/projects/{pid}/design")
def design_read(pid:str): return designer.view(get(pid))

@api.put("/projects/{pid}/design")
def design_save(pid:str,body:Design): return mutate(pid,lambda p:designer.save(p,body.model_dump()))

@api.get("/projects/{pid}/architecture-review")
def architecture_review(pid:str): return designer.validate(get(pid))

def require_snapshot(p,sid):
    s=p["snapshots"].get(sid)
    if s is None: raise HTTPException(404,"Snapshot not found")
    return s

def checkpoint_run(p,rid):
    run=training_run(p,"recovery",rid)
    if run["state"] not in ("active","ready","provisioning"): raise ValueError("Recovery run is not active")
    return run

@api.post("/projects/{pid}/recovery/{rid}/checkpoints")
def save_checkpoint(pid:str,rid:str,body:RecoveryCheckpoint):
    def action(p):
        r=checkpoint_run(p,rid); rows=r.setdefault("checkpoints",[])
        if len(rows)>=10: raise ValueError("Checkpoint limit")
        rows.append({"id":uid(),"label":body.label,"failed":list(r["failed"]),"created":now()})
        return r
    return mutate(pid,action)

def change_checkpoint(p,rid,cid):
    r=checkpoint_run(p,rid)
    failed=r["spec"]["initial_failures"] if cid=="initial" else next((x["failed"] for x in r.get("checkpoints",[]) if x["id"]==cid),None)
    if failed is None: raise HTTPException(404,"Checkpoint not found")
    if len(r["timeline"])>=100: raise ValueError("Decision limit reached")
    r["failed"]=list(failed);r["assessment"]=training.evaluate(r["spec"],r["failed"])
    r["timeline"].append({"at":now(),"actor":access.current.get().user,"failed":r["failed"],"score":r["assessment"]["score"],"checkpoint":cid})
    if r["mode"]=="kubernetes": r["state"]="provisioning";r["observed"]={}
    return r

@api.post("/projects/{pid}/recovery/{rid}/checkpoints/{cid}/restore")
def restore_checkpoint(pid:str,rid:str,cid:str):
    return mutate(pid,lambda p:change_checkpoint(p,rid,cid))

@api.get("/projects/{pid}/resilience/{sid}")
def resilience_assessment(pid:str,sid:str):
    snap=require_snapshot(get(pid),sid)
    try: result=resilience.assess(snap)
    except ValueError as e: raise HTTPException(422,str(e))
    result["envelope"]=envelope.legacy("resilience_assessment",inputs={"snapshot_id":sid,"snapshot_digest":snapshot_digest(snap)},assumptions=core.ASSUMPTIONS+["Control states are as declared in the snapshot; unknown is unverified, not failed."])
    return result

@api.post("/projects/{pid}/architecture-compare")
def architecture_compare(pid:str,body:ArchitectureComparison):
    p=get(pid)
    base,cand=require_snapshot(p,body.baseline),require_snapshot(p,body.candidate)
    try: result=resilience.compare(base,cand,body.failed,[x.model_dump() for x in body.alternates])
    except ValueError as e: raise HTTPException(422,str(e))
    result["envelope"]=envelope.legacy("architecture_compare",inputs={"baseline":{"snapshot_id":body.baseline,"snapshot_digest":snapshot_digest(base)},"candidate":{"snapshot_id":body.candidate,"snapshot_digest":snapshot_digest(cand)},"failed":sorted(set(body.failed)),"alternates":[x.model_dump() for x in body.alternates]},assumptions=core.ASSUMPTIONS)
    return result

@api.get("/projects/{pid}/incidents/{rid}/investigation")
def investigate(pid:str,rid:str,q:str="",category:str="",asset:str="",source:Literal["","simulation","imported-unverified"]=""):
    if len(q)>200 or len(category)>40 or len(asset)>64: raise HTTPException(422,"Filter too long")
    return investigation.search(own_incident(get(pid),rid),q,category,asset,source)

@api.post("/projects/{pid}/incidents/{rid}/investigation/import")
def import_investigation(pid:str,rid:str,body:EvidenceImport):
    if not body.authorized: raise HTTPException(422,"Confirm authorization and removal of secrets")
    def action(p):
        r=own_incident(p,rid);actor=access.current.get()
        if collaboration.role(r,actor)=="observer": raise HTTPException(403,"Observer cannot import evidence")
        return investigation.ingest(r,[e.model_dump(mode="json") for e in body.records],actor.user,now())
    return mutate(pid,action)

@api.post("/projects/{pid}/incidents/{rid}/investigation")
def record_conclusion(pid:str,rid:str,body:InvestigationNote):
    def action(p):
        r=own_incident(p,rid);actor=access.current.get()
        if collaboration.role(r,actor)=="observer": raise HTTPException(403,"Observer cannot record conclusions")
        return investigation.note(r,body.event_ids,body.conclusion,actor.user,now())
    return mutate(pid,action)

@api.get("/learning/catalog")
def learning_catalog(): return learning.catalog()

@api.get("/projects/{pid}/learning")
def learning_status(pid:str):
    actor=access.current.get();p=get(pid)
    return {"assignments":[learning.progress(p,x,actor.tenant) for x in p.get("learning_assignments",[]) if x["user"]==actor.user and p.get("tenant","default")==actor.tenant],"history":learning.history(p,actor.user,actor.tenant)}

def instructor(p):
    actor=access.current.get()
    if actor.role!="admin" or p.get("tenant","default")!=actor.tenant: raise HTTPException(403,"Tenant administrator required")
    return actor

@api.get("/projects/{pid}/learning/instructor")
def instructor_dashboard(pid:str):
    p=get(pid);actor=instructor(p)
    return learning.dashboard(p,actor.tenant)

@api.post("/projects/{pid}/learning/assign")
def assign_learning(pid:str,body:LearningAssignment):
    def action(p):
        actor=instructor(p)
        return learning.assign(p,actor.user,body.user,body.path,now())
    return mutate(pid,action)

@api.post("/projects/{pid}/iac")
def iac_import(pid:str,body:IaCImport):
    try: result=iac.parse(body.format,body.text)
    except (ValueError,TypeError,AttributeError,KeyError): raise HTTPException(422,"Unsupported or invalid IaC input")
    if body.commit:
        return mutate(pid,lambda p:{"committed":True,"revision":iac.apply(p,result,body.revision),**result})
    return {"committed":False,"revision":designer.revision(get(pid)),**result}

@api.get("/projects/{pid}/regression")
def regression_list(pid:str): return get(pid).get("regression_plans",[])

@api.post("/projects/{pid}/regression")
def regression_create(pid:str,body:RegressionPlan):
    def action(p):
        plans=p.setdefault("regression_plans",[])
        if len(plans)>=20: raise ValueError("Regression plan limit")
        if len(set(body.failures))!=len(body.failures): raise ValueError("Duplicate failure IDs")
        plan=body.model_dump()|{"id":uid(),"enabled":True,"history":[]}
        regression.execute(p,plan,datetime.now(timezone.utc))
        plans.append(plan);return plan
    return mutate(pid,action)

def get_plan(p,rid):
    plan=next((x for x in p.get("regression_plans",[]) if x["id"]==rid),None)
    if plan is None: raise HTTPException(404,"Plan not found")
    return plan

@api.post("/projects/{pid}/regression/{rid}/run")
def regression_run(pid:str,rid:str):
    return mutate(pid,lambda p:regression.execute(p,get_plan(p,rid),datetime.now(timezone.utc)))

@api.put("/projects/{pid}/regression/{rid}")
def regression_toggle(pid:str,rid:str,body:ScheduleState):
    def action(p):
        plan=get_plan(p,rid);plan["enabled"]=body.enabled;return plan
    return mutate(pid,action)

@api.get("/control-frameworks")
def control_frameworks(): return list(controls.THEMES)

@api.get("/projects/{pid}/controls")
def control_report(pid:str,framework:str="NIST CSF"):
    try: return controls.report(get(pid),framework)
    except ValueError as e: raise HTTPException(422,str(e))

@api.put("/projects/{pid}/controls/{key}")
def control_update(pid:str,key:str,body:ControlEvidence):
    if key not in controls.CONTROLS: raise HTTPException(404,"Unknown control")
    if body.status=="reviewed" and not body.evidence.strip(): raise HTTPException(422,"Evidence reference required")
    def action(p):
        instructor(p)
        entry=body.model_dump()|{"actor":access.current.get().user,"at":now()}
        p.setdefault("control_evidence",{})[key]=entry
        return entry
    return mutate(pid,action)

@api.get("/projects/{pid}/sdk")
def sdk_catalog(pid:str): return [{"id":x["id"],"name":x["spec"]["name"],"version":x["spec"]["version"],"title":x["spec"]["scenario"]["title"]} for x in get(pid).get("sdk_labs",[])]

@api.post("/projects/{pid}/sdk")
def sdk_publish(pid:str,body:SDKPublish):
    try: spec=lab_sdk.parse(body.text)
    except ValueError as e: raise HTTPException(422,str(e))
    def action(p):
        snap=require_snapshot(p,spec["snapshot_id"])
        if spec["target"] not in {a["asset_id"] for a in snap["assets"]}: raise HTTPException(422,"Unknown snapshot target")
        if not body.reviewed: return {"preview":spec,"published":False}
        instructor(p)
        rows=p.setdefault("sdk_labs",[])
        if len(rows)>=50 or any(x["spec"]["name"]==spec["name"] and x["spec"]["version"]==spec["version"] for x in rows): raise ValueError("SDK version already exists or limit reached")
        entry={"id":"sdk-"+uid(),"spec":spec,"actor":access.current.get().user,"at":now()}
        rows.append(entry);return {"published":True,"id":entry["id"]}
    return mutate(pid,action) if body.reviewed else action(get(pid))

@api.get("/projects/{pid}/administration")
def project_administration(pid:str):
    p=get(pid);instructor(p)
    return {"restricted":p.get("project_acl") is not None,"members":p.get("project_acl") or {},"retention_days":p.get("retention_days",0),"webhook_enabled":p.get("webhook_enabled",False),"webhook_configured":p.get("tenant","default") in webhooks.configuration(),"webhook_status":[{"id":x["id"],"type":x["kind"],"status":x["status"],"attempts":x["attempts"]} for x in p.get("webhook_outbox",[])],"webhook_overflow":p.get("webhook_overflow",0)}

@api.put("/projects/{pid}/administration")
def project_policy(pid:str,body:ProjectPolicy):
    def action(p):
        instructor(p)
        if any(not u.strip() or len(u)>200 or any(ord(c)<32 for c in u) for u in body.members): raise ValueError("Invalid user ID")
        if body.webhook_enabled and p.get("tenant","default") not in webhooks.configuration(): raise ValueError("No approved webhook destination")
        p["project_acl"]=body.members if body.restricted else None;p["retention_days"]=body.retention_days
        p["webhook_enabled"]=body.webhook_enabled
        if not body.webhook_enabled: webhooks.disable(p)
        return {"restricted":body.restricted,"members":body.members if body.restricted else {},"retention_days":body.retention_days,"webhook_enabled":body.webhook_enabled}
    return mutate(pid,action)

@api.get("/projects/{pid}/export")
def retired_export(pid:str,include:str=Query(default="",max_length=200)):
    """Export of data held by features retired under ADR-0013 (MIGRATION_STRATEGY §5)."""
    try: return retired.export(get(pid),include)
    except ValueError as e: raise HTTPException(422,str(e))

@api.get("/projects/{pid}/integration-export")
def integration_export(pid:str):
    p=get(pid)
    return {"schema":"cyberforge/report/v1","project":pid,"regression":[{"id":x["id"],"latest":x["history"][-1] if x["history"] else None} for x in p.get("regression_plans",[])],"architecture":designer.validate(p),"limitations":"Pull-based JSON integration; no external delivery or credentials."}

app.include_router(api)
from . import api_v2  # noqa: E402  (needs auth, defined above)
app.include_router(api_v2.router, dependencies=[Depends(auth)])
