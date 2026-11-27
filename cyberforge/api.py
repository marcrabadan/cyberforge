import base64
import binascii
import hashlib
import hmac
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from fastapi import FastAPI, Depends, Header, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Literal
from . import core, store, labs, intelligence, scenarios

app = FastAPI(title="CyberForge Digital Twin", version="0.2.0")
ROOT = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=ROOT), name="static")

@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    return response

def auth(authorization: str = Header(default="")):
    token = os.environ.get("CYBERFORGE_TOKEN", "")
    if len(token) < 24:
        raise HTTPException(503, "Configure CYBERFORGE_TOKEN (at least 24 characters)")
    if not hmac.compare_digest(authorization.encode(), ("Bearer " + token).encode()):
        raise HTTPException(401, "Unauthorized")

def now(): return datetime.now(timezone.utc).isoformat()
def uid(): return uuid4().hex

def get(pid):
    try: return store.get(pid)
    except KeyError: raise HTTPException(404, "Project not found")

def mutate(pid, fn):
    try: return store.change(pid, fn)
    except KeyError: raise HTTPException(404, "Project not found")
    except ValueError as e: raise HTTPException(422, str(e))

class Project(BaseModel):
    name: str = Field(min_length=1,max_length=100)

class Import(BaseModel):
    text: str = Field(max_length=2_000_000)
    commit: bool = False

class Advisory(BaseModel):
    id: str = Field(min_length=1,max_length=100)
    component: Literal["os","firmware"]
    product: str = Field(min_length=1,max_length=100)
    affected_version: str = Field(min_length=1,max_length=100)
    fixed_version: str = Field(default="",max_length=100)
    severity: float = Field(ge=0,le=10)
    known_exploited: bool = False
    source: str = Field(min_length=1,max_length=500)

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

class Answer(BaseModel):
    choice: int = Field(ge=0,le=2)

class Evidence(BaseModel):
    kind: Literal["file","email"]
    content_base64: str = Field(max_length=340000)

@app.get("/")
def index(): return FileResponse(ROOT / "index.html")

@app.get("/health")
def health(): return {"status":"ok"}

from fastapi import APIRouter
api=APIRouter(prefix="/api", dependencies=[Depends(auth)])

@api.get("/projects")
def projects(): return store.list_projects()

@api.post("/projects", status_code=201)
def create(p: Project): return store.create(uid(),p.name)

@api.get("/projects/{pid}")
def project(pid: str):
    p=get(pid)
    return {k:v for k,v in p.items() if k != "snapshots"} | {"snapshots":[{"id":k,"created":v["created"]} for k,v in p["snapshots"].items()], "findings":core.findings(p["assets"],p["advisories"])}

@api.post("/projects/{pid}/assets/import")
def import_assets(pid:str, body:Import):
    def action(p):
        rows, errors=core.assets_csv(body.text)
        if body.commit and not errors:
            assets={a["asset_id"]:a for a in p["assets"]}
            assets.update({a["asset_id"]:a for a in rows})
            if len(assets)>10000: raise ValueError("Project asset limit")
            p["assets"]=list(assets.values())
        return {"rows":len(rows),"errors":errors,"committed":body.commit and not errors,"preview":rows[:20]}
    return mutate(pid,action)

@api.post("/projects/{pid}/relationships/import")
def import_relations(pid:str, body:Import):
    def action(p):
        rows, errors=core.relations_csv(body.text,p["assets"])
        if body.commit and not errors: p["relationships"]=rows
        return {"rows":len(rows),"errors":errors,"committed":body.commit and not errors,"preview":rows[:20]}
    return mutate(pid,action)

@api.put("/projects/{pid}/advisories")
def advisories(pid:str, body:Advisories):
    def action(p):
        if len({a.id for a in body.items}) != len(body.items): raise ValueError("Duplicate advisory ID")
        p["advisories"]=[x.model_dump() for x in body.items]
        return core.findings(p["assets"],p["advisories"])
    return mutate(pid,action)

@api.post("/projects/{pid}/snapshots")
def snapshot(pid:str):
    def action(p):
        if len(p["snapshots"])>=25: raise ValueError("Snapshot limit reached")
        key=uid()
        p["snapshots"][key]={"created":now(),"assets":p["assets"],"relationships":p["relationships"]}
        return {"id":key}
    return mutate(pid,action)

@api.post("/projects/{pid}/simulations")
def simulate(pid:str, body:Simulation):
    def action(p):
        snap=p["snapshots"].get(body.snapshot_id)
        if snap is None: raise ValueError("Unknown snapshot")
        if len(p["simulations"])>=100: raise ValueError("Simulation limit reached")
        result=core.impact(snap["assets"],snap["relationships"],body.failed)
        result.update(id=uid(),snapshot_id=body.snapshot_id,created=now())
        p["simulations"].append(result)
        return result
    return mutate(pid,action)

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
        if len(p["labs"])>=100 or sum(r["state"] in ("requested","ready","provisioning") for r in p["labs"])>=3: raise ValueError("Lab quota reached")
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
    return mutate(pid,action)

@api.post("/projects/{pid}/labs/{rid}/answer")
def answer(pid:str,rid:str,body:Answer):
    def action(p):
        run=locate(p,rid)
        if run["state"]!="ready" or (not labs.controller_mode() and labs.status(run)!="ready"): raise ValueError("Lab not ready")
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
        p["evidence"].append(result)
        return result
    return mutate(pid,action)

@api.get("/projects/{pid}/report")
def report(pid:str):
    p=get(pid)
    return {"project":p["name"],"generated":now(),"assets":p["assets"],"relationships":p["relationships"],"findings":core.findings(p["assets"],p["advisories"]),"simulations":p["simulations"],"labs":p["labs"],"evidence":p["evidence"],"intelligence":p.get("intelligence",{}),"limitations":"Development alpha; findings and simulations are estimates, not production verification."}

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

app.include_router(api)
