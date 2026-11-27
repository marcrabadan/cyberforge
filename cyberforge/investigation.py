"""Searchable synthetic timeline and attributed evidence notes."""
import hashlib
from collections import Counter

def events(run):
    return [{"id":hashlib.sha256((run["id"]+":"+str(i)).encode()).hexdigest()[:20],"minute":e["minute"],"asset":e.get("asset",run["target"]),"category":e.get("category","decision" if e.get("action") else "context"),"message":e["event"],"actor":e.get("actor","simulation"),"technique":e.get("technique",""),"synthetic":True} for i,e in enumerate(run["timeline"])]

def search(run,query="",category="",asset=""):
    all_rows=events(run);q=query.casefold()
    rows=[e for e in all_rows if (not category or e["category"]==category) and (not asset or e["asset"]==asset) and (not q or q in " ".join(str(e[k]) for k in ("asset","message","actor","technique")).casefold())]
    return {"events":rows,"total":len(all_rows),"matched":len(rows),"by_asset":dict(Counter(e["asset"] for e in rows)),"by_category":dict(Counter(e["category"] for e in rows)),"notes":run.get("investigation_notes",[]),"limitations":"Synthetic training events, not live SOC telemetry or verified indicators."}

def note(run,event_ids,text,actor,created):
    known={e["id"] for e in events(run)}
    if not set(event_ids)<=known or len(set(event_ids))!=len(event_ids): raise ValueError("Unknown or duplicate evidence event")
    if not text.strip(): raise ValueError("Conclusion required")
    notes=run.setdefault("investigation_notes",[])
    if len(notes)>=50: raise ValueError("Note limit reached")
    entry={"event_ids":event_ids,"conclusion":text.strip(),"actor":actor,"created":created}
    notes.append(entry);return entry
