"""Opt-in project ACL and explicit retention of terminal incident records."""
from datetime import datetime,timedelta
def role(principal,p):
    if principal.global_admin or (principal.tenant==p.get("tenant","default") and principal.role=="admin"): return principal.role
    if principal.tenant!=p.get("tenant","default"): return None
    acl=p.get("project_acl")
    if acl is None: return principal.role
    r=acl.get(principal.user)
    if r is None: return None
    return "viewer" if principal.role=="viewer" or r=="viewer" else "editor"

def retain(p,now):
    days=p.get("retention_days",0)
    if not days: return 0
    cutoff=now-timedelta(days=days)
    kept=[]
    for run in p.get("incidents",[]):
        if run["state"]!="completed" or not run.get("completed_at"):
            kept.append(run);continue
        if datetime.fromisoformat(run["completed_at"])>=cutoff: kept.append(run)
    removed=len(p.get("incidents",[]))-len(kept)
    if removed:
        p["incidents"]=kept
        p.setdefault("audit",[]).append({"at":now.isoformat(),"actor":"scheduler","operation":"incident retention","removed":removed})
        del p["audit"][:-2000]
    return removed
