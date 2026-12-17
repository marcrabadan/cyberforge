"""Atomic topology edits and explainable architecture checks."""
import hashlib
import json
from datetime import date
from . import core

CONTROLS=("mfa","backup","monitoring","segmentation")
def revision(project):
    raw=json.dumps([project["assets"],project["relationships"],project.get("layout",{}),project.get("controls",{}),project.get("components",[])],sort_keys=True,separators=(",",":"))
    return hashlib.sha256(raw.encode()).hexdigest()

def digest(model):
    """Content digest of the analysed model: assets, relationships and declared controls. Layout is
    presentation and is excluded, so moving a node does not make a snapshot look stale."""
    raw=json.dumps([model["assets"],model["relationships"],model.get("controls",{})],sort_keys=True,separators=(",",":"))
    return "sha256:"+hashlib.sha256(raw.encode()).hexdigest()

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
    if any(c["asset_id"] not in ids for c in project.get("components",[])):
        if not body.get("cascade_components"): raise ValueError("Deleted assets still have software components; delete them from Infrastructure, which removes their software too")
    if not set(body["layout"])<=ids or not set(body["controls"])<=ids: raise ValueError("Unknown layout or control asset")
    project.update(assets=assets,relationships=relations,layout=body["layout"],controls=body["controls"])
    if "components" in project: project["components"]=[c for c in project["components"] if c["asset_id"] in ids]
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
            # SaaS and serverless workloads are hosted by their provider.
            if core.LAYER.get(a["type"]) in ("platform","application") and i not in placed and (a.get("attributes") or {}).get("deployment") not in ("saas","serverless"):
                add("unplaced-workload",i,"review","No host recorded","Record where it runs (server, virtual machine or Kubernetes cluster) so host failures reach it in simulations and labs.")
    hardening(project,assets,add)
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

CLEARTEXT={"telnet","http","ftp","tftp","rsh","rlogin","snmpv1","snmpv2c"}

def hardening(project,assets,add):
    """Prevention checks from recorded configuration: exposure, routing security, patching and supply chain."""
    from . import correlation
    today=date.today()
    comps={}
    for c in project.get("components",[]): comps[c["asset_id"]]=comps.get(c["asset_id"],0)+1
    exploited={v["id"] for v in project.get("advisories",[]) if v.get("known_exploited")}
    found={}
    if project.get("advisories") or project.get("package_evidence"):
        for f in correlation.findings({"assets":list(assets.values()),"advisories":project.get("advisories",[]),"components":project.get("components",[]),"package_evidence":project.get("package_evidence",{}),"intelligence":project.get("intelligence",{})}):
            found.setdefault(f["asset_id"],[]).append(f)
    for i,a in assets.items():
        at=a.get("attributes") or {};layer=core.LAYER.get(a["type"])
        if at.get("mgmt_access")=="internet":
            add("management-exposed",i,"high","Management interface reachable from the internet","Move management to an out-of-band or internal network and require TACACS+, RADIUS or MFA for administrators.")
        cleartext=sorted(set(at.get("mgmt_protocols",[]))&CLEARTEXT)
        if cleartext:
            add("cleartext-management",i,"high" if at.get("mgmt_access")=="internet" else "review","Managed over "+", ".join(cleartext)+", which sends credentials in clear text","Use SSH and HTTPS (or NETCONF over SSH) for management and disable the clear-text services.")
        if at.get("aaa")=="local":
            add("aaa-local",i,"review","Administrators sign in with local accounts only","Use TACACS+ or RADIUS so administrator access is individual, logged and revoked centrally; keep one break-glass local account.")
        if at.get("config_backup") is False:
            add("no-config-backup",i,"review","No configuration backup","Back up the configuration automatically after each change so the device can be restored or rebuilt.")
        if at.get("authentication")=="none" and a["type"]!="dns":
            add("auth-none",i,"high" if at.get("internet_facing") else "review","No authentication"+(" on an internet-facing service" if at.get("internet_facing") else ""),"Require authentication (SSO with MFA for people, mutual TLS or tokens for services) unless the service is deliberately public.")
        if at.get("snmp_version") in ("v1","v2c"):
            add("snmp-legacy",i,"review","SNMP "+at["snmp_version"]+" sends community strings in clear text","Use SNMPv3 with authentication and privacy, or disable SNMP.")
        for p in at.get("bgp_peers",[]):
            peer=p["neighbor"]+" (AS"+str(p["remote_asn"])+")"
            if not p.get("inbound_filter"):
                add("bgp-no-filter",i,"high","BGP peer "+peer+" has no inbound prefix filter","Filter received prefixes (IRR or RPKI based) to prevent route leaks and hijacks, as in RFC 7454 and MANRS.")
            if p.get("auth","none")=="none":
                add("bgp-no-auth",i,"review","BGP session with "+peer+" has no TCP-AO or MD5 authentication","Protect the session with TCP-AO, or MD5 where unsupported, and the TTL security check (GTSM).")
            if p.get("max_prefix") is None:
                add("bgp-no-max-prefix",i,"review","No maximum-prefix limit for "+peer,"Set a maximum-prefix limit so a misconfigured or compromised peer cannot flood the routing table.")
            if not p.get("rpki_rov"):
                add("bgp-no-rov",i,"review","RPKI route origin validation is off for "+peer,"Enable RPKI origin validation and reject invalid routes.")
        image=at.get("container_image","")
        if image and not at.get("image_digest") and (image.endswith(":latest") or ":" not in image.rsplit("/",1)[-1]):
            add("image-unpinned",i,"review","Image "+image+" uses a moving tag and no digest","Deploy a versioned tag pinned by digest, so the image you scanned is the image that runs.")
        # Snapshots carry no software inventory, so the SBOM check only applies to the live project.
        if "components" in project and layer in ("application","platform") and at.get("deployment") in ("container","kubernetes","virtual_machine","bare_metal") and not comps.get(i):
            add("no-sbom",i,"review","No software components recorded","Import an SBOM (CycloneDX or SPDX) so dependency vulnerabilities can be checked.")
        if at.get("last_patched"):
            age=(today-date.fromisoformat(at["last_patched"])).days
            if age>30: add("patch-overdue",i,"high" if age>90 else "review","Last patched "+str(age)+" days ago ("+at["last_patched"]+")","Apply pending updates; critical systems usually need monthly patching or better.")
        for key,rule,text in (("disk_encryption","disk-unencrypted","Disk encryption is off"),("auto_updates","auto-updates-off","Automatic updates are off"),("endpoint_protection","no-endpoint-protection","No endpoint protection")):
            if at.get(key) is False:
                fix="Turn it on through device management and verify compliance." if a["type"]=="pc" else ("Turn it on, or record the managed patch process that replaces it." if key=="auto_updates" else "Install endpoint detection and response, or record the compensating control.")
                add(rule,i,"review",text,fix)
        if at.get("internet_facing"):
            # Only matches with a recorded version and current evidence count; unknown versions and stale OSV results do not.
            fs=[f for f in found.get(i,[]) if f.get("status") in ("candidate","package_candidate")]
            kev=[f for f in fs if f.get("known_exploited") or f["advisory_id"] in exploited];serious=[f for f in fs if f["score"]>=80]
            if kev or serious:
                add("exposed-vulnerable",i,"high","Reachable from the internet with "+str(len(fs))+" vulnerability candidates ("+str(len(kev))+" known exploited)","Patch or shield it first; internet-facing assets with known vulnerabilities are the likeliest entry point.")
