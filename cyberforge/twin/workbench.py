"""Minimal Simulation Workbench for Project Phase 4 experiment E08 (not the Increment 1 UI).

A separate FastAPI application (`uvicorn cyberforge.twin.workbench:app`), kept out of the product
API on purpose. It covers the E08 task: create a project, import the reference estate, edit the
firewall rule and the trunk, simulate a scenario with a reboot, step through the timeline, follow
the causal chain from a DOWN service, compare runs, revert, and reopen a historical run after a
new edit. State is held in process memory for the experiment (revision persistence is E02's).

Engines: L2 and F1 from the product slice; L3 answers are the product Batfish adapter's answers
recorded per full-configuration digest (spikes/phase4/run_workbench_f2.py). A configuration that
has no recorded answer gets L3 UNKNOWN with that reason, never a guessed verdict. A run records
its own revision, configuration digest, coverage notes and budget outcome, so reopening it after
later edits shows what that run saw.
"""
import difflib
import json
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from . import estate, kernel, model
from .canon import digest

HERE = Path(__file__).resolve().parent
REF = estate.REF
F2 = json.loads((HERE / "workbench_f2.json").read_text())["table"]
FW_VARIANTS = {"baseline": "rule client-to-app present", "fw-rule-removed": "rule client-to-app removed",
               "app-id": "rule client-to-app matches App-ID ssl", "return-route-removed": "return route to 10.200.0.0/24 removed"}
S1_VARIANTS = {"baseline": "trunk Ethernet48 allows 110,120,130", "vlan120-pruned": "trunk Ethernet48 allows 110,130 (VLAN 120 pruned)"}
FILES = {"fw1": "fw1.cfg", "s1": "s1.cfg"}

PROJECTS = {}
app = FastAPI(title="CyberForge Workbench (Project Phase 4, E08)")


def _variant_cfg(fw, s1):
    cfg = estate.configs()
    if fw != "baseline":
        cfg["fw1"] = (REF / "candidates" / fw / "fw1.cfg").read_text()
    if s1 != "baseline":
        cfg["s1"] = (REF / "candidates" / s1 / "s1.cfg").read_text()
    return cfg


def _project(pid):
    p = PROJECTS.get(pid)
    if p is None:
        raise HTTPException(404, "no such project")
    return p


def _summary_rev(r):
    return {k: r[k] for k in ("id", "n", "parent", "label", "fw1", "s1", "config_digest", "manifest")}


class Edit(BaseModel):
    fw1: str | None = None
    s1: str | None = None
    revert: bool = False


class RunReq(BaseModel):
    revision: str | None = None
    events: list = []
    horizon: int = 6
    event_budget: int | None = None
    name: str = ""


@app.post("/api/projects")
def create_project():
    pid = uuid.uuid4().hex[:10]
    PROJECTS[pid] = {"id": pid, "state": None, "revisions": [], "head": None, "runs": {}, "run_order": []}
    return {"id": pid}


@app.get("/api/projects/{pid}")
def get_project(pid: str):
    p = _project(pid)
    return {"id": pid, "imported": p["state"] is not None, "head": p["head"],
            "revisions": [_summary_rev(r) for r in p["revisions"]],
            "runs": [{k: p["runs"][r][k] for k in ("id", "name", "revision", "revision_n", "status", "served_final", "budget", "coverage")} for r in p["run_order"]],
            "variants": {"fw1": FW_VARIANTS, "s1": S1_VARIANTS}}


def _new_revision(p, fw, s1, label, parent):
    cfg = _variant_cfg(fw, s1)
    rev = {"id": uuid.uuid4().hex[:10], "n": len(p["revisions"]) + 1, "parent": parent, "label": label, "fw1": fw, "s1": s1,
           "config_digest": digest(cfg), "manifest": p["state"].manifest_digest()}
    p["revisions"].append(rev)
    p["head"] = rev["id"]
    return rev


def _rev(p, rid):
    for r in p["revisions"]:
        if r["id"] == rid:
            return r
    raise HTTPException(404, "no such revision")


@app.post("/api/projects/{pid}/import")
def import_estate(pid: str):
    p = _project(pid)
    if p["state"] is not None:
        raise HTTPException(409, "already imported")
    st, rep = model.import_pages(model.State(), estate.load_inventory(), revision_label="import")
    p["state"], p["import_report"] = st, {"status": rep["status"], "created": len(rep["created"])}
    rev = _new_revision(p, "baseline", "baseline", "import: inventory + configurations", None)
    return {"revision": _summary_rev(rev), "import": p["import_report"]}


