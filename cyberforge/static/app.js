"use strict";
const $=id=>document.getElementById(id);
let token="", pid="", project=null, templates={};
async function api(path,method="GET",body){const res=await fetch("/api"+path,{method,headers:{Authorization:"Bearer "+token,"Content-Type":"application/json"},body:body===undefined?undefined:JSON.stringify(body)});if(!res.ok){const e=await res.json();throw Error(typeof e.detail==="string"?e.detail:JSON.stringify(e.detail));}return res.json();}
function endpoint(s=""){if(!pid)throw Error("Select a project");return "/projects/"+encodeURIComponent(pid)+s}
function message(text,error=false){$("status").textContent=text;$("status").className=error?"error":""}
function bind(id,fn){$(id).addEventListener("click",async()=>{try{await fn();message("Done");}catch(e){message(e.message,true)}})}
function show(id,data){$(id).textContent=JSON.stringify(data,null,2)}
function options(id,rows,label,value){let el=$(id),old=el.value;el.replaceChildren();for(const r of rows){let o=document.createElement("option");o.value=value(r);o.textContent=label(r);el.append(o)}if([...el.options].some(o=>o.value===old))el.value=old}
function table(id,rows,keys){let t=document.createElement("table"),h=t.createTHead().insertRow();for(const k of keys){let c=document.createElement("th");c.textContent=k;h.append(c)}let body=t.createTBody();for(const row of rows){let tr=body.insertRow();for(const k of keys)tr.insertCell().textContent=String(row[k]??"")}$(id).replaceChildren(t)}
async function loadProjects(){let rows=await api("/projects");options("projects",rows,r=>r.name,r=>r.id);pid=$("projects").value;if(pid)await refresh();else{project=null;message("Create a project")}}
async function refresh(){project=await api(endpoint());let p=project;$("metrics").replaceChildren();for(const [name,n] of [["Assets",p.assets.length],["Relationships",p.relationships.length],["Findings",p.findings.length],["Lab runs",p.labs.length]]){let b=document.createElement("div");b.className="metric";let s=document.createElement("strong");s.textContent=n;b.append(s,document.createTextNode(name));$("metrics").append(b)}table("assetsTable",p.assets,["asset_id","hostname","type","zone","criticality","os","os_version"]);table("findingsTable",p.findings,["asset_id","advisory_id","status","score","source","fixed_version"]);options("snapshots",p.snapshots,r=>r.created,r=>r.id);options("failedAsset",p.assets,r=>r.hostname,r=>r.asset_id);options("runs",p.labs,r=>r.template+" · "+r.state,r=>r.id);options("graphZone",["All zones",...new Set(p.assets.map(a=>a.zone))],x=>x,x=>x);options("labSnapshot",[{id:"",created:"Generic exercise"},...p.snapshots],r=>r.created,r=>r.id);options("labTarget",[{asset_id:"",hostname:"Select target"},...p.assets],r=>r.hostname,r=>r.asset_id);drawGraph()}
async function file(id){const f=$(id).files[0];if(!f)throw Error("Choose a file");if(f.size>2000000)throw Error("File too large");return f}
async function csvImport(fileId,path,result,commit){let f=await file(fileId);let r=await api(endpoint(path),"POST",{text:await f.text(),commit});show(result,r);if(r.committed)await refresh()}
bind("connect",async()=>{token=$("token").value;await loadProjects();templates=await api("/lab-templates");options("templates",Object.entries(templates),r=>r[1].title,r=>r[0])});
bind("create",async()=>{await api("/projects","POST",{name:$("projectName").value});await loadProjects()});
$("projects").addEventListener("change",async()=>{pid=$("projects").value;$("question").replaceChildren();try{await refresh()}catch(e){message(e.message,true)}});
for(const b of document.querySelectorAll("[data-tab]"))b.addEventListener("click",()=>{for(const t of document.querySelectorAll(".tab"))t.hidden=t.id!==b.dataset.tab;for(const x of document.querySelectorAll("[data-tab]"))x.classList.toggle("selected",x===b)});
bind("previewAssets",()=>csvImport("assetsFile","/assets/import","assetsResult",false));bind("commitAssets",()=>csvImport("assetsFile","/assets/import","assetsResult",true));
bind("previewRelations",()=>csvImport("relationsFile","/relationships/import","relationsResult",false));bind("commitRelations",()=>csvImport("relationsFile","/relationships/import","relationsResult",true));
bind("importAdvisories",async()=>{let f=await file("advisoryFile");await api(endpoint("/advisories"),"PUT",JSON.parse(await f.text()));await refresh()});
bind("snapshot",async()=>{const r=await api(endpoint("/snapshots"),"POST");await refresh();$("snapshots").value=r.id});
bind("simulate",async()=>{show("impactResult",await api(endpoint("/simulations"),"POST",{snapshot_id:$("snapshots").value,failed:[$("failedAsset").value]}));await refresh()});
function displayLab(run){show("labResult",run);let q=$("question");q.replaceChildren();if(run.state!=="ready")return;const t=templates[run.template];if(!t)return;if(run.scenario){let context=document.createElement("p");context.textContent=run.scenario.objective+" Target: "+run.scenario.hostname+" · "+run.scenario.zone+" · Estimated affected assets: "+run.scenario.simulated_affected;q.append(context)}let p=document.createElement("p");p.textContent=t.question;q.append(p);t.choices.forEach((choice,i)=>{let b=document.createElement("button");b.textContent=choice;b.addEventListener("click",async()=>{try{displayLab(await api(endpoint("/labs/"+run.id+"/answer"),"POST",{choice:i}));await refresh()}catch(e){message(e.message,true)}});q.append(b)})}
bind("startLab",async()=>{let r=await api(endpoint("/labs"),"POST",{template:$("templates").value,snapshot_id:$("labSnapshot").value||null,target:$("labTarget").value||null});await refresh();$("runs").value=r.id;displayLab(r)});
bind("refreshLab",async()=>{displayLab(await api(endpoint("/labs/"+$("runs").value)));await refresh()});
bind("stopLab",async()=>{displayLab(await api(endpoint("/labs/"+$("runs").value+"/stop"),"POST"));await refresh()});
bind("analyze",async()=>{let f=await file("evidenceFile");if(f.size>250000)throw Error("Evidence limit 250 KB");let bytes=new Uint8Array(await f.arrayBuffer()),raw="";for(let i=0;i<bytes.length;i+=8192)raw+=String.fromCharCode(...bytes.subarray(i,i+8192));show("evidenceResult",await api(endpoint("/evidence"),"POST",{kind:$("evidenceKind").value,content_base64:btoa(raw)}));await refresh()});
bind("report",async()=>{let data=await api(endpoint("/report")),url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"})),a=document.createElement("a");a.href=url;a.download="cyberforge-report.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});

function drawGraph(){if(!project)return;CyberGraph.render($("graph"),project,$("graphZone").value,$("graphSearch").value,a=>{show("nodeDetail",a);$("failedAsset").value=a.asset_id})}
$("graphZone").addEventListener("change",drawGraph);
$("graphSearch").addEventListener("input",drawGraph);
bind("graphReset",async()=>{$("graphSearch").value="";$("graphZone").value="All zones";drawGraph()});
bind("lookupCve",async()=>{show("intelResult",await api(endpoint("/intelligence/cve"),"POST",{cve:$("cveId").value}));await refresh()});
bind("lookupPackage",async()=>{show("intelResult",await api(endpoint("/intelligence/package"),"POST",{ecosystem:$("ecosystem").value,name:$("packageName").value,version:$("packageVersion").value}));await refresh()});

bind("previewComponents",()=>csvImport("componentsFile","/components/import","componentsResult",false));
bind("commitComponents",()=>csvImport("componentsFile","/components/import","componentsResult",true));
bind("correlate",async()=>{show("correlationResult",await api(endpoint("/intelligence/correlate"),"POST",{consent_public_lookup:$("publicConsent").checked}));await refresh()});
