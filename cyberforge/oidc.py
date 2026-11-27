"""Verify access tokens with configured issuer and JWKS, never token-directed keys."""
import os
import threading
import time
from functools import lru_cache
import jwt

class BoundedJWKClient(jwt.PyJWKClient):
    """Unknown key IDs cannot trigger unlimited upstream refreshes per API process."""
    def __init__(self,url):
        super().__init__(url,cache_jwk_set=True,lifespan=300,timeout=5)
        self._refresh_lock=threading.Lock()
        self._last_attempt=float("-inf")
        self._last_data=None
    def fetch_data(self):
        with self._refresh_lock:
            if time.monotonic()-self._last_attempt<15:
                if self._last_data is None: raise jwt.PyJWKClientError("JWKS temporarily unavailable")
                return self._last_data
            self._last_attempt=time.monotonic()
            self._last_data=None
            self._last_data=super().fetch_data()
            return self._last_data

@lru_cache(maxsize=4)
def client(url):
    return BoundedJWKClient(url)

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
