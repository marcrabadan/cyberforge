"""Bounded routine-read benchmark against a caller-authorized disposable deployment."""
import argparse,asyncio,json,os,time,math
import httpx
async def run(a):
    headers={"Authorization":"Bearer "+os.environ["CYBERFORGE_TOKEN"]}
    async with httpx.AsyncClient(base_url=a.url,headers=headers,timeout=20,limits=httpx.Limits(max_connections=a.users,max_keepalive_connections=a.users)) as client:
        warm=await client.get("/api/projects");warm.raise_for_status()
        elapsed=[]; errors=0
        async def worker():
            nonlocal errors
            for _ in range(a.requests):
                start=time.monotonic()
                try:
                    r=await client.get("/api/projects")
                    if r.status_code!=200: errors+=1
                except httpx.HTTPError: errors+=1
                elapsed.append((time.monotonic()-start)*1000)
        start=time.monotonic()
        await asyncio.gather(*(worker() for _ in range(a.users)))
        duration=time.monotonic()-start
        p95=sorted(elapsed)[math.ceil(.95*len(elapsed))-1]
        print(json.dumps({"users":a.users,"requests":len(elapsed),"errors":errors,"p95_ms":round(p95,2),"requests_per_second":round(len(elapsed)/duration,2),"endpoint":"/api/projects","threshold_ms":a.p95_ms}))
        return 0 if errors==0 and p95<=a.p95_ms else 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--url",default="http://127.0.0.1:8000");p.add_argument("--users",type=int,default=20);p.add_argument("--requests",type=int,default=3);p.add_argument("--p95-ms",type=int,default=2000)
    a=p.parse_args()
    if not 1<=a.users<=100 or not 1<=a.requests<=20: p.error("Bounds: users 1–100, requests 1–20")
    raise SystemExit(asyncio.run(run(a)))
