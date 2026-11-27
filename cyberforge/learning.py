"""Assigned training paths and historical internal exercise results."""
from . import incidents
PATHS={"soc":{"title":"SOC Incident Response","templates":["blind-sentinel","silent-breach","black-horizon"]},"architect":{"title":"Security Architecture","templates":["cascade","architects-dilemma","identity-collapse"]},"resilience":{"title":"Business Continuity","templates":["broken-quorum","last-backup","operation-phoenix"]},"critical":{"title":"Critical Infrastructure","templates":["critical-grid","factory-continuity","care-continuity"]},"financial":{"title":"Financial Defense","templates":["payment-integrity","fraud-response","zero-hour"]}}
def catalog(): return [{"id":k,**v} for k,v in PATHS.items()]

def assign(p,actor,user,path,created):
    if path not in PATHS: raise ValueError("Unknown learning path")
    if not user.strip() or any(ord(c)<32 for c in user): raise ValueError("Invalid user ID")
    rows=p.setdefault("learning_assignments",[])
    if any(x["user"]==user and x["path"]==path for x in rows): raise ValueError("Already assigned")
    if len(rows)>=100: raise ValueError("Assignment limit")
    row={"user":user,"path":path,"created":created,"assigned_by":actor}
    rows.append(row);return row

def history(p,user,tenant):
    rows=[r for r in p.get("incidents",[]) if r["actor"]==user and r.get("owner_tenant",p.get("tenant","default"))==tenant and r["state"]=="completed" and not r.get("team_enabled")]
    return [{"template":r["template"],"title":r["title"],"created":r["created"],"score":round(sum(incidents.view(r)["scores"].values())/len(incidents.DIMENSIONS))} for r in rows]

def progress(p,row,tenant):
    path=PATHS[row["path"]];results=[x for x in history(p,row["user"],tenant) if x["created"]>=row["created"]]
    tasks=[]
    for template in path["templates"]:
        scores=[x["score"] for x in results if x["template"]==template]
        tasks.append({"template":template,"title":incidents.CATALOG[template]["title"],"completed":bool(scores),"best_score":max(scores) if scores else None})
    return {**row,"title":path["title"],"tasks":tasks,"completed":sum(x["completed"] for x in tasks),"total":len(tasks)}

def dashboard(p,tenant):
    rows=[progress(p,x,tenant) for x in p.get("learning_assignments",[])]
    return {"assignments":rows,"completed_paths":sum(r["completed"]==r["total"] for r in rows),"total_paths":len(rows),"limitations":"Internal scores, not normalized comparisons or employment decisions."}
