"""Inventory-bound vulnerability candidates: local advisories against installed software and packages,
and OSV candidates for package coordinates explicitly marked public (opt-in, bounded, cached)."""
import json
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timezone, timedelta
from . import core, intelligence

MAX_COMPONENTS = 20000
DETAILS_PER_REFRESH = 100
DETAILS_WORKERS = 8
DETAILS_DEADLINE = 30  # seconds for all detail lookups in one refresh; the rest wait for the next check
LOOKUP_ERRORS = (OSError, ValueError, TypeError, KeyError, AttributeError)

def key(c):
    return json.dumps([c["ecosystem"],c["name"],c["version"]],separators=(",",":"))

def parse_components(text,assets):
    rows,errors=core.parse_csv(text,["asset_id","ecosystem","name","version","public"])
    ids={a["asset_id"] for a in assets}
    out=[]; seen=set()
    for i,r in rows:
        try:
            if r["asset_id"] not in ids or not intelligence.valid_ecosystem(r["ecosystem"]) or not r["name"] or not r["version"] or len(r["name"])>200 or len(r["version"])>100 or r["public"].lower() not in ("true","false"):
                raise ValueError("Invalid component or public flag")
            c={k:r[k] for k in ("asset_id","ecosystem","name","version")}
            c["public"]=r["public"].lower()=="true"
            k=(c["asset_id"],key(c))
            if k in seen: raise ValueError("Duplicate component")
            seen.add(k);out.append(c)
        except ValueError as e: errors.append({"row":i,"error":str(e)})
    if len(out)>MAX_COMPONENTS: raise ValueError("Component limit "+str(MAX_COMPONENTS))
    return out,errors

def fresh(record):
    try:
        return datetime.now(timezone.utc)-datetime.fromisoformat(record["checked_at"])<timedelta(hours=24)
    except (KeyError,ValueError,TypeError): return False

def queryable(project):
    return {key(c):c for c in project.get("components",[]) if c["public"] and intelligence.osv_ecosystem(c["ecosystem"])}

def refresh(project,lookup=None,fetch=None):
    """Refresh OSV evidence for public components. With `lookup`, query one package at a time (five per call);
    otherwise use one OSV batch request for up to 500 packages and fetch summaries for new vulnerability IDs."""
    old=project.get("package_evidence",{})
    pending={k:c for k,c in queryable(project).items() if not fresh(old.get(k,{}))}
    cache={};errors=[]
    if lookup is not None:
        for k,c in list(pending.items())[:5]:
            try: cache[k]=lookup(c["ecosystem"],c["name"],c["version"])
            except LOOKUP_ERRORS: errors.append({"package":c["name"],"status":"unavailable"})
        return {"cache":cache,"queried":min(5,len(pending)),"remaining":max(0,len(pending)-5)+len(errors),"errors":errors}
    fetch=fetch or intelligence.request_json
    batch=list(pending.items())[:intelligence.BATCH]
    now=datetime.now(timezone.utc).isoformat()
    if batch:
        try:
            results=intelligence.lookup_batch([(c["ecosystem"],c["name"],c["version"]) for _,c in batch],fetch)
            for (k,c),r in zip(batch,results):
                cache[k]={"ecosystem":c["ecosystem"],"name":c["name"],"version":c["version"],"source":"https://api.osv.dev/v1/querybatch","checked_at":now,
                          "findings":[{"id":i} for i in r["ids"]],"truncated":r["truncated"],"limitations":"OSV package-version candidates; absence of results is not proof of safety."}
        except LOOKUP_ERRORS:
            errors.append({"package":"OSV batch","status":"unavailable"});batch=[]
    # Fill in summaries and aliases (needed for CVE and KEV context), reusing details already known.
    known={f["id"]:f for r in old.values() for f in r.get("findings",[]) if "summary" in f}
    merged={**{k:v for k,v in old.items() if k in queryable(project)},**cache}
    missing=sorted({f["id"] for r in merged.values() for f in r.get("findings",[]) if "summary" not in f and f["id"] not in known})
    fetched=details(missing[:DETAILS_PER_REFRESH],fetch)
    for ident,record in fetched.items():
        if record is None: errors.append({"package":ident,"status":"details unavailable"})
        else: known[ident]=record
    for k,r in merged.items():
        if any("summary" not in f for f in r.get("findings",[])):
            cache[k]={**r,"findings":[known.get(f["id"],f) if "summary" not in f else f for f in r["findings"]]}
    pending_details=len({f["id"] for r in {**merged,**cache}.values() for f in r.get("findings",[]) if "summary" not in f})
    truncated=sum(1 for r in {**merged,**cache}.values() if r.get("truncated"))
    return {"cache":cache,"queried":len(batch),"remaining":max(0,len(pending)-len(batch)),"details_pending":pending_details,"truncated":truncated,"errors":errors}

