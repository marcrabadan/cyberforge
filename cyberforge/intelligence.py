"""Offline exact-version advisory correlation. No scanning or production changes."""
from .core import normalize, simulate

def correlate(assets, advisories):
    assets = normalize(assets)
    if not isinstance(advisories,list) or len(advisories)>2000:
        raise ValueError("Expected advisory list (max 2000)")
    findings=[]
    for v in advisories:
        if not isinstance(v,dict):
            raise ValueError("Invalid advisory")
        for k in ("id","product","affected_version","source"):
            if not isinstance(v.get(k),str) or not v[k]:
                raise ValueError("Advisory requires "+k)
        severity=v.get("severity","unknown")
        if severity not in ("critical","high","medium","low","unknown"):
            raise ValueError("Invalid severity")
        for a in assets:
            if a["product"].casefold()==v["product"].casefold() and a["version"]==v["affected_version"]:
                findings.append({"asset":a["id"],"advisory":v["id"],"severity":severity,"fixed_version":v.get("fixed_version"),"source":v["source"],"status":"candidate — verify vendor applicability","criticality":a["criticality"]})
    return findings

def plan(assets, findings):
    assets=normalize(assets)
    priority={"critical":0,"high":1,"medium":2,"low":3,"unknown":4}
    rows=[]
    for f in findings:
        impacted=[a["id"] for a in simulate(assets,[f["asset"]]) if a["state"]!="healthy"]
        rows.append({**f,"affected_if_offline":impacted,"decision":"verify vendor fix and rehearse" if f.get("fixed_version") else "verify mitigation; no confirmed fix","approval_required":True})
    return sorted(rows,key=lambda x:(priority[x["severity"]],-len(x["affected_if_offline"])))
