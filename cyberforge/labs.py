"""Only fixed benign training workloads; no user-controlled commands or images."""
import os
TEMPLATES = {
    "patch-storm": {"title": "Patch Storm", "question": "Which approach minimizes disruption?", "choices": ["Patch all simultaneously", "Validate dependencies, stage and verify each wave", "Ignore critical services"], "correct": 1, "debrief": "Stage patching, verify health and preserve redundant peers."},
    "endpoint-containment": {"title": "Endpoint containment", "question": "How do you contain a suspicious endpoint?", "choices": ["Delete evidence", "Disable all enterprise services", "Isolate the affected endpoint and preserve evidence"], "correct": 2, "debrief": "Target containment and preserve evidence while checking dependencies."},
    "dmz-outage": {"title":"DMZ service outage","question":"What should you verify before restoring the service?","choices":["Restart every host","Dependency paths, health checks and controlled recovery","Remove network boundaries"],"correct":1,"debrief":"Use dependency evidence and restore incrementally."},
    "phishing-triage": {"title":"Phishing triage","question":"How do you validate the suspicious message?","choices":["Open the attachment","Forward to everyone","Preserve the original and inspect headers and indicators offline"],"correct":2,"debrief":"Keep the original message and scope affected identities."},
    "malware-triage": {"title":"Malware triage","question":"What is the initial defensive response?","choices":["Execute the sample on the host","Isolate the affected system and preserve evidence","Wipe all enterprise endpoints"],"correct":1,"debrief":"Contain selectively and preserve evidence; do not execute unknown samples."},
}
def controller_mode():
    return os.getenv("CYBERFORGE_LAB_MODE") == "controller"

def public_templates():
    return {k: {x:y for x,y in v.items() if x not in ("correct","debrief")} for k,v in TEMPLATES.items()}

def kube():
    from kubernetes import client, config
    config.load_incluster_config()
    return client.BatchV1Api()

def start(run):
    if os.getenv("CYBERFORGE_LAB_MODE", "local") not in ("kubernetes","controller"):
        return {"mode": "local", "state": "ready", "job": None}
    namespace = os.environ["CYBERFORGE_LAB_NAMESPACE"]
    image = os.environ["CYBERFORGE_LAB_IMAGE"]
    name = "cf-" + run
    container = {"name":"exercise","image":image,"imagePullPolicy":"IfNotPresent","command":["python","-c","print('Synthetic defensive exercise evidence; no live malware')"],
                 "resources":{"requests":{"cpu":"25m","memory":"32Mi"},"limits":{"cpu":"100m","memory":"64Mi"}},
                 "securityContext":{"allowPrivilegeEscalation":False,"readOnlyRootFilesystem":True,"runAsNonRoot":True,"runAsUser":10001,"capabilities":{"drop":["ALL"]}}}
    manifest = {"apiVersion":"batch/v1","kind":"Job","metadata":{"name":name,"labels":{"cyberforge.io/lab":"true"}},
                "spec":{"backoffLimit":0,"activeDeadlineSeconds":60,"ttlSecondsAfterFinished":300,"template":{"metadata":{"labels":{"cyberforge.io/lab":"true"}},
                "spec":{"restartPolicy":"Never","automountServiceAccountToken":False,"securityContext":{"seccompProfile":{"type":"RuntimeDefault"}},"containers":[container]}}}}
    from kubernetes.client.exceptions import ApiException
    try: kube().create_namespaced_job(namespace, manifest, _request_timeout=10)
    except ApiException as e:
        if e.status != 409: raise
    return {"mode":"kubernetes","state":"provisioning","job":name}

def status(run):
    if not run.get("job") or run["state"] in ("completed","stopped"):
        return run["state"]
    from kubernetes.client.exceptions import ApiException
    try:
        job = kube().read_namespaced_job_status(run["job"], os.environ["CYBERFORGE_LAB_NAMESPACE"], _request_timeout=10)
        if job.status.succeeded: return "ready"
        if job.status.failed: return "failed"
        return "provisioning"
    except ApiException as e:
        if e.status == 404: return "expired"
        raise

def stop(run):
    if run.get("job"):
        from kubernetes.client.exceptions import ApiException
        try:
            kube().delete_namespaced_job(run["job"], os.environ["CYBERFORGE_LAB_NAMESPACE"], propagation_policy="Background", _request_timeout=10)
        except ApiException as e:
            if e.status != 404: raise
