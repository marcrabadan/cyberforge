"""Searchable synthetic timeline and attributed evidence notes."""
import hashlib
import json
from datetime import timezone
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, AwareDatetime
from collections import Counter

def events(run):
    rows=[{"id":hashlib.sha256((run["id"]+":"+str(i)).encode()).hexdigest()[:20],"minute":e["minute"],"asset":e.get("asset",run["target"]),"category":e.get("category","decision" if e.get("action") else "context"),"message":e["event"],"actor":e.get("actor","simulation"),"technique":e.get("technique",""),"synthetic":True} for i,e in enumerate(run["timeline"])]
    for e in rows: e["source"]="simulation"
    return rows+run.get("imported_events",[])

def search(run,query="",category="",asset="",source=""):
    all_rows=events(run);q=query.casefold()
    rows=[e for e in all_rows if (not source or e["source"]==source) and (not category or e["category"]==category) and (not asset or e["asset"]==asset) and (not q or q in " ".join(str(e[k]) for k in ("asset","message","actor","technique")).casefold())]
    return {"events":rows,"total":len(all_rows),"matched":len(rows),"by_asset":dict(Counter(e["asset"] for e in rows)),"by_category":dict(Counter(e["category"] for e in rows)),"notes":run.get("investigation_notes",[]),"limitations":"Simulation events and operator-imported evidence are distinct. Imported origin is unverified; hashes identify normalized records, not original file authenticity."}

def note(run,event_ids,text,actor,created):
    known={e["id"] for e in events(run)}
    if not set(event_ids)<=known or len(set(event_ids))!=len(event_ids): raise ValueError("Unknown or duplicate evidence event")
    if not text.strip(): raise ValueError("Conclusion required")
    notes=run.setdefault("investigation_notes",[])
    if len(notes)>=50: raise ValueError("Note limit reached")
    entry={"event_ids":event_ids,"conclusion":text.strip(),"actor":actor,"created":created}
    notes.append(entry);return entry

class ImportedEvent(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    timestamp: AwareDatetime
    asset: str=Field(min_length=1,max_length=64)
    category: Literal["alert","context","control","decision"]
    message: str=Field(min_length=1,max_length=1000)
    outcome: Literal["success","failure","unknown"]="unknown"

def ingest(run,records,actor,created):
    rows=run.setdefault("imported_events",[])
    known={e["id"] for e in rows}
    added=[]
    for raw in records:
        e=ImportedEvent.model_validate(raw)
        normalized=e.model_dump(mode="json")
        normalized["timestamp"]=e.timestamp.astimezone(timezone.utc).isoformat()
        digest=hashlib.sha256(json.dumps(normalized,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        ident="import-"+digest
        if ident in known: continue
        known.add(ident)
        added.append({**normalized,"id":ident,"minute":None,"actor":actor,"technique":"","source":"imported-unverified","synthetic":None,"imported_at":created,"sha256":digest})
    if len(rows)+len(added)>1000: raise ValueError("Imported evidence limit reached")
    rows.extend(added)
    return {"added":len(added),"duplicates":len(records)-len(added),"total":len(rows)}
