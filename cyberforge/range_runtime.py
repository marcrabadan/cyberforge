"""Fixed two-tier connected range with run-specific policies."""
from kubernetes import client
from kubernetes.client.exceptions import ApiException

def enabled(run): return run.get("spec",{}).get("id")=="connected-range"
def name(run): return "cf-"+run["id"]+"-backend"
def tags(run): return {"cyberforge.io/lab":"true","cyberforge.io/run":run["id"]}
def manifests(run):
    selector=tags(run)
    backend=selector|{"cyberforge.io/slot":"0"}
    gateway=selector|{"cyberforge.io/slot":"1"}
    port={"protocol":"TCP","port":8080}
    service={"apiVersion":"v1","kind":"Service","metadata":{"name":name(run),"labels":selector},"spec":{"selector":backend,"ports":[{"port":8080,"targetPort":8080}],"type":"ClusterIP"}}
    def policy(suffix,sel,ingress,egress):
        return {"apiVersion":"networking.k8s.io/v1","kind":"NetworkPolicy","metadata":{"name":name(run)+suffix,"labels":selector},"spec":{"podSelector":{"matchLabels":sel},"policyTypes":["Ingress","Egress"],"ingress":ingress,"egress":egress}}
    return service,policy("",backend,[{"from":[{"podSelector":{"matchLabels":gateway}}],"ports":[port]}],[]),policy("-egress",gateway,[],[{"to":[{"podSelector":{"matchLabels":backend}}],"ports":[port]}])

def ensure(run,ns):
    service,policy,out=manifests(run);core=client.CoreV1Api();net=client.NetworkingV1Api()
    def one(body,read,create):
        try: existing=read(body["metadata"]["name"],ns,_request_timeout=5)
        except ApiException as e:
            if e.status!=404: raise
            try: existing=create(ns,body,_request_timeout=5)
            except ApiException as conflict:
                if conflict.status!=409: raise
                existing=read(body["metadata"]["name"],ns,_request_timeout=5)
        if any((existing.metadata.labels or {}).get(k)!=v for k,v in tags(run).items()): raise ValueError("Range ownership mismatch")
        return existing
    svc=one(service,core.read_namespaced_service,core.create_namespaced_service)
    one(policy,net.read_namespaced_network_policy,net.create_namespaced_network_policy)
    one(out,net.read_namespaced_network_policy,net.create_namespaced_network_policy)
    return svc.spec.cluster_ip

def cleanup(run,ns):
    service,policy,out=manifests(run);core=client.CoreV1Api();net=client.NetworkingV1Api()
    for body,read,delete in [(policy,net.read_namespaced_network_policy,net.delete_namespaced_network_policy),(out,net.read_namespaced_network_policy,net.delete_namespaced_network_policy),(service,core.read_namespaced_service,core.delete_namespaced_service)]:
        n=body["metadata"]["name"]
        try:
            existing=read(n,ns,_request_timeout=5)
            if any((existing.metadata.labels or {}).get(k)!=v for k,v in tags(run).items()): raise ValueError("Range ownership mismatch")
            delete(n,ns,_request_timeout=5)
        except ApiException as e:
            if e.status!=404: raise
