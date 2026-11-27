"""Inventory-bound OSV candidates with opt-in public coordinates and bounded refresh."""
import json
from datetime import datetime, timezone, timedelta
from . import core, intelligence

def key(c):
    return json.dumps([c["ecosystem"],c["name"],c["version"]],separators=(",",":"))

def parse_components(text,assets):
    rows,errors=core.parse_csv(text,["asset_id","ecosystem","name","version","public"])
    ids={a["asset_id"] for a in assets}
    out=[]; seen=set()
    for i,r in rows:
        try:
            if r["asset_id"] not in ids or r["ecosystem"] not in intelligence.ECOSYSTEMS or not r["name"] or not r["version"] or len(r["name"])>200 or len(r["version"])>100 or r["public"].lower() not in ("true","false"):
                raise ValueError("Invalid component or public flag")
            c={k:r[k] for k in ("asset_id","ecosystem","name","version")}
            c["public"]=r["public"].lower()=="true"
            k=(c["asset_id"],key(c))
            if k in seen: raise ValueError("Duplicate component")
            seen.add(k);out.append(c)
        except ValueError as e: errors.append({"row":i,"error":str(e)})
    if len(out)>2000: raise ValueError("Component limit 2000")
    return out,errors

def fresh(record):
    try:
        return datetime.now(timezone.utc)-datetime.fromisoformat(record["checked_at"])<timedelta(hours=24)
    except (KeyError,ValueError,TypeError): return False

def refresh(project,lookup=None):
    lookup=lookup or intelligence.lookup_package
    old=project.get("package_evidence",{})
    pending={key(c):c for c in project.get("components",[]) if c["public"] and not fresh(old.get(key(c),{}))}
    cache={};errors=[]
    for k,c in list(pending.items())[:5]:
        try:
            cache[k]=lookup(c["ecosystem"],c["name"],c["version"])
        except (OSError,ValueError,TypeError,KeyError):
            errors.append({"package":c["name"],"status":"unavailable"})
    return {"cache":cache,"queried":min(5,len(pending)),"remaining":max(0,len(pending)-5)+len(errors),"errors":errors}

def findings(project):
    out=core.findings(project["assets"],project["advisories"])
    assets={a["asset_id"]:a for a in project["assets"]}
    evidence=project.get("package_evidence",{})
    for c in project.get("components",[]):
        if not c["public"] or c["asset_id"] not in assets: continue
        r=evidence.get(key(c))
        if not r: continue
        for v in r.get("findings",[]):
            aliases=v.get("aliases",[])
            context=[project.get("intelligence",{}).get(a,{}) for a in aliases if a.startswith("CVE-")]
            kev=any(x.get("sources",{}).get("kev",{}).get("status")=="found" for x in context)
            out.append({"asset_id":c["asset_id"],"advisory_id":v["id"],"status":"package_candidate" if fresh(r) else "stale_candidate","score":min(100,assets[c["asset_id"]]["criticality"]*12+(20 if kev else 0)),"source":"OSV","fixed_version":"","product":c["name"],"version":c["version"],"aliases":aliases,"checked_at":r["checked_at"],"known_exploited":kev,"evidence":"Exact package coordinates reported by OSV; validate applicability and patch status."})
    return sorted(out,key=lambda x:(-x["score"],x["asset_id"],x["advisory_id"]))
