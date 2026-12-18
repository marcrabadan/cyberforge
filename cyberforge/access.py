"""Operator-configured bearer principals; fail closed on invalid configuration."""
from functools import lru_cache
import hashlib
import hmac
import json
import os
from dataclasses import dataclass
from contextvars import ContextVar
from .core import valid_id
from . import settings, oidc

@dataclass(frozen=True)
class Principal:
    user: str
    tenant: str
    role: str
    global_admin: bool = False

current = ContextVar("principal", default=None)
operation = ContextVar("operation", default=None)

@lru_cache(maxsize=1)
def _validated_principals(raw):
    """Cache only operator configuration, never a request token or an auth decision."""
    records=json.loads(raw)
    if not isinstance(records,list) or not records or len(records)>1000:
        raise ValueError("Invalid principal configuration")
    principals={}
    for row in records:
        user,tenant,role,expected=(row[k] for k in ("user","tenant","role","sha256"))
        if (not valid_id(user) or not valid_id(tenant) or role not in ("admin","editor","viewer")
                or not isinstance(expected,str) or len(expected)!=64
                or any(c not in "0123456789abcdef" for c in expected) or expected in principals):
            raise ValueError("Invalid principal record")
        principals[expected]=Principal(user,tenant,role)
    return tuple(principals.items())

def authenticate(header):
    raw=os.getenv("CYBERFORGE_PRINCIPALS_JSON","")
    supplied=header.removeprefix("Bearer ") if header.startswith("Bearer ") else ""
    if settings.production() or os.getenv("CYBERFORGE_OIDC_ISSUER"):
        result=oidc.claims(supplied)
        if result is None: return None
        user,tenant,role=(result.get(k) for k in ("sub","cf_tenant","cf_role"))
        if not isinstance(user,str) or not 1<=len(user)<=200 or any(ord(c)<32 for c in user) or not isinstance(tenant,str) or not valid_id(tenant) or role not in ("admin","editor","viewer"):
            return None
        return Principal(user,tenant,role)
    if raw:
        found=None
        digest=hashlib.sha256(supplied.encode()).hexdigest()
        for expected,principal in _validated_principals(raw):
            if supplied and hmac.compare_digest(digest,expected):
                found=principal
        return found
    token=os.getenv("CYBERFORGE_TOKEN","")
    if len(token)<24: raise ValueError("Configure operator authentication")
    if supplied and hmac.compare_digest(supplied.encode(),token.encode()):
        return Principal("legacy-operator","default","admin",True)
    return None

def permits(principal, project):
    return principal.global_admin or project.get("tenant","default")==principal.tenant
