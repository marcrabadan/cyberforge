"""Operator-configured bearer principals; fail closed on invalid configuration."""
import hashlib
import hmac
import json
import os
from dataclasses import dataclass
from contextvars import ContextVar
from .core import valid_id

@dataclass(frozen=True)
class Principal:
    user: str
    tenant: str
    role: str

current = ContextVar("principal", default=None)
operation = ContextVar("operation", default=None)

def authenticate(header):
    raw=os.getenv("CYBERFORGE_PRINCIPALS_JSON","")
    supplied=header.removeprefix("Bearer ") if header.startswith("Bearer ") else ""
    if raw:
        records=json.loads(raw)
        if not isinstance(records,list) or not records or len(records)>1000:
            raise ValueError("Invalid principal configuration")
        seen=set()
        found=None
        digest=hashlib.sha256(supplied.encode()).hexdigest()
        for row in records:
            user,tenant,role,expected=(row[k] for k in ("user","tenant","role","sha256"))
            if not valid_id(user) or not valid_id(tenant) or role not in ("admin","editor","viewer") or not isinstance(expected,str) or len(expected)!=64 or any(c not in "0123456789abcdef" for c in expected) or expected in seen:
                raise ValueError("Invalid principal record")
            seen.add(expected)
            if supplied and hmac.compare_digest(digest,expected):
                found=Principal(user,tenant,role)
        return found
    token=os.getenv("CYBERFORGE_TOKEN","")
    if len(token)<24: raise ValueError("Configure operator authentication")
    if supplied and hmac.compare_digest(supplied.encode(),token.encode()):
        return Principal("legacy-operator","default","admin")
    return None

def permits(principal, project):
    return principal.role=="admin" or project.get("tenant","default")==principal.tenant
