"""SEC-03 reference model: audit hash chain verified against an independently held checkpoint
(SECURITY_AND_ISOLATION §5.1 as corrected in Project Phase 3.1).

The chain alone proves order relative to a head. A verifier given only a restored prefix cannot
tell that a suffix existed. A checkpoint (tenant, seq, head digest), MAC'd with an anchor key that
the writer and backup operators cannot use, closes that gap up to the checkpoint interval.
"""
import hashlib
import hmac
import json


def link(prev, event):
    return hashlib.sha256(prev.encode() + json.dumps(event, sort_keys=True).encode()).hexdigest()


def chain(events, genesis="0" * 64):
    heads, h = [], genesis
    for e in events:
        h = link(h, e)
        heads.append(h)
    return heads


def checkpoint(anchor_key, tenant, seq, head):
    body = f"{tenant}|{seq}|{head}".encode()
    return {"tenant": tenant, "seq": seq, "head": head, "mac": hmac.new(anchor_key, body, hashlib.sha256).hexdigest()}


def verify(export_events, tenant, cp=None, anchor_key=None):
    heads = chain(export_events)
    if cp is None:
        return "UNANCHORED"          # integrity only relative to the export's own head
    body = f"{cp['tenant']}|{cp['seq']}|{cp['head']}".encode()
    if cp["tenant"] != tenant or not hmac.compare_digest(cp["mac"], hmac.new(anchor_key, body, hashlib.sha256).hexdigest()):
        return "INVALID_CHECKPOINT"
    if len(heads) < cp["seq"]:
        return "TRUNCATED"
    if heads[cp["seq"] - 1] != cp["head"]:
        return "FORKED"
    return "VERIFIED"
