"""Actual SQL, AMQP and OIDC transactions on a fixed disposable training network.
Never emits credentials, token values, SQL results beyond assertions, or user data.
"""
import json
import time
import os
from cyberforge import access
from datetime import datetime,timezone
from urllib.request import build_opener,ProxyHandler,Request
from urllib.parse import urlencode
import jwt
import psycopg
import pika
from cyberforge.mentor import NoRedirect

def emit(asset,message,outcome):
    print(json.dumps({"timestamp":datetime.now(timezone.utc).isoformat(),"asset":asset,"category":"context" if outcome=="success" else "alert","message":message,"outcome":outcome}),flush=True)

def database():
    with psycopg.connect("postgresql://training:disposable-training-only@database:5432/training",connect_timeout=5) as conn:
        with conn.cursor() as c:
            c.execute("CREATE TEMP TABLE training (id integer primary key)")
            c.execute("INSERT INTO training VALUES (1)")
            c.execute("SELECT id FROM training")
            if c.fetchone()!=(1,): raise RuntimeError("SQL round trip failed")

def broker():
    credentials=pika.PlainCredentials("training","disposable-training-only")
    connection=pika.BlockingConnection(pika.ConnectionParameters("broker",credentials=credentials,socket_timeout=5,blocked_connection_timeout=5,connection_attempts=3))
    try:
        channel=connection.channel()
        q=channel.queue_declare(queue="",exclusive=True,auto_delete=True).method.queue
        channel.basic_publish(exchange="",routing_key=q,body=b"fictional-event")
        method,_,body=channel.basic_get(queue=q,auto_ack=False)
        if method is None or body!=b"fictional-event": raise RuntimeError("AMQP round trip failed")
        channel.basic_ack(method.delivery_tag)
    finally: connection.close()

def identity():
    issuer="http://identity:8080/realms/training"
    opener=build_opener(ProxyHandler({}),NoRedirect())
    def read(url,data=None):
        req=Request(url,data=data,headers={"Content-Type":"application/x-www-form-urlencoded"} if data else {})
        with opener.open(req,timeout=5) as response: return json.loads(response.read(1000000))
    for attempt in range(60):
        try: discovery=read(issuer+"/.well-known/openid-configuration");break
        except (OSError,ValueError):
            if attempt==59: raise
            time.sleep(2)
    if discovery["issuer"]!=issuer or discovery["token_endpoint"]!=issuer+"/protocol/openid-connect/token" or discovery["jwks_uri"]!=issuer+"/protocol/openid-connect/certs": raise RuntimeError("Unexpected OIDC metadata")
    token=read(discovery["token_endpoint"],urlencode({"grant_type":"client_credentials","client_id":"cyberforge-exercise","client_secret":"disposable-training-only"}).encode())["access_token"]
    keys=read(discovery["jwks_uri"])["keys"];header=jwt.get_unverified_header(token)
    key=next(k for k in keys if k["kid"]==header["kid"] and k.get("use")=="sig")
    jwt.decode(token,jwt.PyJWK.from_dict(key).key,algorithms=["RS256"],issuer=issuer,audience="cyberforge-exercise",options={"require":["exp","iat","sub"]})
    os.environ.update(CYBERFORGE_ENV="development",CYBERFORGE_OIDC_ISSUER=issuer,CYBERFORGE_OIDC_AUDIENCE="cyberforge-exercise",CYBERFORGE_OIDC_JWKS_URL=discovery["jwks_uri"])
    principal=access.authenticate("Bearer "+token)
    if principal is None or principal.tenant!="training" or principal.role!="editor" or not access.permits(principal,{"tenant":"training"}) or access.permits(principal,{"tenant":"other"}): raise RuntimeError("CyberForge rejected expected claims or tenant boundary")
    # Reject an otherwise valid token when audience differs.
    try: jwt.decode(token,jwt.PyJWK.from_dict(key).key,algorithms=["RS256"],issuer=issuer,audience="wrong")
    except jwt.InvalidAudienceError: return
    raise RuntimeError("Wrong audience accepted")

def main():
    checks=[("database","PostgreSQL SQL transaction and readback",database),("broker","RabbitMQ AMQP publish, consume and acknowledge",broker),("identity","Keycloak OIDC discovery, token issuance and signature/audience validation",identity)]
    for asset,label,fn in checks:
        try: fn()
        except Exception:
            emit(asset,label+" failed","failure")
            raise SystemExit(1)
        emit(asset,label+" verified","success")

if __name__=="__main__": main()
