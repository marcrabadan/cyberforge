"""Server-owned, deterministic decision exercises. No real-world execution."""
import secrets
import threading
import time

class Missions:
    def __init__(self, catalog):
        self.catalog=catalog
        self.sessions={}
        self.lock=threading.Lock()

    def start(self, scenario):
        spec=self.catalog[scenario]
        with self.lock:
            now=time.monotonic()
            self.sessions={k:v for k,v in self.sessions.items() if now-v["created"]<3600}
            if len(self.sessions)>=32:
                raise ValueError("Too many active missions")
            token=secrets.token_urlsafe(24)
            self.sessions[token]={"spec":spec,"step":0,"score":0,"history":[],"created":now}
            return self.view(token)

    def view(self, token):
        s=self.sessions[token]
        stages=s["spec"]["stages"]
        i=s["step"]
        result={"session":token,"title":s["spec"]["title"],"step":i,"total":len(stages),"history":list(s["history"]),"finished":i==len(stages)}
        if i<len(stages):
            stage=stages[i]
            result.update({"evidence":stage["evidence"],"question":stage["question"],"choices":[{"id":x["id"],"label":x["label"]} for x in stage["choices"]]})
        else:
            result["score"]=round(100*s["score"]/sum(max(c["points"] for c in st["choices"]) for st in stages))
        return result

    def decide(self, token, step, choice):
        with self.lock:
            s=self.sessions[token]
            if time.monotonic()-s["created"]>=3600:
                del self.sessions[token]
                raise ValueError("Mission expired")
            if type(step) is not int or step!=s["step"] or step>=len(s["spec"]["stages"]):
                raise ValueError("Stale or completed mission")
            stage=s["spec"]["stages"][step]
            selected=next((c for c in stage["choices"] if c["id"]==choice),None)
            if selected is None:
                raise ValueError("Unknown decision")
            s["score"]+=selected["points"]
            s["history"].append({"decision":selected["label"],"consequence":selected["feedback"]})
            s["step"]+=1
            return self.view(token)

def validate(spec):
    if not isinstance(spec["stages"],list) or not 1<=len(spec["stages"])<=30:
        raise ValueError("Invalid mission stages")
    for stage in spec["stages"]:
        choices=stage["choices"]
        if len(choices)<2 or len({c["id"] for c in choices})!=len(choices):
            raise ValueError("Invalid choices")
        if any(type(c["points"]) is not int or not 0<=c["points"]<=10 for c in choices) or max(c["points"] for c in choices)==0:
            raise ValueError("Invalid scoring")
    return spec
