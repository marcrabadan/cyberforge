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
        ident="iac-"+hashlib.sha256((("kubernetes" if fmt=="helm" else fmt)+":"+key).encode()).hexdigest()[:20]
        if len(assets)>=1000 and key not in assets: raise ValueError("Resource limit")
        assets[key]={"asset_id":ident,"hostname":name[:200],"type":kind,"zone":zone[:200],"criticality":3,"os":"","os_version":"","vendor":"","model":"","firmware_version":""}
        return key
    links=[]
    if fmt in ("kubernetes","helm"):
        allowed={"Deployment","StatefulSet","DaemonSet","Service","Ingress","Job","CronJob","Pod"}
        workloads=[];services=[];ingresses=[]
        # `kubectl get ... -o yaml` wraps several resources in one List document.
        docs=[i for d in docs for i in (d.get("items") if isinstance(d,dict) and d.get("kind")=="List" and isinstance(d.get("items"),list) else [d])]
        for d in docs:
            if not isinstance(d,dict) or d.get("kind") not in allowed: continue
            m=d.get("metadata") or {}; name=m.get("name");zone=m.get("namespace","default");kind=d["kind"]
            if not name: continue
            # kubectl-style names keep a Service and the workload it selects distinguishable (service/web, deployment/web).
            key=add(str(zone)+"/"+kind+"/"+str(name),kind.lower()+"/"+str(name),"service" if kind in ("Service","Ingress") else "application",zone)
            spec=d.get("spec") or {}
            if kind in ("Deployment","StatefulSet","DaemonSet","Pod"):
                labels=m.get("labels",{}) if kind=="Pod" else (spec.get("template") or {}).get("metadata",{}).get("labels",{})
                if isinstance(labels,dict): workloads.append((key,zone,labels))
            elif kind=="Service": services.append((key,zone,spec.get("selector",{})))
            elif kind=="Ingress": ingresses.append((key,zone,spec))
        for key,zone,selector in services:
            if not isinstance(selector,dict) or not selector: continue
            matches=[k for k,z,labels in workloads if z==zone and all(labels.get(x)==v for x,v in selector.items())]
            if len(matches)==1: links.append((key,matches[0]))
            elif len(matches)>1: warnings.append("Multiple workload matches; review redundancy rather than assuming mandatory dependencies.")
        for key,zone,spec in ingresses:
            backends=[spec.get("defaultBackend",{})]
            for rule in spec.get("rules",[]):
                backends.extend(path.get("backend",{}) for path in (rule.get("http") or {}).get("paths",[]))
            for backend in backends:
                svc=backend.get("service",{}).get("name")
                if isinstance(svc,str): links.append((key,str(zone)+"/Service/"+svc))
        warnings.append("Only unambiguous service selectors and explicit ingress backends inferred; review dependency semantics. Helm input must be rendered manifests.")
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
        config=d.get("configuration",{}).get("root_module",{})
        def explicit(module,prefix="",level=0):
            if level>15 or not isinstance(module,dict): return
            for r in module.get("resources",[]):
                address=r.get("address")
                if isinstance(address,str):
                    source=prefix+address
                    for target in r.get("depends_on",[]):
                        if isinstance(target,str) and source in assets and prefix+target in assets: links.append((source,prefix+target))
            for name,call in (module.get("module_calls") or {}).items():
                explicit(call.get("module",{}),prefix+"module."+name+".",level+1)
        explicit(config)
        warnings.append("Managed resource addresses and exact explicit depends_on only; plan values and ambiguous references excluded.")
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
    keys={(r["source_id"],r["target_id"],r["relation_type"]) for r in rel}
    for r in preview["relationships"]:
        key=(r["source_id"],r["target_id"],r["relation_type"])
        if key not in keys: keys.add(key);rel.append(r)
    if len(assets)>1000 or len(rel)>5000: raise ValueError("Design limit")
    p.update(assets=list(assets.values()),relationships=core.normalize_relations(rel,set(assets)))
    return designer.revision(p)
