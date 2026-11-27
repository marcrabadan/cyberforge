"""Production startup validation."""
import os
from urllib.parse import urlsplit

def production():
    return os.getenv("CYBERFORGE_ENV","development") == "production"

def https_url(value):
    p=urlsplit(value)
    return p.scheme=="https" and bool(p.hostname) and not p.username and not p.password and not p.fragment

def authoring_provider():
    url=os.getenv("CYBERFORGE_AUTHORING_URL","").strip()
    model=os.getenv("CYBERFORGE_AUTHORING_MODEL","").strip()
    token=os.getenv("CYBERFORGE_AUTHORING_TOKEN","")
    if not any((url,model,token)): return None
    if not (https_url(url) and urlsplit(url).path=="/api/chat" and not urlsplit(url).query and model and len(model)<=200 and token and not any(ord(c)<33 or ord(c)>126 for c in token)):
        raise ValueError("AI authoring provider requires a trusted HTTPS /api/chat URL, model and token")
    return url,model,token

def validate():
    if os.getenv("CYBERFORGE_ENV","development") not in ("development","production"):
        raise ValueError("Invalid CYBERFORGE_ENV")
    authoring_provider()
    if not production(): return
    from psycopg.conninfo import conninfo_to_dict
    dsn=os.getenv("CYBERFORGE_DATABASE_URL","")
    if not dsn or conninfo_to_dict(dsn).get("sslmode")!="verify-full":
        raise ValueError("Production requires PostgreSQL with sslmode=verify-full")
    for key in ("CYBERFORGE_OIDC_ISSUER","CYBERFORGE_OIDC_JWKS_URL"):
        if not https_url(os.getenv(key,"")): raise ValueError("Production requires HTTPS "+key)
    if not os.getenv("CYBERFORGE_OIDC_AUDIENCE","").strip(): raise ValueError("OIDC audience required")
    if os.getenv("CYBERFORGE_TOKEN") or os.getenv("CYBERFORGE_PRINCIPALS_JSON"):
        raise ValueError("Static operator tokens forbidden in production")
    if os.getenv("CYBERFORGE_LAB_MODE","local") not in ("local","controller"):
        raise ValueError("Direct Kubernetes mode forbidden in production")
    if os.getenv("CYBERFORGE_OLLAMA_MODEL"):
        raise ValueError("Loopback mentor disabled in production")
