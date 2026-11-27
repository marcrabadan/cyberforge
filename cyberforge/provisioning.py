"""Opt-in SCIM 2.0 user lifecycle subset. Identity subject is explicit and immutable.
SCIM cannot assign CyberForge roles, tenants, or project permissions.
"""
import os,json,hashlib,hmac,re
from datetime import datetime,timezone
from uuid import uuid4
from fastapi import APIRouter,Depends,Header,Request
from fastapi.responses import JSONResponse,Response
from . import store,core
USER="urn:ietf:params:scim:schemas:core:2.0:User"
LIST="urn:ietf:params:scim:api:messages:2.0:ListResponse"
ERROR="urn:ietf:params:scim:api:messages:2.0:Error"
PATCH="urn:ietf:params:scim:api:messages:2.0:PatchOp"
router=APIRouter(prefix="/scim/v2",include_in_schema=False)

class SCIMError(Exception):
    def __init__(self,status,detail,kind=None):
        self.status=status;self.detail=detail;self.kind=kind

async def error_handler(request,exc):
    payload={"schemas":[ERROR],"status":str(exc.status),"detail":exc.detail}
    if exc.kind: payload["scimType"]=exc.kind
    return JSONResponse(payload,status_code=exc.status,media_type="application/scim+json")

def configuration():
    raw=os.getenv("CYBERFORGE_SCIM_TOKENS_JSON","")
    if not raw: return {}
    values=json.loads(raw)
    if not isinstance(values,dict) or not 1<=len(values)<=100: raise ValueError("Invalid SCIM tenant configuration")
    if any(not core.valid_id(k) or not isinstance(v,str) or not re.fullmatch(r"[a-f0-9]{64}",v) for k,v in values.items()) or len(set(values.values()))!=len(values): raise ValueError("Invalid SCIM token digests")
    return values

def tenant_auth(request:Request,authorization:str=Header(default="")):
    config=configuration()
    if not config: raise SCIMError(404,"Provisioning disabled")
    token=authorization[7:] if authorization.startswith("Bearer ") else ""
    if not 24<=len(token)<=1024: raise SCIMError(401,"Unauthorized")
    digest=hashlib.sha256(token.encode()).hexdigest()
    tenant=None
    for key,value in config.items():
        if hmac.compare_digest(digest,value): tenant=key
    if not tenant: raise SCIMError(401,"Unauthorized")
    if not store.allow_request(tenant,"scim-provisioner",request.method): raise SCIMError(429,"Rate limit exceeded")
    return tenant

def allowed(tenant,subject):
    if tenant not in configuration(): return True
    with store.connection() as db:
        row=db.execute("SELECT active,deleted FROM scim_users WHERE tenant=? AND subject=?",(tenant,subject)).fetchone()
        return row is not None and row[0]==1 and row[1]==0

def stamp(): return datetime.now(timezone.utc).isoformat()
def response(data,status=200): return JSONResponse(data,status_code=status,media_type="application/scim+json")
def resource(row):
    i,subject,name,active,created,modified=row
    return {"schemas":[USER],"id":i,"externalId":subject,"userName":name,"active":bool(active),"meta":{"resourceType":"User","created":created,"lastModified":modified}}
def find(db,tenant,ident,locked=False):
    row=db.execute("SELECT id,subject,username,active,created,modified FROM scim_users WHERE tenant=? AND id=? AND deleted=0"+(" FOR UPDATE" if locked and db.pg else ""),(tenant,ident)).fetchone()
    if row is None: raise SCIMError(404,"User not found")
    return row
def audit(db,tenant,operation):
    store.append_audit(db,"scim:"+tenant,"scim-provisioner",tenant,operation)
def text(value,label):
    if not isinstance(value,str) or not 1<=len(value)<=200 or not value.strip() or any(ord(c)<32 for c in value): raise SCIMError(400,"Invalid "+label,"invalidValue")
    return value
def data(body):
    if not isinstance(body,dict) or body.get("schemas")!=[USER]: raise SCIMError(400,"Core User schema required","invalidSyntax")
    if set(body)-{"schemas","id","externalId","userName","active","meta"}: raise SCIMError(400,"Unsupported user attributes","invalidValue")
    active=body.get("active",True)
    if type(active) is not bool: raise SCIMError(400,"active must be boolean","invalidValue")
    return text(body.get("externalId"),"externalId (exact IdP subject)"),text(body.get("userName"),"userName"),active
def begin(db,tenant):
    if db.pg: db.execute("SELECT pg_advisory_xact_lock(hashtext(?))",("scim:"+tenant,))
    else: db.execute("BEGIN IMMEDIATE")

@router.get("/ServiceProviderConfig")
def service_config(tenant:str=Depends(tenant_auth)):
    return response({"schemas":["urn:ietf:params:scim:schemas:core:2.0:ServiceProviderConfig"],"patch":{"supported":True},"bulk":{"supported":False,"maxOperations":0,"maxPayloadSize":0},"filter":{"supported":True,"maxResults":100},"changePassword":{"supported":False},"sort":{"supported":False},"etag":{"supported":False},"authenticationSchemes":[{"type":"oauthbearertoken","name":"Bearer token","description":"Tenant-bound provisioning bearer","primary":True}]})

