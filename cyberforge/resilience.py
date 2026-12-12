"""Bounded snapshot analysis and explicit alternate dependency models."""
from . import core,designer

def bounded(s):
    a,r=s["assets"],s["relationships"]
    if not a or len(a)>1000 or len(r)>5000: raise ValueError("Select 1–1000 assets and at most 5000 relationships")
    return a,r

def impact(s,failed,alternates=()):
    """Outage impact honoring redundancy groups declared in the model, plus optional what-if
    alternatives: extra any-of groups built from prerequisites that are mandatory in the model."""
    assets,rels=bounded(s);ids={a["asset_id"] for a in assets}
    if not failed or not set(failed)<=ids: raise ValueError("Choose known failure assets")
    mandatory,groups=core.dependency_model(rels,ids)
    for n,g in enumerate(alternates):
        source=g["dependent"]; targets=set(g["alternatives"])
        if source not in ids or len(targets)<2 or not targets<=mandatory.get(source,set()): raise ValueError("Invalid or overlapping alternate prerequisite group")
        mandatory[source]-=targets
        groups[(source,"what-if:"+str(n+1))]=targets
    paths,_,_=core.propagate(mandatory,groups,failed)
    affected=set(paths)
    total=sum(a["criticality"] for a in assets)
    lost=sum(a["criticality"] for a in assets if a["asset_id"] in affected)
    return {"affected":sorted(affected),"critical_affected":sorted(a["asset_id"] for a in assets if a["asset_id"] in affected and a["criticality"]>=4),
            "availability":round(100*(total-lost)/total),"lost_weight":lost,"availability_basis":availability_basis(total-lost,total)}

UNIT="criticality-weighted assets"

def availability_basis(available,total):
    """Modelled availability as a ratio with its unit, so it is never read as measured uptime (A13)."""
    return {"numerator":available,"denominator":total,"unit":UNIT,"percent":round(100*available/total) if total else None,
            "meaning":"Sum of criticality (1–5) of assets still up, over the sum for all assets in the snapshot"}

def coverage(assets,controls,key):
    eligible=assets if key in ("mfa","segmentation") else [a for a in assets if a["criticality"]>=4]
    counts={"yes":0,"no":0,"unknown":0}
    for a in eligible:
        state=controls.get(a["asset_id"],{}).get(key,"unknown")
        counts[state if state in counts else "unknown"]+=1
    n=len(eligible); known=counts["yes"]+counts["no"]
    return {**counts,"eligible":n,"score":round(100*counts["yes"]/known) if known else None,"coverage":round(100*known/n) if n else None,"lower_bound":round(100*counts["yes"]/n) if n else None}

def assess(s):
    """Single-failure sweep and declared-control coverage, reported separately with their units.
    There is no composite score: the two quantities have different units (audit A13, ADR-0013)."""
    assets,rels=bounded(s)
    ordered=sorted(assets,key=lambda a:(-a["criticality"],a["asset_id"]))
    cases=[]
    for a in ordered:
        x=impact(s,[a["asset_id"]])
        cases.append({"failed":a["asset_id"],"availability":x["availability"],"availability_basis":x["availability_basis"],"critical_affected":len(x["critical_affected"]),"affected":len(x["affected"])})
    cases.sort(key=lambda c:(c["availability"],-c["critical_affected"],c["failed"]))
    dimensions={k:coverage(assets,s.get("controls",{}),k) for k in designer.CONTROLS}
    total=sum(a["criticality"] for a in assets)
    available=sum(c["availability_basis"]["numerator"] for c in cases)
    mean={"numerator":available,"denominator":total*len(cases),"unit":UNIT+" across single-asset failure cases","percent":round(100*available/(total*len(cases))) if total else None,
          "meaning":"Sum over every single-asset failure of the criticality still up, over the criticality of all assets times the number of cases"}
    return {"sampled":len(cases),"total_assets":len(assets),"mean_availability":mean["percent"],"mean_availability_basis":mean,"controls":dimensions,"cases":cases,
            "recommendations":designer.validate(s)["findings"][:30],
            "method":"Exhaustive modelled single-asset failures (criticality-weighted availability) and declared-control coverage per control. The two are reported separately and never combined.",
            "limitations":"Modelled from the snapshot's declared dependencies and declared controls; not measured uptime, probability or compliance certification."}

def compare(baseline,candidate,failed,alternates):
    a=impact(baseline,failed);b=impact(candidate,failed,alternates)
    comparable={x["asset_id"]:x["criticality"] for x in baseline["assets"]}=={x["asset_id"]:x["criticality"] for x in candidate["assets"]}
    return {"baseline":a,"candidate":b,"comparable":comparable,"availability_delta":b["availability"]-a["availability"] if comparable else None,"baseline_controls":{k:coverage(baseline["assets"],baseline.get("controls",{}),k) for k in designer.CONTROLS},"candidate_controls":{k:coverage(candidate["assets"],candidate.get("controls",{}),k) for k in designer.CONTROLS},"limitations":"What-if model: redundancy groups declared in each snapshot apply, and explicit alternative groups (any one available) apply to the candidate only. No capacity, failover timing, live control enforcement or cost validation."}
