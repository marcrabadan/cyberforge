"""Deterministic, bounded tabletop simulation. No external actions or commands."""
from copy import deepcopy
from . import core, sectors, extended_catalog, lab_quality

DIMENSIONS=("architecture","detection","investigation","containment","recovery","risk")
# Each scenario uses authored, simulated evidence and scenario-specific decision effects.
CATALOG={
 "black-horizon":{"title":"Black Horizon","topic":"Ransomware response","difficulty":"advanced","initial":"Synthetic endpoint alerts indicate encryption and unusual file changes.","target":"workstation","events":["A backup administrator reports suspicious account activity.","Business owners request restoration before integrity checks are complete."],"goal":"Contain affected systems, preserve evidence and recover from verified backups.","actions":["isolate","preserve","protect","restore","communicate"],"protect":"Protect backup access and verify offline copies","pressure":"Uncontained encryption causes additional simulated disruption."},
 "dark-cluster":{"title":"Dark Cluster","topic":"Kubernetes incident","difficulty":"advanced","initial":"Synthetic audit evidence indicates an unexpected privileged workload.","target":"application","events":["A service account shows unexpected access requests.","Application owners report degraded service readiness."],"goal":"Scope excessive permissions, isolate workloads and restore trusted deployments.","actions":["isolate","preserve","protect","restore","communicate"],"protect":"Revoke suspect workload privileges and review deployment policy","pressure":"Uncontained workload activity increases simulated exposure."},
 "zero-hour":{"title":"Zero Hour","topic":"Emergency vulnerability response","difficulty":"expert","initial":"A fictional critical advisory affects an exposed service; applicability is unverified.","target":"gateway","events":["The vendor publishes a candidate mitigation.","A maintenance window conflicts with a critical business service."],"goal":"Verify applicability, apply simulated compensating controls and plan staged recovery.","actions":["isolate","preserve","protect","restore","communicate"],"protect":"Verify applicability and stage a compensating control","pressure":"The unmitigated exposure increases simulated incident risk."},
 "last-backup":{"title":"Last Backup","topic":"Disaster recovery","difficulty":"advanced","initial":"Synthetic integrity checks indicate database corruption; recent backups are unverified.","target":"database","events":["A restore rehearsal reports an inconsistent checkpoint.","The business requests a recovery-time estimate."],"goal":"Protect surviving copies, validate recovery points and restore critical services.","actions":["isolate","preserve","protect","restore","communicate"],"protect":"Validate recovery point and protect clean backup copies","pressure":"Unchecked corruption increases simulated recovery impact."},
 "custom":{"title":"Enterprise incident","topic":"Snapshot-based exercise","difficulty":"custom","initial":"A simulated incident affects the selected asset in your infrastructure snapshot.","events":["A dependent service reports degraded availability.","The incident owner requests verified recovery evidence."],"goal":"Scope the selected asset, preserve evidence, apply controls and recover dependencies.","actions":["isolate","preserve","protect","restore","communicate"],"protect":"Validate compensating controls and recovery prerequisites","pressure":"An uncontained incident increases simulated disruption."}
}
CATALOG.update(sectors.CATALOG)
CATALOG.update(extended_catalog.CATALOG)
LABELS={"isolate":"Contain affected asset","preserve":"Preserve evidence and investigate scope","restore":"Restore and verify service","communicate":"Communicate status and business priorities","wait":"Wait for more information"}
def catalog():
    return [{"id":k,"title":v["title"],"topic":v["topic"],"difficulty":v["difficulty"],"goal":v["goal"],"sector":v.get("sector","Enterprise")} for k,v in CATALOG.items()]

def demo():
    items=[("gateway","Edge gateway","firewall",5),("application","Application","service",5),("database","Database","server",5),("workstation","Workstation","pc",2),("backup","Backup service","server",4),("identity","Identity service","service",5)]
    assets=[{"asset_id":i,"hostname":n,"type":t,"zone":"Training","criticality":w} for i,n,t,w in items]
    edges=[("application","gateway"),("application","database"),("application","identity"),("workstation","identity")]
    return {"assets":assets,"relationships":[{"source_id":a,"target_id":b,"relation_type":"depends_on"} for a,b in edges]}

