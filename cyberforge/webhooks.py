"""Operator-configured HTTPS delivery, consent per project, bounded persistent outbox."""
import hashlib,hmac,json,os
from datetime import datetime,timezone,timedelta
from urllib.parse import urlsplit
from urllib.request import build_opener,ProxyHandler,Request
from uuid import uuid4
from . import core,settings,store
from .mentor import NoRedirect

def configuration():
    raw=os.getenv("CYBERFORGE_WEBHOOKS_JSON","")
    if not raw: return {}
    values=json.loads(raw)
    if not isinstance(values,dict) or not 1<=len(values)<=100: raise ValueError("Invalid webhook configuration")
    for tenant,value in values.items():
        if not core.valid_id(tenant) or not isinstance(value,dict) or set(value)!={"url","secret"}: raise ValueError("Invalid webhook tenant configuration")
        url,secret=value["url"],value["secret"]
        if not isinstance(url,str) or not settings.https_url(url) or urlsplit(url).query or len(url)>500 or not isinstance(secret,str) or not 32<=len(secret)<=200 or any(ord(c)<33 or ord(c)>126 for c in secret): raise ValueError("Webhook requires approved HTTPS URL and strong signing secret")
    return values

def enqueue(p,kind,ref,now):
    if not p.get("webhook_enabled"): return
    rows=p.setdefault("webhook_outbox",[])
    # Preserve pending events; evict only oldest terminal entries.
    if len(rows)>=100:
        terminal=next((x for x in rows if x["status"] in ("sent","failed","cancelled")),None)
        if terminal: rows.remove(terminal)
        else:
            p["webhook_overflow"]=p.get("webhook_overflow",0)+1
            return
    eid=uuid4().hex;at=now.isoformat()
    rows.append({"id":eid,"kind":kind,"ref":ref,"created":at,"status":"pending","attempts":0,"next_at":at})

def claim(p,now):
    if not p.get("webhook_enabled"): return None
    tenant=p.get("tenant","default")
    if tenant not in configuration(): return None
    for row in p.get("webhook_outbox",[]):
        if row["status"] not in ("pending","sending") or datetime.fromisoformat(row["next_at"])>now: continue
        if row["attempts"]>=5:
            row["status"]="failed";continue
        row.update(status="sending",attempts=row["attempts"]+1,next_at=(now+timedelta(minutes=5)).isoformat(),lease=uuid4().hex)
        return {"schema":"cyberforge/event/v1","id":row["id"],"type":row["kind"],"project":p["id"],"reference":row["ref"],"created":row["created"]},row["lease"],tenant
    return None

def send(event,config):
    body=json.dumps(event,separators=(",",":"),sort_keys=True).encode()
    timestamp=str(int(datetime.now(timezone.utc).timestamp()))
    signature=hmac.new(config["secret"].encode(),timestamp.encode()+b"."+body,hashlib.sha256).hexdigest()
    request=Request(config["url"],data=body,headers={"Content-Type":"application/json","X-CyberForge-Event":event["id"],"X-CyberForge-Timestamp":timestamp,"X-CyberForge-Signature":"sha256="+signature},method="POST")
    try:
        with build_opener(ProxyHandler({}),NoRedirect()).open(request,timeout=5) as r:
            return 200<=r.status<300
    except (OSError,ValueError): return False

def deliver_project(pid,now=None):
    now=now or datetime.now(timezone.utc)
    selected=store.change(pid,lambda p:claim(p,now))
    if not selected: return False
    event,lease,tenant=selected
    config=configuration().get(tenant)
    ok=bool(config and send(event,config))
    def settle(p):
        row=next((x for x in p.get("webhook_outbox",[]) if x["id"]==event["id"] and x.get("lease")==lease),None)
        if not row or row["status"]!="sending": return []
        row.pop("lease",None)
        if ok: row["status"]="sent"
        elif row["attempts"]>=5: row["status"]="failed"
        else:
            row["status"]="pending"
            row["next_at"]=(now+timedelta(minutes=min(240,15*2**(row["attempts"]-1)))).isoformat()
        return ["webhook "+event["type"]+" "+row["status"]]
    store.change(pid,settle,system_audit=True)
    return True

def disable(p):
    for row in p.get("webhook_outbox",[]):
        if row["status"] in ("pending","sending"): row["status"]="cancelled"
