"""Explicit same-tenant team membership and server-side exercise roles."""
ROLES={"commander","analyst","containment","recovery","observer"}
ACTIONS={"commander":{"communicate","wait","safety","reconcile","coordinate"},
         "analyst":{"preserve"},"containment":{"isolate","protect","targeted-containment"},"recovery":{"restore"},"observer":set()}

def owner(run,principal):
    return run["actor"]==principal.user and run.get("owner_tenant",principal.tenant)==principal.tenant

def role(run,principal):
    if owner(run,principal): return "facilitator"
    if run.get("owner_tenant")!=principal.tenant: return None
    return run.get("team",{}).get(principal.user)

def allowed(run,principal,action):
    r=role(run,principal)
    return r=="facilitator" or action in ACTIONS.get(r,set())

def assign(run,principal,user,member_role):
    if not owner(run,principal) or not run.get("team_enabled"): raise PermissionError("Only the team facilitator can manage members")
    if run["state"]!="active": raise ValueError("Exercise is not active")
    if user==run["actor"]: raise ValueError("Facilitator role cannot be changed")
    team=run.setdefault("team",{})
    if member_role is None: team.pop(user,None)
    else:
        if member_role not in ROLES or (user not in team and len(team)>=12): raise ValueError("Invalid role or team limit")
        team[user]=member_role
    return team

def view(run,principal,base):
    r=role(run,principal)
    if r is None: raise PermissionError("Not a participant")
    base["choices"]=[c for c in base["choices"] if principal.role!="viewer" and allowed(run,principal,c["id"])]
    base.update(team_enabled=run.get("team_enabled",False),team_role=r,team=run.get("team",{}) if r=="facilitator" else {},team_size=len(run.get("team",{}))+1,
                assessment_scope="team" if run.get("team_enabled") else "individual")
    return base
