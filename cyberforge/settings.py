"""Production startup validation."""
import os
import json
import re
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

def broker_providers():
    raw=os.getenv("CYBERFORGE_BROKER_PROVIDERS_JSON","")
    if not raw: return []
    entries=json.loads(raw)
    if not isinstance(entries,list) or not 1<=len(entries)<=20: raise ValueError("Invalid broker provider list")
    seen=set()
    for entry in entries:
        if not isinstance(entry,dict) or set(entry)!={"alias","label"}: raise ValueError("Invalid broker provider")
        alias,label=entry["alias"],entry["label"]
        if not isinstance(alias,str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}",alias) or alias in seen or not isinstance(label,str) or not 1<=len(label)<=80 or any(ord(c)<32 or ord(c)>126 for c in label): raise ValueError("Invalid broker alias or label")
        seen.add(alias)
    return entries

def browser_oidc():
    keys=("CYBERFORGE_BROWSER_CLIENT_ID","CYBERFORGE_BROWSER_AUTH_URL","CYBERFORGE_BROWSER_TOKEN_URL","CYBERFORGE_BROWSER_REDIRECT")
    cid,auth,token,redirect=(os.getenv(k,"").strip() for k in keys)
    revoke=os.getenv("CYBERFORGE_BROWSER_REVOKE_URL","").strip()
    brokers=broker_providers()
    if not any((cid,auth,token,redirect,revoke)):
        if brokers: raise ValueError("Broker choices require configured browser OIDC")
        return None
    issuer=os.getenv("CYBERFORGE_OIDC_ISSUER","")
    if not (cid and len(cid)<=200 and os.getenv("CYBERFORGE_OIDC_AUDIENCE") and os.getenv("CYBERFORGE_OIDC_JWKS_URL") and https_url(issuer) and https_url(auth) and https_url(token)):
        raise ValueError("Invalid browser OIDC configuration")
    base=urlsplit(issuer)
    def clean(p):
        return not p.query and not p.fragment and not p.username and not p.password
    for value in (auth,token)+((revoke,) if revoke else ()):
        p=urlsplit(value)
        if not https_url(value) or not clean(p) or (p.scheme,p.netloc)!=(base.scheme,base.netloc): raise ValueError("Browser OIDC endpoints must share issuer origin")
    target=urlsplit(redirect)
    if not clean(target) or target.path!="/" or not (https_url(redirect) or (not production() and target.scheme=="http" and target.hostname in ("localhost","127.0.0.1"))):
        raise ValueError("Browser redirect must be an exact HTTPS root (loopback HTTP allowed in development)")
    if brokers and not auth.endswith("/protocol/openid-connect/auth"): raise ValueError("Broker choices require a Keycloak-compatible authorization endpoint")
    return {"providers":brokers,"enabled":True,"client_id":cid,"authorization_url":auth,"token_url":token,"revocation_url":revoke,"redirect_uri":redirect,"origin":base.scheme+"://"+base.netloc}

def validate():
    if os.getenv("CYBERFORGE_ENV","development") not in ("development","production"):
        raise ValueError("Invalid CYBERFORGE_ENV")
    authoring_provider()
    from . import ai_providers
    ai_providers.configuration()
    browser_oidc()
    from . import provisioning
    provisioning.configuration()
    from . import webhooks
    webhooks.configuration()
    metrics=os.getenv("CYBERFORGE_METRICS_TOKEN","")
    if metrics and (len(metrics)<24 or any(ord(c)<33 or ord(c)>126 for c in metrics)): raise ValueError("Invalid metrics bearer token")
    endpoint=os.getenv("CYBERFORGE_OTLP_ENDPOINT","")
    if endpoint and not (https_url(endpoint) and not urlsplit(endpoint).query and urlsplit(endpoint).path.endswith("/v1/traces")): raise ValueError("OTLP endpoint requires trusted HTTPS /v1/traces URL")
    if not os.getenv("CYBERFORGE_DATABASE_URL"):
        from . import store
        if not store.sqlite_available(): raise ValueError(store.SQLITE_UNAVAILABLE)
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
