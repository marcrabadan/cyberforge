"""End-to-end recovery through the real Kubernetes controller, on a disposable deployment."""
import json,os,subprocess,time
import httpx

def main():
    context=os.environ["CF_VERIFY_CONTEXT"];ns=os.environ["CF_VERIFY_LAB_NAMESPACE"]
    client=httpx.Client(base_url="http://127.0.0.1:18000/api",headers={"Authorization":"Bearer "+os.environ["CYBERFORGE_TOKEN"]},timeout=15)
    def req(method,path,**kwargs):
        r=client.request(method,path,**kwargs);r.raise_for_status();return r.json()
    project=req("POST","/projects",json={"name":"Controller smoke"})["id"]
    base="/projects/"+project+"/recovery"
    for template in ("service-continuity","connected-range"):
        exercise(req,base,context,ns,template)
    concurrent_ranges(req,base,context,ns)

def exercise(req,base,context,ns,template):
    run=req("POST",base,json={"template":template})
    assert run["mode"]=="kubernetes",run
    url=base+"/"+run["id"]
    def poll(predicate,seconds=180):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            r=req("GET",url)
            if predicate(r): return r
            time.sleep(3)
        raise AssertionError("Controller did not reach expected state: "+json.dumps(r))
    completed=False
    try:
        r=poll(lambda x:x["state"]=="ready")
        if template=="service-continuity":
            assert r["observed"]["dns"]["desired"]==0 and r["observed"]["dns"]["ready"]==0,r
        else:
            assert r["observed"]["backend"]["ready"]==0 and r["observed"]["gateway"]["desired"]==1 and r["observed"]["gateway"]["ready"]==0,r
        req("POST",url+"/change",json={"failed":[]})
        r=poll(lambda x:x["state"]=="ready" and all(v["ready"]==1 for v in x["observed"].values()))
        assert r["assessment"]["score"]==100,r
        if template=="service-continuity": assert {v["profile"] for v in r["observed"].values()}=={"http","dns","database","broker","identity"},r
        else: assert r["observed"]["gateway"]["ready"]==1,r
        if template=="connected-range":
            result=req("POST",url+"/finish")
            completed=True
            assert result["state"]=="completed" and result["score"]==100,result
        print("PASS: real Kubernetes workload reconciliation and protocol fixture readiness")
    finally:
        if completed:
            poll(lambda x:x["state"]=="completed" and x.get("cleaned"))
        else:
            req("POST",url+"/stop")
            poll(lambda x:x["state"]=="stopped")
    end=time.monotonic()+120
    while time.monotonic()<end:
        raw=subprocess.check_output(["kubectl","--context",context,"-n",ns,"get","deployments,pods,services,networkpolicies","-l","cyberforge.io/run="+run["id"],"-o","json"],text=True)
        if not json.loads(raw)["items"]:
            print("PASS: controller cleanup removes lab workloads and run networking");return
        time.sleep(3)
    raise AssertionError("Lab resources remained after stop")

def concurrent_ranges(req,base,context,ns):
    k=["kubectl","--context",context,"-n",ns]
    runs=[]
    def poll(url,predicate,seconds=180):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            row=req("GET",url)
            if predicate(row): return row
            time.sleep(3)
        raise AssertionError("Concurrent range did not converge")
    def ready(r):
        return r["state"]=="ready" and all(v["ready"]==1 for v in r["observed"].values())
    def get_pod(run,slot):
        rows=json.loads(subprocess.check_output(k+["get","pods","-l","cyberforge.io/run="+run+",cyberforge.io/slot="+slot,"-o","json"],text=True))["items"]
        live=[p for p in rows if not p["metadata"].get("deletionTimestamp") and p["status"].get("podIP")]
        assert len(live)==1,live
        return live[0]["metadata"]["name"],live[0]["status"]["podIP"]
    def probe(pod,ip):
        # Distinguish an exec error from a successful probe reporting denied connectivity.
        code="import socket,sys;\ntry:\n s=socket.create_connection((sys.argv[1],8080),2);s.close();print('ALLOWED')\nexcept OSError: print('BLOCKED')"
        return subprocess.check_output(k+["exec",pod,"--","python","-c",code,ip],text=True,timeout=15).strip()
    try:
        for _ in range(2):
            r=req("POST",base,json={"template":"connected-range"});runs.append(r["id"])
            url=base+"/"+r["id"]
            poll(url,lambda x:x["state"]=="ready")
            req("POST",url+"/change",json={"failed":[]})
        for rid in runs: poll(base+"/"+rid,ready)
        # A controller restart must preserve both runs and reconcile a subsequent change.
        control=["kubectl","--context",context,"-n","cf-controller-api"]
        subprocess.check_call(control+["rollout","restart","deployment/cyberforge-controller"])
        subprocess.check_call(control+["rollout","status","deployment/cyberforge-controller","--timeout=120s"])
        gateways=[get_pod(r,"1")[0] for r in runs]
        backends=[get_pod(r,"0")[1] for r in runs]
        for i in range(2):
            assert probe(gateways[i],backends[i])=="ALLOWED","Own range positive control failed"
            assert probe(gateways[i],backends[1-i])=="BLOCKED","Cross-range traffic allowed"
        url=base+"/"+runs[0]
        checkpoint=req("POST",url+"/checkpoints",json={"label":"Recovered"})
        cid=checkpoint["checkpoints"][-1]["id"]
        req("POST",url+"/checkpoints/initial/restore")
        poll(url,lambda x:x["state"]=="ready" and x["observed"]["gateway"]["ready"]==0)
        poll(base+"/"+runs[1],ready)
        req("POST",url+"/checkpoints/"+cid+"/restore")
        poll(url,ready)
        print("PASS: concurrent ranges isolated; controller restart, reset and restoration verified")
    finally:
        for rid in runs:
            url=base+"/"+rid
            req("POST",url+"/stop")
            poll(url,lambda x:x["state"]=="stopped")
        end=time.monotonic()+120
        while time.monotonic()<end:
            remaining=[]
            for rid in runs:
                remaining.extend(json.loads(subprocess.check_output(k+["get","deployments,pods,services,networkpolicies","-l","cyberforge.io/run="+rid,"-o","json"],text=True))["items"])
            if not remaining: break
            time.sleep(3)
        else: raise AssertionError("Concurrent range resources remain")

if __name__=="__main__": main()