@app.post("/api/projects/{pid}/edit")
def edit(pid: str, e: Edit):
    p = _project(pid)
    if p["state"] is None:
        raise HTTPException(409, "import first")
    head = _rev(p, p["head"])
    if e.revert:
        if not head["parent"]:
            raise HTTPException(409, "nothing to revert")
        par = _rev(p, head["parent"])
        rev = _new_revision(p, par["fw1"], par["s1"], f"revert r{head['n']} (back to r{par['n']} content)", head["id"])
        return {"revision": _summary_rev(rev)}
    fw, s1 = e.fw1 or head["fw1"], e.s1 or head["s1"]
    if fw not in FW_VARIANTS or s1 not in S1_VARIANTS:
        raise HTTPException(422, "unknown variant")
    if (fw, s1) == (head["fw1"], head["s1"]):
        raise HTTPException(409, "no change")
    parts = ([f"fw1: {FW_VARIANTS[fw]}"] if fw != head["fw1"] else []) + ([f"s1: {S1_VARIANTS[s1]}"] if s1 != head["s1"] else [])
    rev = _new_revision(p, fw, s1, "edit " + "; ".join(parts), head["id"])
    return {"revision": _summary_rev(rev)}


@app.get("/api/projects/{pid}/revisions/{rid}/diff")
def rev_diff(pid: str, rid: str):
    p = _project(pid)
    r = _rev(p, rid)
    if not r["parent"]:
        return {"diff": []}
    a, b = _rev(p, r["parent"]), r
    ca, cb = _variant_cfg(a["fw1"], a["s1"]), _variant_cfg(b["fw1"], b["s1"])
    out = []
    for dev in ("fw1", "s1"):
        out += [l for l in difflib.unified_diff(ca[dev].splitlines(), cb[dev].splitlines(), f"r{a['n']}/{dev}", f"r{b['n']}/{dev}", lineterm="", n=0)]
    return {"diff": out}


def _l3_for(cfg_digest):
    entry = F2.get(cfg_digest)
    if entry is None:
        return (lambda fid, eff: {"verdict": "UNKNOWN", "witness": "F2 not evaluated for this configuration"}), \
            ["F2: no evaluated answers for this configuration; L3 flows are UNKNOWN"]
    notes = []
    for rule in entry["coverage"]["app_id_rules"]:
        notes.append(f"Unsupported: PAN-OS App-ID in rule {rule}; flows it matches are UNKNOWN, not PERMIT")
    if entry["coverage"]["red_flags"]:
        notes.append(f"Batfish red flags: {entry['coverage']['red_flags']}")
    ans = entry["answers"]
    return (lambda fid, eff: ans.get(fid)), notes


@app.post("/api/projects/{pid}/runs")
def simulate(pid: str, req: RunReq):
    p = _project(pid)
    if p["state"] is None:
        raise HTTPException(409, "import first")
    rev = _rev(p, req.revision or p["head"])
    cfg = _variant_cfg(rev["fw1"], rev["s1"])
    l3, notes = _l3_for(rev["config_digest"])
    events = [list(e) for e in req.events]
    sc = estate.scenario(p["state"], cfg, events, horizon=req.horizon)
    k = kernel.Kernel(sc, l3=l3)
    ordered = k.events
    budget = None
    if req.event_budget is not None and len(ordered) > req.event_budget:
        cut = ordered[req.event_budget][0]
        res = k.run(cancel_at=cut)
        budget = {"status": "BUDGET_EXCEEDED", "event_budget": req.event_budget, "events": len(ordered),
                  "evaluated_until": cut, "message": f"Budget of {req.event_budget} events exceeded ({len(ordered)} planned); "
                                                     f"nothing at or after t={cut} was evaluated"}
    else:
        res = k.run()
    horizon = max([req.horizon] + [e[0] + 1 for e in events])
    end = budget["evaluated_until"] if budget else horizon
    for iv in res["intervals"]:
        if iv[3] is None:
            iv[3] = end
    served = [iv for iv in res["intervals"] if iv[0] == "c1" and iv[1] == "served"]
    rid = uuid.uuid4().hex[:10]
    run = {"id": rid, "name": req.name or f"run {len(p['run_order']) + 1}", "revision": rev["id"], "revision_n": rev["n"],
           "revision_label": rev["label"], "config_digest": rev["config_digest"], "fw1": rev["fw1"], "s1": rev["s1"],
           "events": events, "horizon": horizon, "evaluated_until": end,
           "status": budget["status"] if budget else res["status"], "budget": budget, "coverage": notes,
           "intervals": res["intervals"], "log": res["log"], "served_final": served[-1][4] if served else None}
    p["runs"][rid] = run
    p["run_order"].append(rid)
    return run


