"""Snapshot regression gates and persistent scheduled checks."""
from datetime import datetime,timezone,timedelta
from . import resilience
import hashlib,json

def digest(snapshot):
    return hashlib.sha256(json.dumps(snapshot,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()

def evaluate(p,plan):
    a=p["snapshots"].get(plan["baseline"]);b=p["snapshots"].get(plan["candidate"])
    if a is None or b is None: raise ValueError("Snapshot missing")
    results=[]
    for asset in plan["failures"]:
        c=resilience.compare(a,b,[asset],[])
        delta=c["availability_delta"]
        results.append({"asset":asset,"baseline":c["baseline"]["availability"],"candidate":c["candidate"]["availability"],"delta":delta,"passed":delta is not None and delta>=-plan["max_drop"] and c["candidate"]["availability"]>=plan["min_availability"]})
    return {"project":p["id"],"plan":plan["id"],"baseline":plan["baseline"],"candidate":plan["candidate"],"baseline_sha256":digest(a),"candidate_sha256":digest(b),"passed":all(x["passed"] for x in results),"cases":results,"method":"Modeled single-failure gate, same asset IDs and weights; noncomparable designs fail closed."}
def execute(p,plan,now):
    result=evaluate(p,plan)|{"at":now.isoformat()}
    if not result["passed"]:
        from . import webhooks
        webhooks.enqueue(p,"regression.failed",plan["id"],now)
    plan.setdefault("history",[]).append(result)
    del plan["history"][:-20]
    plan["next_at"]=(now+timedelta(minutes=plan["interval_minutes"])).isoformat()
    return result
def tick(p,now):
    executed=0
    for plan in p.get("regression_plans",[]):
        if plan["enabled"] and datetime.fromisoformat(plan["next_at"])<=now:
            executed+=1
            try: execute(p,plan,now)
            except ValueError as e:
                plan.setdefault("history",[]).append({"passed":False,"error":str(e),"at":now.isoformat()})
                del plan["history"][:-20]
                plan["next_at"]=(now+timedelta(minutes=plan["interval_minutes"])).isoformat()
    return executed
