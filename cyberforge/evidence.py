"""Triage supplied evidence, never execute samples or visit URLs."""
from email import policy
from email.parser import Parser
import hashlib
import re

def email_triage(raw):
    if not isinstance(raw,str) or len(raw)>200000:
        raise ValueError("Expected email text under 200k characters")
    msg=Parser(policy=policy.default).parsestr(raw)
    signals=[]
    if msg.get("Reply-To") and str(msg.get("Reply-To"))!=str(msg.get("From")):
        signals.append("Reply-To differs from From; verify sender identity")
    for part in msg.walk():
        filename=part.get_filename() or ""
        if re.search(r"\.(exe|js|vbs|scr|bat|cmd|ps1)$",filename,re.I):
            signals.append("Potentially risky attachment extension: "+filename)
    if re.search(r"https?://",raw,re.I):
        signals.append("Links present; inspect safely without visiting")
    return {"subject":str(msg.get("Subject","")),"signals":signals,"verdict":"manual review required","note":"Header claims are untrusted; no SPF/DKIM verification or spam classification performed."}

def behavior_triage(events):
    if not isinstance(events,list) or len(events)>1000 or not all(isinstance(e,dict) for e in events):
        raise ValueError("Expected event object list")
    kinds={"unexpected_process":"Review process ancestry","file_change":"Verify file integrity","outbound_connection":"Review network evidence","persistence":"Review persistence evidence"}
    signals=[{"index":i,"signal":kinds[e["type"]]} for i,e in enumerate(events) if isinstance(e.get("type"),str) and e["type"] in kinds]
    return {"signals":signals,"verdict":"unverified behavioral evidence; not malware classification"}
