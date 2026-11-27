"""Verify access tokens with configured issuer and JWKS, never token-directed keys."""
import os
from functools import lru_cache
import jwt

@lru_cache(maxsize=4)
def client(url):
    return jwt.PyJWKClient(url,cache_jwk_set=True,lifespan=300,timeout=5)

def claims(token):
    issuer=os.getenv("CYBERFORGE_OIDC_ISSUER","")
    audience=os.getenv("CYBERFORGE_OIDC_AUDIENCE","")
    url=os.getenv("CYBERFORGE_OIDC_JWKS_URL","")
    if not issuer or not audience or not url: raise ValueError("OIDC configuration incomplete")
    if not token or len(token)>8192: return None
    try:
        header=jwt.get_unverified_header(token)
        if header.get("alg")!="RS256" or not isinstance(header.get("kid"),str) or not 1<=len(header["kid"])<=200:
            return None
        key=client(url).get_signing_key_from_jwt(token).key
        result=jwt.decode(token,key,algorithms=["RS256"],issuer=issuer,audience=audience,
                          options={"require":["exp","iat","iss","aud","sub"]},leeway=15)
        if result.get("token_use")!="access": return None
        return result
    except (jwt.PyJWTError, ValueError, TypeError):
        return None
