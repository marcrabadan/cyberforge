"""Bounded snapshot analysis and explicit alternate dependency models."""
from . import core,designer
from collections import defaultdict,deque

def bounded(s):
    a,r=s["assets"],s["relationships"]
    if not a or len(a)>1000 or len(r)>5000: raise ValueError("Select 1–1000 assets and at most 5000 relationships")
    return a,r

def impact(s,failed,alternates=()):
    assets,rels=bounded(s);ids={a["asset_id"] for a in assets}
    if not failed or not set(failed)<=ids: raise ValueError("Choose known failure assets")
    deps={i:set() for i in ids}
    for r in rels:
        if r["relation_type"]=="depends_on" and r["source_id"] in ids and r["target_id"] in ids: deps[r["source_id"]].add(r["target_id"])
    grouped={}
    for g in alternates:
        source=g["dependent"]; targets=set(g["alternatives"])
        if source not in ids or len(targets)<2 or not targets<=deps[source] or grouped.get(source,set())&targets: raise ValueError("Invalid or overlapping alternate prerequisite group")
        grouped.setdefault(source,set()).update(targets)
    affected=set(failed)
    if not alternates:
        reverse=defaultdict(set)
        for source,targets in deps.items():
            for target in targets: reverse[target].add(source)
        q=deque(affected)
        while q:
            for dependent in reverse[q.popleft()]:
                if dependent not in affected:
                    affected.add(dependent);q.append(dependent)
    while alternates:
        before=len(affected)
        for source,d in deps.items():
            if (d-grouped.get(source,set()))&affected: affected.add(source)
        for g in alternates:
            if set(g["alternatives"])<=affected: affected.add(g["dependent"])
        if len(affected)==before: break
    total=sum(a["criticality"] for a in assets)
    lost=sum(a["criticality"] for a in assets if a["asset_id"] in affected)
    return {"affected":sorted(affected),"critical_affected":sorted(a["asset_id"] for a in assets if a["asset_id"] in affected and a["criticality"]>=4),"availability":round(100*(total-lost)/total),"lost_weight":lost}

def coverage(assets,controls,key):
    eligible=assets if key in ("mfa","segmentation") else [a for a in assets if a["criticality"]>=4]
    counts={"yes":0,"no":0,"unknown":0}
    for a in eligible:
        state=controls.get(a["asset_id"],{}).get(key,"unknown")
        counts[state if state in counts else "unknown"]+=1
    n=len(eligible); known=counts["yes"]+counts["no"]
    return {**counts,"eligible":n,"score":round(100*counts["yes"]/known) if known else None,"coverage":round(100*known/n) if n else None,"lower_bound":round(100*counts["yes"]/n) if n else None}

def assess(s):
    assets,rels=bounded(s)
    ordered=sorted(assets,key=lambda a:(-a["criticality"],a["asset_id"]))
    cases=[]
    for a in ordered:
        x=impact(s,[a["asset_id"]])
        cases.append({"failed":a["asset_id"],"availability":x["availability"],"critical_affected":len(x["critical_affected"]),"affected":len(x["affected"])})
    cases.sort(key=lambda c:(c["availability"],-c["critical_affected"],c["failed"]))
    dimensions={k:coverage(assets,s.get("controls",{}),k) for k in designer.CONTROLS}
    mean=round(sum(c["availability"] for c in cases)/len(cases))
    values=[x["lower_bound"] for x in dimensions.values() if x["lower_bound"] is not None]
    return {"score":round((mean+sum(values))/(1+len(values))),"sampled":len(cases),"total_assets":len(assets),"mean_availability":mean,"controls":dimensions,"cases":cases,"recommendations":designer.validate(s)["findings"][:30],"method":"Equal-weight average of exhaustive modeled single-failure availability and applicable declared-control lower bounds; unknown controls are unverified, not confirmed failures.","limitations":"Heuristic snapshot score, not measured uptime, probability or compliance certification."}

def compare(baseline,candidate,failed,alternates):
    a=impact(baseline,failed);b=impact(candidate,failed,alternates)
    comparable={x["asset_id"]:x["criticality"] for x in baseline["assets"]}=={x["asset_id"]:x["criticality"] for x in candidate["assets"]}
    return {"baseline":a,"candidate":b,"comparable":comparable,"availability_delta":b["availability"]-a["availability"] if comparable else None,"baseline_controls":{k:coverage(baseline["assets"],baseline.get("controls",{}),k) for k in designer.CONTROLS},"candidate_controls":{k:coverage(candidate["assets"],candidate.get("controls",{}),k) for k in designer.CONTROLS},"limitations":"What-if model: mandatory dependencies except explicit candidate alternative groups (any one available). No capacity, failover timing, live control enforcement or cost validation."}
