"""Bound request bodies before JSON parsing, including chunked bodies."""
import json
import logging
import time
from uuid import uuid4

MAX_BODY=4*1024*1024
logger=logging.getLogger("cyberforge.http")

class HTTPGuard:
    def __init__(self,app): self.app=app
    async def __call__(self,scope,receive,send):
        if scope["type"]!="http": return await self.app(scope,receive,send)
        request_id=uuid4().hex
        started=time.monotonic()
        status=500
        async def output(message):
            nonlocal status
            if message["type"]=="http.response.start":
                status=message["status"]
                message["headers"]=list(message.get("headers",[]))+[(b"x-request-id",request_id.encode())]
            await send(message)
        async def reject(code):
            await output({"type":"http.response.start","status":code,"headers":[(b"content-type",b"application/json"),(b"cache-control",b"no-store"),(b"x-content-type-options",b"nosniff")]})
            await output({"type":"http.response.body","body":b'{"detail":"Request body too large or malformed"}'})
        try:
            if scope.get("path","").startswith("/api/") and scope["method"] in ("POST","PUT","PATCH","DELETE"):
                headers=dict(scope.get("headers",[]))
                try:
                    declared=int(headers.get(b"content-length",b"0"))
                    if declared<0: return await reject(400)
                except ValueError: return await reject(400)
                if declared>MAX_BODY: return await reject(413)
                body=bytearray()
                while True:
                    message=await receive()
                    if message["type"]=="http.disconnect": return
                    body.extend(message.get("body",b""))
                    if len(body)>MAX_BODY: return await reject(413)
                    if not message.get("more_body",False): break
                delivered=False
                async def replay():
                    nonlocal delivered
                    if not delivered:
                        delivered=True
                        return {"type":"http.request","body":bytes(body),"more_body":False}
                    return await receive()
                return await self.app(scope,replay,output)
            return await self.app(scope,receive,output)
        finally:
            route=scope.get("route")
            logger.info(json.dumps({"event":"http","request_id":request_id,"method":scope["method"],"route":getattr(route,"path","unmatched"),"status":status,"duration_ms":round((time.monotonic()-started)*1000,1)}))