def start(template,ident,actor,created,snapshot=None,target=None,authored=None):
    if template not in CATALOG and authored is None: raise ValueError("Unknown incident")
    spec=deepcopy(authored if authored is not None else CATALOG[template])
    if authored is None and template in lab_quality.DETAILS: spec["quality"]=deepcopy(lab_quality.DETAILS[template])
    if template=="custom" or authored is not None:
        if not snapshot or not target: raise ValueError("Custom incident requires snapshot and target")
        model={"assets":snapshot["assets"],"relationships":snapshot["relationships"],"controls":snapshot.get("controls",{})}
    else:
        if snapshot or target: raise ValueError("Only custom incidents use a snapshot")
        model=spec.pop("model",None) or demo(); target=spec["target"]
    if not model["assets"] or len(model["assets"])>1000 or len(model["relationships"])>5000 or target not in {a["asset_id"] for a in model["assets"]}: raise ValueError("Invalid or oversized incident topology")
    return {"id":ident,"template":template,"title":spec["title"],"actor":actor,"created":created,"state":"active","revision":0,"spec":spec,"model":deepcopy(model),"target":target,"flags":[],"failed":[target],"compromised":[target],"minutes":0,"cost_units":0,"penalties":dict.fromkeys(DIMENSIONS,0),"exposure":40,"evidence":0,"risk":50,"scores":dict.fromkeys(DIMENSIONS,0),"timeline":[{"minute":0,"event":spec["initial"],"asset":target,"category":"alert"}],"snapshot_based":template=="custom" or authored is not None}

def metrics(run):
    model=run["model"]; failed=run["failed"]
    affected=set(core.impact(model["assets"],model["relationships"],failed)["affected"]) if failed else set()
    total=sum(a["criticality"] for a in model["assets"])
    lost=sum(a["criticality"] for a in model["assets"] if a["asset_id"] in affected)
    return {"availability":round(100*(total-lost)/total),"affected":sorted(affected),"compromised":len(run["compromised"]),"exposure":run["exposure"],"evidence":run["evidence"],"risk":run["risk"],"minutes":run["minutes"],"estimated_cost_units":run.get("cost_units",0),"limitations":"Synthetic criticality-weighted availability and cost units; not actual money, RTO or probability."}

def view(run):
    spec=run["spec"]
    choices=[{"id":a,"label":spec["protect"] if a=="protect" else spec["gate_label"] if a==spec.get("gate") else LABELS[a]} for a in spec["actions"] if a not in run["flags"]]
    if run["state"]=="active":
        if spec.get("quality") and "isolate" not in run["flags"] and "preserve" in run["flags"]: choices.append({"id":"targeted-containment","label":spec["quality"]["alternative"]})
        choices.append({"id":"wait","label":LABELS["wait"]})
    weights=spec.get("sdk_weights",{})
    weighted=round(sum(max(0,run["scores"][d]-run.get("penalties",{}).get(d,0))*w for d,w in weights.items())/100) if weights else None
    return {"debrief":lab_quality.debrief(run) if run["state"]=="completed" else None,"sdk_weighted_score":weighted,"id":run["id"],"template":run["template"],"title":run["title"],"actor":run["actor"],"state":run["state"],"revision":run["revision"],"goal":spec["goal"],"target":run["target"],"metrics":metrics(run),"scores":{d:max(0,run["scores"][d]-run.get("penalties",{}).get(d,0)) for d in DIMENSIONS},"timeline":run["timeline"],"choices":choices if run["state"]=="active" else [],"assets":run["model"]["assets"],"failed":run["failed"],"compromised":run["compromised"]}