@app.get("/api/projects/{pid}/runs/{rid}")
def get_run(pid: str, rid: str):
    p = _project(pid)
    if rid not in p["runs"]:
        raise HTTPException(404, "no such run")
    return p["runs"][rid]


def _at(run, client, service, t):
    for iv in run["intervals"]:
        if iv[0] == client and iv[1] == service and iv[2] <= t < iv[3]:
            return iv
    return None


def _entity(p, name):
    for aid, f in sorted(p["state"].facts.items()):
        if f["name"] == name:
            return {"asset_id": aid, "kind": f["kind"], "name": name, "source": f["source"], "source_key": f["source_key"],
                    "scope": f["scope"], "provenance": "inventory"}
    return None


def _injected_by(p, run, cause, t):
    """Name what put a cause in place: a scenario event in this run, or this run's revision edit."""
    words = cause.split()
    if cause.endswith("not running"):
        host = words[0]
        evs = [e for e in run["log"] if e["target"] == host and e["kind"] in ("node_down", "maintenance_start") and e["t"] <= t]
        return {"type": "event", "event": evs[-1]} if evs else {"type": "unknown"}
    if cause.startswith("L2 "):
        evs = [e for e in run["log"] if e["kind"] == "vlan_prune" and e["t"] <= t]
        if evs:
            return {"type": "event", "event": evs[-1]}
        if run["s1"] != "baseline":
            return {"type": "revision", "revision": run["revision"], "revision_n": run["revision_n"], "label": run["revision_label"],
                    "config": f"s1: {S1_VARIANTS[run['s1']]}", "provenance": "configuration (s1)"}
    if cause.startswith("L3 "):
        if run["fw1"] != "baseline":
            return {"type": "revision", "revision": run["revision"], "revision_n": run["revision_n"], "label": run["revision_label"],
                    "config": f"fw1: {FW_VARIANTS[run['fw1']]}", "provenance": "configuration (fw1), F2 answer by Batfish adapter"}
        return {"type": "configuration", "config": "baseline", "provenance": "configuration"}
    return {"type": "unknown"}


@app.get("/api/projects/{pid}/runs/{rid}/cause")
def cause(pid: str, rid: str, client: str, service: str, t: int):
    p = _project(pid)
    run = get_run(pid, rid)
    iv = _at(run, client, service, t)
    if iv is None:
        raise HTTPException(404, "no state at that time (not evaluated)")
    comps = [service]
    if service == "served":
        comps = [s for s in ("app", "dns") if (x := _at(run, client, s, t)) and x[4] != "UP"]
    chain = []
    for s in comps:
        x = _at(run, client, s, t)
        hosts = sorted({w for c in x[6] for w in c.replace("->", " ").split() if _entity(p, w)} | {client})
        chain.append({"service": s, "state": x[4], "interval": [x[2], x[3]], "serving": x[5],
                      "causes": [{"fact": c, "injected_by": _injected_by(p, run, c, t)} for c in x[6]],
                      "entities": [_entity(p, h) for h in hosts]})
    return {"run": rid, "revision_n": run["revision_n"], "client": client, "service": service, "t": t, "state": iv[4],
            "interval": [iv[2], iv[3]], "chain": chain, "coverage": run["coverage"], "budget": run["budget"]}


@app.get("/api/projects/{pid}/compare")
def compare(pid: str, a: str, b: str):
    ra, rb = get_run(pid, a), get_run(pid, b)
    rows = []
    keys = sorted({(i[0], i[1]) for i in ra["intervals"] + rb["intervals"]})
    for c, s in keys:
        ts = sorted({0} | {i[2] for i in ra["intervals"] + rb["intervals"] if i[0] == c and i[1] == s})
        first = None
        for t in ts:
            xa, xb = _at(ra, c, s, t), _at(rb, c, s, t)
            if (xa and xa[4]) != (xb and xb[4]):
                first = t
                break
        fa = [i for i in ra["intervals"] if i[0] == c and i[1] == s]
        fb = [i for i in rb["intervals"] if i[0] == c and i[1] == s]
        rows.append({"client": c, "service": s, "a_final": fa[-1][4] if fa else None, "b_final": fb[-1][4] if fb else None,
                     "first_difference_t": first})
    return {"a": {"id": a, "revision_n": ra["revision_n"], "label": ra["revision_label"]},
            "b": {"id": b, "revision_n": rb["revision_n"], "label": rb["revision_label"]}, "rows": rows}


@app.get("/", response_class=HTMLResponse)
def page():
    return (HERE / "workbench.html").read_text()
