"""Manage only uniquely named, ownership-checked lab namespaces in OrbStack."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import uuid
from .core import normalize, simulate

ROOT=Path(__file__).resolve().parent.parent
CONTEXT="orbstack"

def state_path():
    return Path.home()/".cyberforge"/"orbstack-runtime.json"

def read_state():
    p=state_path()
    if not p.exists():
        return None
    data=json.loads(p.read_text())
    if not re.fullmatch(r"cf-lab-[0-9a-f]{12}",data["namespace"]) or data["cluster"]!=CONTEXT or data["owner"]!=data["namespace"][7:]:
        raise ValueError("Invalid OrbStack lab state")
    return data

def kubectl(*args):
    return ["kubectl","--context",CONTEXT,*args]

def helm(*args):
    return ["helm","--kube-context",CONTEXT,*args]

def run(args):
    subprocess.run(args,check=True,timeout=240)

def namespace_info(namespace):
    result=subprocess.run(kubectl("get","namespace",namespace,"--ignore-not-found","-o","json","--request-timeout=10s"),check=True,capture_output=True,text=True,timeout=15)
    return json.loads(result.stdout) if result.stdout.strip() else None

def check_owned(data):
    info=namespace_info(data["namespace"])
    if info is None:
        return False
    if info["metadata"].get("labels",{}).get("cyberforge.io/owner")!=data["owner"]:
        raise ValueError("Namespace ownership mismatch; refusing operation")
    return True

def stop():
    data=read_state()
    if not data:
        return
    if check_owned(data):
        run(kubectl("delete","namespace",data["namespace"],"--wait=true","--timeout=180s"))
    state_path().unlink(missing_ok=True)

def start(scenario_id):
    if not re.fullmatch(r"[a-z0-9-]{1,64}",scenario_id):
        raise ValueError("Invalid scenario ID")
    s=json.loads((ROOT/"scenarios"/(scenario_id+".json")).read_text())
    assets=normalize(s["assets"])
    simulate(assets,s["initial_failures"])
    if len(assets)>12:
        raise ValueError("Maximum 12 live assets")
    owner=uuid.uuid4().hex[:12]
    ns="cf-lab-"+owner
    data={"cluster":CONTEXT,"namespace":ns,"owner":owner,"scenario":scenario_id}
    p=state_path()
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w") as f:
        json.dump(data,f)
    spec={"apiVersion":"v1","kind":"Namespace","metadata":{"name":ns,"labels":{"cyberforge.io/owner":owner,"pod-security.kubernetes.io/enforce":"restricted"}}}
    try:
        with tempfile.TemporaryDirectory() as d:
            manifest=Path(d)/"namespace.json"
            manifest.write_text(json.dumps(spec))
            run(kubectl("create","-f",str(manifest)))
            values=Path(d)/"values.json"
            values.write_text(json.dumps({"assets":[{"id":a["id"],"failed":a["id"] in s["initial_failures"]} for a in assets]}))
            run(helm("install","cyberforge-lab",str(ROOT/"charts"/"lab"),"--namespace",ns,"-f",str(values),"--wait","--timeout","3m"))
    except (OSError,subprocess.SubprocessError):
        # Retain state if cleanup fails. Never delete a namespace without ownership.
        stop()
        raise

def workloads():
    data=read_state()
    if not data or not check_owned(data):
        return []
    result=subprocess.run(kubectl("-n",data["namespace"],"get","deploy","-o","json","--request-timeout=5s"),check=True,capture_output=True,text=True,timeout=10)
    return [{"asset":d["metadata"].get("annotations",{}).get("cyberforge.io/asset","unknown"),"name":d["metadata"]["name"],"desired":d["spec"].get("replicas",0),"ready":d.get("status",{}).get("readyReplicas",0)} for d in json.loads(result.stdout)["items"]]