def decide(run,revision,action):
    if run["state"]!="active" or revision!=run["revision"]: raise ValueError("Stale or completed incident")
    if action not in {c["id"] for c in view(run)["choices"]}: raise ValueError("Invalid or already completed action")
    flags=run["flags"]; scores=run["scores"]; target=run["target"]
    impacted=set(metrics(run)["affected"])
    run["cost_units"]=run.get("cost_units",0)+5*sum(a["criticality"] for a in run["model"]["assets"] if a["asset_id"] in impacted)
    penalties=run.setdefault("penalties",dict.fromkeys(DIMENSIONS,0))
    run["revision"]+=1; run["minutes"]+=5
    def add(d,v): scores[d]=max(0,min(100,scores[d]+v))
    if action=="isolate":
        run["exposure"]=max(0,run["exposure"]-25); add("containment",100); add("architecture",35)
        run["containment_strategy"]="Immediate containment"
        msg="Containment reduces simulated exposure; service remains unavailable pending recovery."
    elif action=="targeted-containment":
        run["exposure"]=max(0,run["exposure"]-20); add("containment",95);add("architecture",35);add("risk",10)
        run["containment_strategy"]="Evidence-led targeted containment"
        msg=run["spec"]["quality"]["feedback"]
        flags.append("isolate")
    elif action=="preserve":
        run["evidence"]=100 if "restore" not in flags else 50; add("detection",100); add("investigation",run["evidence"])
        msg="Evidence is preserved and scope is reviewed."
        if run["spec"].get("quality"): msg+=" "+run["spec"]["quality"]["evidence"]
    elif action=="protect":
        run["risk"]=max(0,run["risk"]-35); add("architecture",65); add("risk",50)
        msg="Scenario-specific recovery or mitigation prerequisites are verified in the simulation."
    elif action==run["spec"].get("gate"):
        if not {"isolate","protect","preserve"}<=set(flags):
            penalties["risk"]+=10
            msg="Authorization deferred until containment, evidence and prerequisites are reviewed."
            action="gate-rejected"
        else:
            add("risk",25);run["risk"]=max(0,run["risk"]-10);msg=run["spec"]["gate_feedback"]
    elif action=="restore":
        required={"isolate","protect","preserve"}|({run["spec"]["gate"]} if run["spec"].get("gate") else set())
        if required<=set(flags):
            run["failed"]=[];run["compromised"]=[];run["exposure"]=0;add("recovery",100)
            msg="Verified simulated restoration succeeds."
        else:
            run["risk"]=min(100,run["risk"]+20);add("recovery",20)
            msg="Premature restoration is rejected: containment, evidence, prerequisites or sector authorization are incomplete."
            # Allow restoration retry after prerequisites; record penalty in timeline.
            penalties["recovery"]+=15; penalties["risk"]+=10
            action="restore-rejected"
    elif action=="communicate":
        add("risk",50);msg="Stakeholders receive a simulated impact update."
    else:
        penalties["risk"]+=5
        msg="No action taken; simulated time advances."
    if action not in ("wait","restore-rejected","gate-rejected"): flags.append(action)
    run["timeline"].append({"minute":run["minutes"],"action":action,"event":msg,"asset":target,"category":"decision"})
    if run["revision"] in (1,3):
        if snapshot_based(run): run["timeline"].extend(derived_events(run,run["revision"]))
        else: run["timeline"].append({"minute":run["minutes"],"event":run["spec"]["events"][0 if run["revision"]==1 else 1]})
    if "isolate" not in flags and "restore" not in flags:
        run["exposure"]=min(100,run["exposure"]+10);run["risk"]=min(100,run["risk"]+5)
        penalties["containment"]+=5
        run["timeline"].append({"minute":run["minutes"],"event":run["spec"]["pressure"],"category":"alert","asset":target})
        if run["revision"] in (2,4):
            model=run["model"]; controls=model.get("controls",{})
            # Spread only to dependents actually disrupted: a mandatory link, or a redundancy group with every member compromised.
            mandatory,groups=core.dependency_model(model["relationships"])
            down=set(run["compromised"])
            candidates=sorted(({s for s,targets in mandatory.items() if targets&down}|{s for (s,_),targets in groups.items() if targets<=down})-down)
            for candidate in candidates:
                if controls.get(candidate,{}).get("segmentation")=="yes":
                    run["timeline"].append({"minute":run["minutes"],"event":"Declared segmentation limits modeled secondary impact.","asset":candidate,"category":"control"});continue
                run["compromised"].append(candidate);run["failed"].append(candidate)
                run["timeline"].append({"minute":run["minutes"],"event":"Synthetic secondary disruption; investigate dependent service.","asset":candidate,"category":"alert"});break
    if set(run["spec"]["actions"])<=set(flags) or run["revision"]>=12:
        run["state"]="completed"
    return view(run)

def snapshot_based(run):
    """Runs on the user's own snapshot (the custom template and authored scenarios). Their topology is real
    input, so authored text must not be presented as a modelled fact about it (audit A14)."""
    return run.get("snapshot_based",run["template"]=="custom")

def derived_events(run,revision):
    """Events derived from the run's state. At revision 1 each dependent that the modelled outage takes down is
    named; when nothing depends on the failed assets, no dependent event is emitted. At revision 3 the authored
    text is shown as an exercise prompt, labelled as authored."""
    minute=run["minutes"]
    if revision==1:
        model=run["model"];names={a["asset_id"]:a.get("hostname",a["asset_id"]) for a in model["assets"]}
        result=core.impact(model["assets"],model["relationships"],run["failed"]) if run["failed"] else {"affected":[],"paths":{}}
        dependents=[a for a in result["affected"] if a not in run["failed"]]
        return [{"minute":minute,"event":"Modelled impact: dependent "+names.get(a,a)+" is down ("+" → ".join(names.get(x,x) for x in result["paths"][a])+").","asset":a,"category":"state","derived":True} for a in dependents[:20]]
    text=run["spec"]["events"][1] if len(run["spec"].get("events",[]))>1 else ""
    return [{"minute":minute,"event":"Exercise prompt (authored, not a modelled fact): "+text,"category":"prompt","authored":True}] if text else []

def competency(runs,actor):
    completed=[r for r in runs if r["actor"]==actor and r["state"]=="completed" and not r.get("team")]
    values={d:round(sum(max(0,r["scores"][d]-r.get("penalties",{}).get(d,0)) for r in completed)/len(completed)) if completed else None for d in DIMENSIONS}
    return {"completed":len(completed),"dimensions":values,"limitations":"Internal authored exercise scores, not a validated professional certification."}
