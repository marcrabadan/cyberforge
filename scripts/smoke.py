#!/usr/bin/env python3
"""Exercise a running CyberForge instance over HTTP. Creates a synthetic project."""
import argparse
import json
import os
import time
from urllib.request import Request, urlopen
from uuid import uuid4

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--url",default="http://127.0.0.1:8000")
    parser.add_argument("--require-kubernetes",action="store_true")
    args=parser.parse_args()
    base=args.url.rstrip("/")
    token=os.environ["CYBERFORGE_TOKEN"]
    def request(path,method="GET",body=None):
        data=json.dumps(body).encode() if body is not None else None
        req=Request(base+path,data=data,method=method,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        with urlopen(req,timeout=15) as response:
            return json.load(response)
    if request("/health")["status"]!="ok": raise RuntimeError("Health check failed")
    project=request("/api/projects","POST",{"name":"Smoke "+uuid4().hex[:8]})
    prefix="/api/projects/"+project["id"]
    asset_csv="asset_id,type,hostname,zone,criticality\napp,server,smoke-app,dmz,5\ndb,server,smoke-db,data,5\n"
    rel_csv="source_id,target_id,relation_type\napp,db,depends_on\n"
    run=None
    def check(condition,message):
        if not condition: raise RuntimeError(message)
    try:
        for path,text in (("/assets/import",asset_csv),("/relationships/import",rel_csv)):
            preview=request(prefix+path,"POST",{"text":text,"commit":False})
            check(not preview["errors"],"CSV preview failed")
            check(request(prefix+path,"POST",{"text":text,"commit":True,"revision":preview["revision"]})["committed"],"CSV commit failed")
        snap=request(prefix+"/snapshots","POST")["id"]
        result=request(prefix+"/simulations","POST",{"snapshot_id":snap,"failed":["db"]})
        check(result["affected"]==["app","db"],"Dependency simulation failed")
        run=request(prefix+"/labs","POST",{"template":"dmz-outage","snapshot_id":snap,"target":"db"})
        url=prefix+"/labs/"+run["id"]
        end=time.monotonic()+120
        while run["state"] not in ("ready","failed","expired","stopped") and time.monotonic()<end:
            time.sleep(2)
            run=request(url)
        check(run["state"]=="ready","Lab not ready: "+run["state"])
        if args.require_kubernetes: check(run.get("mode")=="kubernetes" and bool(run.get("job")),"Expected a Kubernetes-backed lab")
        check(request(url+"/answer","POST",{"choice":1})["score"]==100,"Lab scoring failed")
        check(len(request(prefix+"/report")["labs"])==1,"Missing lab report")
        print("PASS: live HTTP inventory, simulation, lab, scoring and report. Synthetic project retained:",project["id"])
    finally:
        if run:
            request(prefix+"/labs/"+run["id"]+"/stop","POST")

if __name__=="__main__": main()
