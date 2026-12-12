"""Declarative exercises and recovery using the canonical dependency engine."""
import json
from pathlib import Path
from . import core, correlation

ROOT=Path(__file__).parent/"catalog"
def load(kind):
    result={}
    for path in sorted((ROOT/kind).glob("*.json")):
        spec=json.loads(path.read_text())
        if spec["id"] in result: raise ValueError("Duplicate training ID")
        result[spec["id"]]=spec
    return result

MISSIONS=load("missions")
SCENARIOS=load("scenarios")
for spec in MISSIONS.values():
    if not 1<=len(spec["stages"])<=30: raise ValueError("Invalid stage count")
    for stage in spec["stages"]:
        choices=stage["choices"]
        if len(choices)<2 or len({c["id"] for c in choices})!=len(choices) or any(type(c["points"]) is not int or not 0<=c["points"]<=10 for c in choices) or max(c["points"] for c in choices)==0:
            raise ValueError("Invalid scoring")

def scenario(ident):
    spec=SCENARIOS.get(ident)
    if not spec: raise ValueError("Unknown recovery scenario")
    assets=[{"asset_id":a["id"],"hostname":a["name"],"type":a["type"],"zone":"Training","criticality":4} for a in spec["assets"]]
    rel=[{"source_id":a["id"],"target_id":d,"relation_type":"depends_on"} for a in spec["assets"] for d in a.get("depends_on",[])]
    ids={a["asset_id"] for a in assets}
    if not 1<=len(assets)<=12 or len(ids)!=len(assets) or not set(spec["initial_failures"]+spec["objectives"])<=ids or not spec["objectives"] or any(r["target_id"] not in ids for r in rel):
        raise ValueError("Invalid scenario")
    return {"id":ident,"title":spec["title"],"role":spec["role"],"briefing":spec["briefing"],"evidence":spec["evidence"],"assets":assets,"relationships":rel,"initial_failures":spec["initial_failures"],"objectives":spec["objectives"]}

def catalog():
    return {"missions":[{k:s[k] for k in ("id","title","role")} for s in MISSIONS.values()],
            "recovery":[{k:s[k] for k in ("id","title","role")} for s in SCENARIOS.values()]}

def evaluate(spec,failed):
    ids={a["asset_id"] for a in spec["assets"]}
    if not set(failed)<=ids: raise ValueError("Unknown failure target")
    affected=set(core.impact(spec["assets"],spec["relationships"],failed)["affected"]) if failed else set()
    states={a:"offline" if a in failed else "degraded" if a in affected else "healthy" for a in sorted(ids)}
    checks=[{"asset":a,"passed":states[a]=="healthy"} for a in spec["objectives"]]
    return {"states":states,"checks":checks,"score":round(100*sum(c["passed"] for c in checks)/len(checks)),"limitations":"Logical recovery assessment, not live service protocol verification."}

def mission_view(run):
    spec=MISSIONS[run["template"]]; step=run["step"]; stages=spec["stages"]
    result={**run,"title":spec["title"],"total":len(stages)}
    if step<len(stages):
        s=stages[step]
        result.update(evidence=s["evidence"],question=s["question"],choices=[{"id":c["id"],"label":c["label"]} for c in s["choices"]])
    else: result["score"]=round(100*run["points"]/sum(max(c["points"] for c in s["choices"]) for s in stages))
    return result

def decide(run,step,choice):
    if run["state"]!="active" or step!=run["step"]: raise ValueError("Stale or completed mission")
    stage=MISSIONS[run["template"]]["stages"][step]
    selected=next((c for c in stage["choices"] if c["id"]==choice),None)
    if not selected: raise ValueError("Unknown decision")
    run["points"]+=selected["points"]
    run["history"].append({"decision":selected["label"],"consequence":selected["feedback"]})
    run["step"]+=1
    if run["step"]==len(MISSIONS[run["template"]]["stages"]): run["state"]="completed"
    return mission_view(run)

SORTS={
    "score":lambda x:(-x["score"],-len(x["critical_affected"]),-len(x["affected_if_offline"]),x["asset_id"],x["advisory_id"]),
    "blast_radius":lambda x:(-len([a for a in x["critical_affected"] if a!=x["asset_id"]]),-len([a for a in x["affected_if_offline"] if a!=x["asset_id"]]),-x["score"],x["asset_id"],x["advisory_id"]),
}
MAX_PAGE=1000

def patch_plan(project,sort="score",offset=0,limit=500):
    """Remediation queue. The whole eligible population is ranked before a page is cut (audit D4),
    and the outage impact is computed once per asset rather than once per finding."""
    if sort not in SORTS: raise ValueError("Sort by score or blast_radius")
    if offset<0 or not 1<=limit<=MAX_PAGE: raise ValueError("Page limit must be 1–"+str(MAX_PAGE))
    impacts={}
    rows=[]
    for item in correlation.findings(project):
        aid=item["asset_id"]
        if aid not in impacts: impacts[aid]=core.impact(project["assets"],project["relationships"],[aid])
        affected=impacts[aid]
        rows.append({**item,"affected_if_offline":affected["affected"],"critical_affected":affected["critical_affected"],"reduced_redundancy":sorted({x["asset_id"] for x in affected["redundancy"]["reduced"]}),
                     "decision":"Verify vendor fix and rehearse maintenance" if item.get("fixed_version") else "Verify mitigation and vendor applicability; no confirmed fix",
                     "approval_required":True})
    rows.sort(key=SORTS[sort])
    return {"total":len(rows),"sort":sort,"offset":offset,"limit":limit,"items":rows[offset:offset+limit],
            "basis":"Every finding is ranked before paging. Blast radius is the set of other assets that go down when the asset is offline, in the current model."}
