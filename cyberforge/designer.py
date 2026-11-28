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
    try: assets=[core.validate_asset(a) for a in body["assets"]]
    except ValueError as e: raise ValueError("Invalid asset: "+str(e)) from None
    relations=body["relationships"]
    ids={a["asset_id"] for a in assets}
    if len(ids)!=len(assets): raise ValueError("Invalid or duplicate assets")
    relations=core.normalize_relations(relations,{a["asset_id"]:a for a in assets})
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
    prerequisites=sorted({r["target_id"] for r in rels if r["relation_type"] in core.PROPAGATING and r["target_id"] in assets})
    for i in prerequisites[:150]:
        impact=core.impact(list(assets.values()),rels,[i])
        others=[a for a in impact["critical_affected"] if a!=i]
        if others: add("mandatory-dependency",i,"review","Critical dependent assets: "+", ".join(others[:10]),"Review redundancy and recovery options. Links without a redundancy group are treated as mandatory.")
    # Deep inventory: once the model records placement, software without a host cannot fail with one.
    # Legacy hosts links count as a recorded host, so older projects are not flooded with findings.
    if any(r["relation_type"]=="runs_on" for r in rels):
        placed={r["source_id"] for r in rels if r["relation_type"]=="runs_on"}|{x for r in rels if r["relation_type"]=="hosts" for x in (r["source_id"],r["target_id"])}
        for i,a in assets.items():
            if core.LAYER.get(a["type"]) in ("platform","application") and i not in placed:
                add("unplaced-workload",i,"review","No host recorded","Record where it runs (server, virtual machine or Kubernetes cluster) so host failures reach it in simulations and labs.")
    shared,more=common_mode(assets,rels)
    for source,group,members,causes in shared:
        add("shared-prerequisite",source,"high" if assets[source]["criticality"]>=4 else "review","Every member of redundancy group "+group+" ("+", ".join(members)+") fails if "+("any of " if len(causes)>1 else "")+", ".join(causes[:10])+" fails","Redundancy does not cover these failures. Separate the members' prerequisites or accept the shared risk explicitly.")
    return {"findings":out[:1000],"truncated":len(out)>1000 or len(prerequisites)>150 or more,"limitations":"Heuristics based on declared inventory and controls; no live checks or compliance certification."}

def common_mode(assets,rels,limit=150,budget=500):
    """Redundancy groups whose members all fail when one other asset fails (common-mode failure).

    Each candidate's failure set is computed once and reused across groups; at most `budget`
    propagations run, and the result reports truncation if the limit or budget is reached."""
    ids=set(assets);mandatory,groups=core.dependency_model(rels,ids)
    index=core.dependents_index(mandatory,groups)
    prereq={}
    for r in rels:
        if r["relation_type"] in core.PROPAGATING and r["source_id"] in ids and r["target_id"] in ids: prereq.setdefault(r["source_id"],set()).add(r["target_id"])
    upstream_cache,failure_cache={},{}
    def upstream(a):
        if a not in upstream_cache:
            seen,stack=set(),[a]
            while stack:
                for t in prereq.get(stack.pop(),()):
                    if t not in seen: seen.add(t);stack.append(t)
            upstream_cache[a]=seen
        return upstream_cache[a]
    def down(x):
        if x not in failure_cache: failure_cache[x]=set(core.propagate(mandatory,groups,[x],index)[0])
        return failure_cache[x]
    out=[];items=sorted(groups.items());truncated=len(items)>limit
    for (source,group),members in items[:limit]:
        candidates=sorted(set.intersection(*(upstream(m) for m in members))-members-{source})
        causes=[]
        for x in candidates:
            if x not in failure_cache and len(failure_cache)>=budget: truncated=True;break
            if members<=down(x): causes.append(x)
            if len(causes)>=50: break
        if causes: out.append((source,group,sorted(members),causes))
    return out,truncated