def details(idents,fetch):
    """Look up OSV records concurrently within one overall deadline; IDs not reached are left for the next check."""
    out={}
    if not idents: return out
    pool=ThreadPoolExecutor(max_workers=DETAILS_WORKERS)
    try:
        futures={pool.submit(intelligence.lookup_vuln,i,fetch):i for i in idents}
        done,_=wait(futures,timeout=DETAILS_DEADLINE)
        for f in done:
            try: out[futures[f]]=f.result()
            except LOOKUP_ERRORS: out[futures[f]]=None
    finally:
        pool.shutdown(wait=False,cancel_futures=True)
    return out

def findings(project):
    out=core.findings(project["assets"],project["advisories"])
    assets={a["asset_id"]:a for a in project["assets"]}
    by_key={(f["asset_id"],f["advisory_id"]):f for f in out}
    # Local "software" advisories also match installed applications and packages by name and exact version.
    # Precedence (audit A8): an exact installed-component match outranks an asset record without a version,
    # and every supporting observation is kept on the finding.
    software={}
    for v in project.get("advisories",[]):
        if v.get("component")=="software": software.setdefault((v["product"].casefold(),v["affected_version"]),[]).append(v)
    for c in project.get("components",[]) if software else []:
        a=assets.get(c["asset_id"])
        if not a: continue
        for v in software.get((c["name"].casefold(),c["version"]),[]):
            if core.patched(a,v): continue
            observation={"basis":"component","ecosystem":c["ecosystem"],"product":c["name"],"version":c["version"],"status":"candidate"}
            row={"asset_id":c["asset_id"],"advisory_id":v["id"],"status":"candidate","score":min(100,round(v["severity"]*5+a["criticality"]*8+(10 if v["known_exploited"] else 0))),
                 "source":v["source"],"fixed_version":v["fixed_version"],"product":c["name"],"version":c["version"],"ecosystem":c["ecosystem"],
                 "evidence":"Installed "+("application" if c["ecosystem"]=="Application" else c["ecosystem"]+" package")+" matches product and version; verify vendor applicability"}
            existing=by_key.get((c["asset_id"],v["id"]))
            if existing is None:
                row["observations"]=[observation]
                by_key[(c["asset_id"],v["id"])]=row;out.append(row)
            elif existing["status"]=="unknown_version":
                observations=existing["observations"]+[observation]
                existing.clear();existing.update(row,observations=observations)
            elif observation not in existing["observations"]:
                existing["observations"].append(observation)
    evidence=project.get("package_evidence",{})
    for c in project.get("components",[]):
        if not c["public"] or c["asset_id"] not in assets: continue
        r=evidence.get(key(c))
        if not r: continue
        for v in r.get("findings",[]):
            aliases=v.get("aliases",[])
            context=[project.get("intelligence",{}).get(a,{}) for a in aliases if a.startswith("CVE-")]
            kev=any(x.get("sources",{}).get("kev",{}).get("status")=="found" for x in context)
            out.append({"asset_id":c["asset_id"],"advisory_id":v["id"],"status":"package_candidate" if fresh(r) else "stale_candidate","score":min(100,assets[c["asset_id"]]["criticality"]*12+(20 if kev else 0)),"source":"OSV","fixed_version":"","product":c["name"],"version":c["version"],"ecosystem":c["ecosystem"],"aliases":aliases,"summary":v.get("summary",""),"checked_at":r["checked_at"],"known_exploited":kev,"truncated":bool(r.get("truncated")),"evidence":"Exact package coordinates reported by OSV; validate applicability and patch status."+(" OSV returned more records than were stored; check OSV for the full list." if r.get("truncated") else "")})
    return sorted(out,key=lambda x:(-x["score"],x["asset_id"],x["advisory_id"]))
