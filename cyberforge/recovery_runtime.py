"""Controller-only synthetic deployments. No user-controlled image or command."""
import os
import re
from . import service_lab, range_runtime

def client():
    from kubernetes import client, config
    config.load_incluster_config()
    return client.AppsV1Api()

def labels(run):
    if not re.fullmatch(r"[a-f0-9]{32}",run["id"]): raise ValueError("Invalid run ID")
    return {"cyberforge.io/lab":"true","cyberforge.io/run":run["id"]}

def manifest(run,index,asset,backend_ip=None):
    tags=labels(run)|{"cyberforge.io/slot":str(index)}
    name="cf-"+run["id"]+"-"+str(index)
    profile=service_lab.profile(asset)
    result={"apiVersion":"apps/v1","kind":"Deployment","metadata":{"name":name,"labels":tags},
        "spec":{"replicas":0 if asset["asset_id"] in run["failed"] else 1,"selector":{"matchLabels":tags},
        "template":{"metadata":{"labels":tags},"spec":{"automountServiceAccountToken":False,"securityContext":{"runAsNonRoot":True,"runAsUser":10001,"seccompProfile":{"type":"RuntimeDefault"}},
        "containers":[{"name":"synthetic","image":os.environ["CYBERFORGE_LAB_IMAGE"],"imagePullPolicy":"IfNotPresent","command":["python","-m","cyberforge.service_lab","--profile",profile],
        "ports":[{"containerPort":8080}],"readinessProbe":{"httpGet":{"path":"/health","port":8080},"periodSeconds":5,"timeoutSeconds":2},"livenessProbe":{"httpGet":{"path":"/health","port":8080},"periodSeconds":15,"timeoutSeconds":2},
        "resources":{"requests":{"cpu":"25m","memory":"32Mi"},"limits":{"cpu":"100m","memory":"64Mi"}},
        "securityContext":{"allowPrivilegeEscalation":False,"readOnlyRootFilesystem":True,"capabilities":{"drop":["ALL"]}}}]}}}}

    if backend_ip and asset["asset_id"]=="gateway":
        c=result["spec"]["template"]["spec"]["containers"][0]
        c["command"]+=["--peer",backend_ip]
        c["livenessProbe"]["httpGet"]["path"]="/live"
    return result

def reconcile(run,api=None):
    from kubernetes.client.exceptions import ApiException
    api=api or client(); ns=os.environ["CYBERFORGE_LAB_NAMESPACE"]; observed={}
    labels(run)  # validate ID before creating any range resource
    connected=range_runtime.enabled(run)
    backend_ip=range_runtime.ensure(run,ns) if connected else None
    for i,asset in enumerate(run["spec"]["assets"]):
        body=manifest(run,i,asset,backend_ip); name=body["metadata"]["name"]; desired=body["spec"]["replicas"]
        try: d=api.read_namespaced_deployment(name,ns,_request_timeout=5)
        except ApiException as e:
            if e.status!=404: raise
            try: api.create_namespaced_deployment(ns,body,_request_timeout=5)
            except ApiException as conflict:
                if conflict.status!=409: raise
            observed[asset["asset_id"]]={"desired":desired,"ready":None,"converged":False}
            continue
        if any((d.metadata.labels or {}).get(k)!=v for k,v in body["metadata"]["labels"].items()): raise ValueError("Deployment ownership mismatch")
        if d.spec.replicas!=desired:
            api.patch_namespaced_deployment_scale(name,ns,{"spec":{"replicas":desired}},_request_timeout=5)
            observed[asset["asset_id"]]={"desired":desired,"ready":None,"converged":False}
            continue
        ready=d.status.ready_replicas or 0
        expected=0 if connected and asset["asset_id"]=="gateway" and "backend" in run["failed"] else desired
        observed[asset["asset_id"]]={"desired":desired,"ready":ready,"expected_ready":expected,"converged":ready==expected and (d.status.replicas or 0)==desired}
    for asset in run["spec"]["assets"]:
        observed[asset["asset_id"]]["profile"]=service_lab.profile(asset)
    if observed!=run.get("observed"):
        from datetime import datetime,timezone
        telemetry=run.setdefault("readiness_history",[])
        telemetry.append({"at":datetime.now(timezone.utc).isoformat(),"observed":observed})
        del telemetry[:-30]
    run["observed"]=observed
    run["state"]="ready" if all(v["converged"] for v in observed.values()) else "provisioning"

def cleanup(run,api=None):
    from kubernetes.client.exceptions import ApiException
    api=api or client();ns=os.environ["CYBERFORGE_LAB_NAMESPACE"]
    for i,asset in enumerate(run["spec"]["assets"]):
        body=manifest(run,i,asset); name=body["metadata"]["name"]
        try:
            d=api.read_namespaced_deployment(name,ns,_request_timeout=5)
            if any((d.metadata.labels or {}).get(k)!=v for k,v in body["metadata"]["labels"].items()): raise ValueError("Deployment ownership mismatch")
            api.delete_namespaced_deployment(name,ns,propagation_policy="Background",_request_timeout=5)
        except ApiException as e:
            if e.status!=404: raise
    if range_runtime.enabled(run): range_runtime.cleanup(run,ns)
    run["cleaned"]=True
