"""Atomic topology edits and explainable architecture checks."""
import hashlib
import json
from . import core

CONTROLS=("mfa","backup","monitoring","segmentation")
def revision(project):
    raw=json.dumps([project["assets"],project["relationships"],project.get("layout",{}),project.get("controls",{})],sort_keys=True,separators=(",",":"))
    return hashlib.sha256(raw.encode()).hexdigest()

def view(project):
    return {"revision":revision(project),"assets":project["assets"],"relationships":project["relationships"],"layout":project.get("layout",{}),"controls":project.get("controls",{})}

def save(project,body):
    if revision(project)!=body["revision"]: raise ValueError("Topology changed; reload before saving")
    assets=body["assets"]; relations=body["relationships"]
    ids={a["asset_id"] for a in assets}
    if len(ids)!=len(assets) or any(not core.valid_id(a["asset_id"]) or a["type"] not in core.TYPES or not a["hostname"].strip() or not a["zone"].strip() for a in assets):
        raise ValueError("Invalid or duplicate assets")
    keys=[(r["source_id"],r["target_id"],r["relation_type"]) for r in relations]
    if len(set(keys))!=len(keys) or any(a not in ids or b not in ids or a==b for a,b,_ in keys):
        raise ValueError("Invalid or duplicate relationship")
    if any(c["asset_id"] not in ids for c in project.get("components",[])): raise ValueError("Remove asset components before deleting their asset")
    if not set(body["layout"])<=ids or not set(body["controls"])<=ids: raise ValueError("Unknown layout or control asset")
    project.update(assets=assets,relationships=relations,layout=body["layout"],controls=body["controls"])
    return view(project)

def validate(project):
    assets={a["asset_id"]:a for a in project["assets"]};rels=project["relationships"];controls=project.get("controls",{});out=[]
    def add(rule,asset,severity,evidence,recommendation):
        out.append({"rule":rule,"asset_id":asset,"severity":severity,"evidence":evidence,"recommendation":recommendation})
    for i,a in assets.items():
        if a["criticality"]>=4:
            for c in ("backup","monitoring"):
                state=controls.get(i,{}).get(c,"unknown")
                if state!="yes": add("critical-"+c,i,"high" if state=="no" else "review","Declared control: "+state,"Verify "+c+" coverage and evidence.")
        if a["type"] in ("server","application","service") and controls.get(i,{}).get("mfa","unknown")!="yes":
            add("identity-control",i,"review","MFA not declared verified","Review privileged and interactive access; MFA applicability depends on the service.")
    for r in rels:
        a,b=assets.get(r["source_id"]),assets.get(r["target_id"])
        if not a or not b: continue
        if a["zone"]!=b["zone"] and r["relation_type"]=="connects_to" and (controls.get(a["asset_id"],{}).get("segmentation")!="yes" or controls.get(b["asset_id"],{}).get("segmentation")!="yes"):
            add("cross-zone",a["asset_id"],"review","Cross-zone connection to "+b["asset_id"],"Verify enforced policy and least-privilege traffic.")
    # Potential dependency bottlenecks: reverse reachability computed once per direct prerequisite.
    prerequisites=sorted({r["target_id"] for r in rels if r["relation_type"]=="depends_on" and r["target_id"] in assets})
    for i in prerequisites[:150]:
        impact=core.impact(list(assets.values()),rels,[i])
        others=[a for a in impact["critical_affected"] if a!=i]
        if others: add("mandatory-dependency",i,"review","Critical dependent assets: "+", ".join(others[:10]),"Review redundancy and recovery options; mandatory edges are a model assumption.")
    return {"findings":out[:1000],"truncated":len(out)>1000 or len(prerequisites)>150,"limitations":"Heuristics based on declared inventory and controls; no live checks or compliance certification."}