@router.get("/Users")
def users(filter:str="",startIndex:int=1,count:int=100,tenant:str=Depends(tenant_auth)):
    if startIndex<1 or not 0<=count<=100: raise SCIMError(400,"Invalid pagination","invalidValue")
    cond="tenant=? AND deleted=0"; args=[tenant]
    if filter:
        match=re.fullmatch(r'(userName|externalId) eq ("(?:[^"\\]|\\.)*")',filter)
        if not match: raise SCIMError(400,"Only exact userName or externalId filters supported","invalidFilter")
        try: value=text(json.loads(match.group(2)),"filter")
        except ValueError: raise SCIMError(400,"Invalid filter","invalidFilter")
        cond+=" AND "+("username" if match.group(1)=="userName" else "subject")+"=?";args.append(value)
    with store.connection() as db:
        total=db.execute("SELECT COUNT(*) FROM scim_users WHERE "+cond,args).fetchone()[0]
        rows=db.execute("SELECT id,subject,username,active,created,modified FROM scim_users WHERE "+cond+" ORDER BY id LIMIT ? OFFSET ?",args+[count,startIndex-1]).fetchall()
    return response({"schemas":[LIST],"totalResults":total,"startIndex":startIndex,"itemsPerPage":len(rows),"Resources":[resource(r) for r in rows]})

@router.get("/Users/{ident}")
def user_get(ident:str,tenant:str=Depends(tenant_auth)):
    with store.connection() as db: return response(resource(find(db,tenant,ident)))

@router.post("/Users")
def user_create(body:dict,tenant:str=Depends(tenant_auth)):
    subject,name,active=data(body);now=stamp()
    with store.connection() as db:
        begin(db,tenant)
        existing=db.execute("SELECT id,deleted FROM scim_users WHERE tenant=? AND subject=?",(tenant,subject)).fetchone()
        duplicate=db.execute("SELECT id FROM scim_users WHERE tenant=? AND username=? AND subject<>?",(tenant,name,subject)).fetchone()
        if duplicate or (existing and not existing[1]): raise SCIMError(409,"User already exists","uniqueness")
        if existing:
            ident=existing[0]
            db.execute("UPDATE scim_users SET username=?,active=?,deleted=0,created=?,modified=? WHERE tenant=? AND id=?",(name,int(active),now,now,tenant,ident))
        else:
            if db.execute("SELECT COUNT(*) FROM scim_users WHERE tenant=?",(tenant,)).fetchone()[0]>=10000: raise SCIMError(409,"Provisioning record quota reached")
            ident=uuid4().hex
            db.execute("INSERT INTO scim_users VALUES (?,?,?,?,?,?,?,?)",(ident,tenant,subject,name,int(active),0,now,now))
        audit(db,tenant,"SCIM create user")
        return response(resource(find(db,tenant,ident)),201)

def update(db,tenant,ident,name,active):
    duplicate=db.execute("SELECT id FROM scim_users WHERE tenant=? AND username=? AND id<>?",(tenant,name,ident)).fetchone()
    if duplicate: raise SCIMError(409,"User name already exists","uniqueness")
    db.execute("UPDATE scim_users SET username=?,active=?,modified=? WHERE tenant=? AND id=?",(name,int(active),stamp(),tenant,ident))
    audit(db,tenant,"SCIM update user")
    return response(resource(find(db,tenant,ident)))

@router.put("/Users/{ident}")
def user_replace(ident:str,body:dict,tenant:str=Depends(tenant_auth)):
    subject,name,active=data(body)
    with store.connection() as db:
        begin(db,tenant);row=find(db,tenant,ident)
        if subject!=row[1]: raise SCIMError(400,"externalId is immutable","mutability")
        return update(db,tenant,ident,name,active)

@router.patch("/Users/{ident}")
def user_patch(ident:str,body:dict,tenant:str=Depends(tenant_auth)):
    ops=body.get("Operations")
    if body.get("schemas")!=[PATCH] or not isinstance(ops,list) or not 1<=len(ops)<=10: raise SCIMError(400,"Invalid PATCH schema","invalidSyntax")
    with store.connection() as db:
        begin(db,tenant);row=find(db,tenant,ident)
        name,active=row[2],bool(row[3])
        for op in ops:
            if not isinstance(op,dict) or str(op.get("op","")).lower()!="replace": raise SCIMError(400,"Only replace active or userName supported","invalidSyntax")
            path=op.get("path");value=op.get("value")
            if path=="active" and type(value) is bool: active=value
            elif path=="userName": name=text(value,"userName")
            else: raise SCIMError(400,"Unsupported PATCH attribute","invalidPath")
        return update(db,tenant,ident,name,active)

@router.delete("/Users/{ident}")
def user_delete(ident:str,tenant:str=Depends(tenant_auth)):
    with store.connection() as db:
        begin(db,tenant);find(db,tenant,ident)
        db.execute("UPDATE scim_users SET active=0,deleted=1,modified=? WHERE tenant=? AND id=?",(stamp(),tenant,ident))
        audit(db,tenant,"SCIM deactivate and delete user")
    return Response(status_code=204)
