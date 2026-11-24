"""Provision one selected benign scenario in a disposable dedicated kind cluster."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import uuid
import tempfile
import re
from .core import normalize

ROOT=Path(__file__).resolve().parent.parent
def manifest(scenario, label):
    assets=normalize(scenario["assets"])
    if len(assets)>12:
        raise ValueError("Live demo limit: 12 assets")
    ns="cyberforge-demo"
    items=[{"apiVersion":"v1","kind":"Namespace","metadata":{"name":ns,"labels":{"pod-security.kubernetes.io/enforce":"restricted","cyberforge-instance":label}}},
           {"apiVersion":"v1","kind":"ResourceQuota","metadata":{"name":"quota","namespace":ns},"spec":{"hard":{"pods":"12","requests.cpu":"600m","requests.memory":"192Mi","limits.cpu":"1200m","limits.memory":"384Mi"}}}]
    for i,a in enumerate(assets):
        name="asset-"+str(i)
        items.append({"apiVersion":"apps/v1","kind":"Deployment","metadata":{"name":name,"namespace":ns,"annotations":{"cyberforge.io/asset":a["id"]}},"spec":{"replicas":0 if a["id"] in scenario["initial_failures"] else 1,"selector":{"matchLabels":{"app":name}},"template":{"metadata":{"labels":{"app":name}},"spec":{"automountServiceAccountToken":False,"securityContext":{"runAsNonRoot":True,"runAsUser":10001,"seccompProfile":{"type":"RuntimeDefault"}},"containers":[{"name":"worker","image":"busybox:1.37","command":["sh","-c","while true; do echo synthetic-health-ok; sleep 15; done"],"securityContext":{"allowPrivilegeEscalation":False,"readOnlyRootFilesystem":True,"capabilities":{"drop":["ALL"]}},"resources":{"requests":{"cpu":"50m","memory":"16Mi"},"limits":{"cpu":"100m","memory":"32Mi"}}}]}}}})
    return {"apiVersion":"v1","kind":"List","items":items}

def run(args, **kwargs):
    subprocess.run(args,check=True,timeout=240,**kwargs)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["start","stop","status"])
    p.add_argument("--scenario",default="patch-storm")
    p.add_argument("--confirm-dedicated-cluster",action="store_true")
    args=p.parse_args()
    if not args.confirm_dedicated_cluster:
        p.error("Explicit dedicated cluster confirmation required")
    if os.environ.get("CYBERFORGE_RUNTIME")=="orbstack":
        from . import orbstack
        if args.action=="start":
            orbstack.start(args.scenario)
        elif args.action=="stop":
            orbstack.stop()
        else:
            print(json.dumps(orbstack.workloads(),indent=2))
        return
    folder=Path.home()/".cyberforge"
    folder.mkdir(mode=0o700,exist_ok=True)
    state=folder/"runtime.json"
    config=folder/"lab.kubeconfig"
    if args.action!="start":
        data=json.loads(state.read_text())
        name=data["cluster"]
        if not re.fullmatch(r"cf-lab-[0-9a-f]{12}",name):
            raise ValueError("Invalid managed cluster identity")
        if args.action=="stop":
            run(["kind","delete","cluster","--name",name])
            config.unlink(missing_ok=True)
            state.unlink()
        else:
            run(["kubectl","--kubeconfig",str(config),"--context","kind-"+name,"-n","cyberforge-demo","get","deploy,pods"])
        return
    if not args.scenario.isascii() or not all(c.isalnum() or c=="-" for c in args.scenario):
        p.error("Invalid scenario ID")
    scenario=json.loads((ROOT/"scenarios"/(args.scenario+".json")).read_text())
    name="cf-lab-"+uuid.uuid4().hex[:12]
    spec=manifest(scenario,name)
    fd=os.open(state,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w") as f:
        json.dump({"cluster":name,"scenario":args.scenario},f)
    try:
        run(["kind","create","cluster","--name",name,"--kubeconfig",str(config),"--wait","120s"])
        config.chmod(0o600)
        base=["kubectl","--kubeconfig",str(config),"--context","kind-"+name]
        run(base+["create","namespace","cyberforge-demo"])
        run(base+["label","namespace","cyberforge-demo","pod-security.kubernetes.io/enforce=restricted"])
        values={"assets":[{"id":a["id"],"failed":a["id"] in scenario["initial_failures"]} for a in normalize(scenario["assets"])]}
        with tempfile.NamedTemporaryFile(mode="w",suffix=".json") as f:
            json.dump(values,f)
            f.flush()
            run(["helm","--kubeconfig",str(config),"--kube-context","kind-"+name,"upgrade","--install","cyberforge-lab",str(ROOT/"charts"/"lab"),"--namespace","cyberforge-demo","-f",f.name,"--wait","--timeout","3m"])
    except (OSError,subprocess.SubprocessError):
        # Preserve state if cleanup fails so the user can retry stop.
        run(["kind","delete","cluster","--name",name])
        config.unlink(missing_ok=True)
        state.unlink()
        raise
if __name__=="__main__":
    main()
