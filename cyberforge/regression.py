"""Snapshot regression gates and persistent scheduled checks."""
from datetime import datetime,timezone,timedelta
from . import resilience

def evaluate(p,plan):
    a=p["snapshots"].get(plan["baseline"]);b=p["snapshots"].get(plan["candidate"])
    if a is None or b is None: raise ValueError("Snapshot missing")
    results=[]
    for asset in plan["failures"]:
        c=resilience.compare(a,b,[asset],[])
        delta=c["availability_delta"]
        results.append({"asset":asset,"baseline":c["baseline"]["availability"],"candidate":c["candidate"]["availability"],"delta":delta,"passed":delta is not None and delta>=-plan["max_drop"] and c["candidate"]["availability"]>=plan["min_availability"]})
    return {"passed":all(x["passed"] for x in results),"cases":results,"method":"Modeled single-failure gate, same asset IDs and weights; noncomparable designs fail closed."}
def execute(p,plan,now):
    result=evaluate(p,plan)|{"at":now.isoformat()}
    plan.setdefault("history",[]).append(result)
    del plan["history"][:-20]
    plan["next_at"]=(now+timedelta(minutes=plan["interval_minutes"])).isoformat()
    return result
def tick(p,now):
    for plan in p.get("regression_plans",[]):
        if plan["enabled"] and datetime.fromisoformat(plan["next_at"])<=now:
            try: execute(p,plan,now)
            except ValueError as e:
                plan.setdefault("history",[]).append({"passed":False,"error":str(e),"at":now.isoformat()})
                del plan["history"][:-20]
                plan["next_at"]=(now+timedelta(minutes=plan["interval_minutes"])).isoformat()
