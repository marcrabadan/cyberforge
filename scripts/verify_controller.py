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
        print("PASS: real Kubernetes workload reconciliation and protocol fixture readiness")
    finally:
        req("POST",url+"/stop")
        poll(lambda x:x["state"]=="stopped")
    end=time.monotonic()+120
    while time.monotonic()<end:
        raw=subprocess.check_output(["kubectl","--context",context,"-n",ns,"get","deployments,pods,services,networkpolicies","-l","cyberforge.io/run="+run["id"],"-o","json"],text=True)
        if not json.loads(raw)["items"]:
            print("PASS: controller stop removes actual lab deployments and pods");return
        time.sleep(3)
    raise AssertionError("Lab resources remained after stop")

if __name__=="__main__": main()
