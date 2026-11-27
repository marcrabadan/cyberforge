"""Offline allowlisted metadata import; never execute IaC or retain raw source."""
import json,re,hashlib
import yaml
from yaml.events import AliasEvent
from . import core,designer

def documents(text):
    if len(text.encode())>1000000: raise ValueError("IaC size limit")
    try:
        # Reject aliases and anchors before construction; bound parser event depth.
        depth=0
        for n,event in enumerate(yaml.parse(text,Loader=yaml.SafeLoader)):
            if n>100000 or isinstance(event,AliasEvent) or getattr(event,"anchor",None): raise ValueError("YAML aliases/anchors or excessive complexity")
            if type(event).__name__ in ("SequenceStartEvent","MappingStartEvent"): depth+=1
            if type(event).__name__ in ("SequenceEndEvent","MappingEndEvent"): depth-=1
            if depth>40: raise ValueError("YAML nesting limit")
        return list(yaml.safe_load_all(text))
    except (yaml.YAMLError,RecursionError): raise ValueError("Invalid YAML/JSON") from None

def parse(fmt,text):
    docs=documents(text); assets={}; rel=[]; warnings=[]
    def add(key,name,kind,zone):
        # Only metadata identifiers, no arbitrary values, env, variables or secrets.
        key=str(key); name=str(name);zone=str(zone)
        for v in (key,name,zone):
            if len(v)>240 or not re.fullmatch(r"[A-Za-z0-9_.:/\[\]\" -]+",v): raise ValueError("Unsupported resource identifier")
        ident="iac-"+hashlib.sha256(key.encode()).hexdigest()[:20]
        if len(assets)>=1000 and key not in assets: raise ValueError("Resource limit")
        assets[key]={"asset_id":ident,"hostname":name[:200],"type":kind,"zone":zone[:200],"criticality":3,"os":"","os_version":"","vendor":"","model":"","firmware_version":""}
        return key
    links=[]
    if fmt in ("kubernetes","helm"):
        allowed={"Deployment","StatefulSet","DaemonSet","Service","Ingress","Job","CronJob","Pod"}
        for d in docs:
            if not isinstance(d,dict) or d.get("kind") not in allowed: continue
            m=d.get("metadata") or {}; name=m.get("name");zone=m.get("namespace","default")
            if not name: continue
            add(str(zone)+"/"+d["kind"]+"/"+str(name),name,"service" if d["kind"] in ("Service","Ingress") else "application",zone)
        warnings.append("Selectors and runtime dependencies are not inferred. Helm input must be rendered manifests.")
    elif fmt=="compose":
        d=docs[0] if docs else None
        if not isinstance(d,dict) or not isinstance(d.get("services"),dict): raise ValueError("Expected Compose services mapping")
        for name,value in d["services"].items():
            if not isinstance(value,dict): raise ValueError("Invalid service")
            add(name,name,"service","Compose")
            dep=value.get("depends_on",[])
            if isinstance(dep,(dict,list)): links.extend((name,x) for x in dep if isinstance(x,str))
    elif fmt=="terraform":
        d=docs[0] if docs else None
        if not isinstance(d,dict) or not isinstance(d.get("resource_changes"),list): raise ValueError("Expected terraform show -json plan")
        for item in d["resource_changes"]:
            if not isinstance(item,dict) or item.get("mode")!="managed" or item.get("change",{}).get("actions")==["delete"]: continue
            address=item.get("address")
            if isinstance(address,str): add(address,address,"other","Terraform")
        warnings.append("Only managed resource addresses; plan values and dependency inference are excluded.")
    elif fmt=="ansible":
        d=docs[0] if docs else None
        if not isinstance(d,dict): raise ValueError("Expected YAML inventory")
        def group(name,value,level=0):
            if level>15 or not isinstance(value,dict): return
            for host in (value.get("hosts") or {}):
                add(host,host,"server",name)
            for child,v in (value.get("children") or {}).items(): group(child,v,level+1)
        for name,v in d.items(): group(name,v)
        warnings.append("YAML inventory only; host/group variables ignored.")
    else: raise ValueError("Unknown format")
    for a,b in links:
        if a in assets and b in assets and a!=b:
            r={"source_id":assets[a]["asset_id"],"target_id":assets[b]["asset_id"],"relation_type":"depends_on"}
            if r not in rel: rel.append(r)
        else: warnings.append("Unresolved dependency")
    if len(rel)>5000: raise ValueError("Dependency limit")
    if not assets: raise ValueError("No supported resources")
    return {"assets":list(assets.values()),"relationships":rel,"warnings":list(dict.fromkeys(warnings))}
def apply(p,preview,revision):
    if designer.revision(p)!=revision: raise ValueError("Topology changed; preview again")
    assets={a["asset_id"]:a for a in p["assets"]}
    for a in preview["assets"]: assets.setdefault(a["asset_id"],a)
    rel=p["relationships"][:]
    for r in preview["relationships"]:
        if r not in rel: rel.append(r)
    if len(assets)>1000 or len(rel)>5000: raise ValueError("Design limit")
    p.update(assets=list(assets.values()),relationships=rel)
    return designer.revision(p)
