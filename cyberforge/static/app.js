"use strict";
const $=id=>document.getElementById(id);
let token="", pid="", project=null, templates={}, trainingCatalog={missions:[],recovery:[]}, lastImpact=null;
/* A snapshot is stale when its content digest differs from the current model's. The server computes both, so a
   reload or a fresh session sees the same answer (audit A12); nothing is kept in browser memory. */
function snapshotStale(id){const s=project?.snapshots.find(x=>x.id===id);return !s||s.digest!==project.model_digest}
function markModelChanged(){}

async function api(path,method="GET",body){
  if(typeof renewBrowserToken==="function")await renewBrowserToken();
  const res=await fetch("/api"+path,{method,headers:{Authorization:"Bearer "+token,"Content-Type":"application/json"},body:body===undefined?undefined:JSON.stringify(body)});
  if(!res.ok){
    let detail="Request failed ("+res.status+")";
    try{const e=await res.json();detail=typeof e.detail==="string"?e.detail:Array.isArray(e.detail)?e.detail.slice(0,3).map(x=>((x.loc||[]).slice(1).filter(v=>typeof v==="string").join(" ")||"request")+": "+x.msg).join("; "):JSON.stringify(e.detail)}catch(_){}
    throw Error(detail);
  }
  return res.json();
}
function endpoint(s=""){if(!pid)throw Error("Select or create a project first");return "/projects/"+encodeURIComponent(pid)+s}
function message(text,error=false){$("status").textContent=text;$("status").className="statusbar"+(error?" error":"")}
function bind(id,fn){$(id).addEventListener("click",async()=>{const button=$(id);button.disabled=true;message("Working…");try{await fn();message("Done");}catch(e){message(e.message,true)}finally{button.disabled=false}})}

/* ---------- Formatting helpers ---------- */
function el(tag,text,cls){const e=document.createElement(tag);if(text!==undefined&&text!==null)e.textContent=String(text);if(cls)e.className=cls;return e}
function fmtTime(iso){const d=new Date(iso);if(isNaN(d))return String(iso||"");return d.toLocaleString(undefined,{day:"numeric",month:"short",year:"numeric",hour:"2-digit",minute:"2-digit"})}
function badge(text,kind=""){return el("span",text,"badge"+(kind?" "+kind:""))}
function notice(text,kind=""){return el("p",text,"notice"+(kind?" "+kind:""))}
function assetName(id){const a=project?.assets.find(x=>x.asset_id===id);return a?a.hostname:id}
function rawDetails(data,label="Raw response"){const d=el("details"),s=el("summary",label),p=el("pre");p.textContent=JSON.stringify(data,null,2);d.append(s,p);return d}
function isScalar(v){return v===null||["string","number","boolean"].includes(typeof v)}
function scalarText(v){return v===null?"None":typeof v==="boolean"?(v?"Yes":"No"):String(v)}
function humanKey(k){const s=String(k).replaceAll("_"," ");return s.charAt(0).toUpperCase()+s.slice(1)}
function simpleTable(rows,keys,labels){
  const t=el("table"),h=t.createTHead().insertRow(),b=t.createTBody();
  keys.forEach((k,i)=>{const c=el("th",labels?.[i]??humanKey(k));c.scope="col";h.append(c)});
  for(const r of rows){const tr=b.insertRow();for(const k of keys){const v=r[k];tr.insertCell().textContent=Array.isArray(v)?v.join(", "):v===undefined?"":isScalar(v)?scalarText(v):JSON.stringify(v)}}
  const wrap=el("div",null,"table-scroll");wrap.tabIndex=0;wrap.setAttribute("role","region");wrap.setAttribute("aria-label","Table: "+keys.map((k,i)=>labels?.[i]??humanKey(k)).join(", "));wrap.append(t);return wrap;
}
/* Readable rendering of any API response, with the raw JSON one click away. */
function summarize(data){
  const box=document.createDocumentFragment();
  if(Array.isArray(data)){
    if(!data.length){box.append(el("p","No items.","summary-line"));return box}
    box.append(el("p",data.length+(data.length===1?" item":" items"),"summary-line"));
    if(data.every(x=>x&&typeof x==="object"&&!Array.isArray(x))){
      const keys=[...new Set(data.flatMap(x=>Object.keys(x).filter(k=>isScalar(x[k])||Array.isArray(x[k])&&x[k].every(isScalar))))].slice(0,7);
      box.append(simpleTable(data.slice(0,50),keys));
    }
    return box;
  }
  if(data&&typeof data==="object"){
    const dl=el("dl",null,"kv");let notes=[];
    for(const [k,v] of Object.entries(data)){
      if(["limitations","warning","method"].includes(k)&&typeof v==="string"){notes.push(v);continue}
      if(isScalar(v)){dl.append(el("dt",humanKey(k)),el("dd",scalarText(v)))}
      else if(Array.isArray(v)){dl.append(el("dt",humanKey(k)),el("dd",v.length&&v.every(isScalar)&&v.length<=8?v.join(", "):v.length+(v.length===1?" item":" items")))}
    }
    if(dl.children.length)box.append(dl);
    for(const n of notes)box.append(el("p",n,"hint"));
    return box;
  }
  box.append(el("p",scalarText(data)));return box;
}
function show(id,data){const root=$(id);root.replaceChildren();if(data===undefined)return;root.append(summarize(data),rawDetails(data))}
function options(id,rows,label,value){let el=$(id),old=el.value;el.replaceChildren();for(const r of rows){let o=document.createElement("option");o.value=value(r);o.textContent=label(r);el.append(o)}if([...el.options].some(o=>o.value===old))el.value=old}
function table(id,rows,keys){
  const root=$(id),t=document.createElement("table"),h=t.createTHead().insertRow(),body=t.createTBody();
  for(const k of keys){const c=document.createElement("th");c.scope="col";c.textContent=humanKey(k);h.append(c)}
  root.replaceChildren();
  let page=0,query="",matched=rows;const size=25;
  const toolbar=document.createElement("div");toolbar.className="table-toolbar";
  const search=document.createElement("input");search.type="search";search.placeholder="Filter rows";search.setAttribute("aria-label","Filter "+id);
  const prev=document.createElement("button"),next=document.createElement("button"),info=document.createElement("span");prev.textContent="Previous";next.textContent="Next";prev.type=next.type="button";info.setAttribute("aria-live","polite");
  function render(){body.replaceChildren();for(const row of matched.slice(page*size,(page+1)*size)){const tr=body.insertRow();for(const k of keys)tr.insertCell().textContent=String(row[k]??"")}info.textContent=matched.length?(page*size+1)+"–"+Math.min((page+1)*size,matched.length)+" of "+matched.length:"No matching rows";prev.disabled=page===0;next.disabled=(page+1)*size>=matched.length}
  search.addEventListener("input",()=>{query=search.value.toLowerCase();matched=rows.filter(r=>keys.some(k=>String(r[k]??"").toLowerCase().includes(query)));page=0;render()});
  prev.addEventListener("click",()=>{if(page){page--;render()}});next.addEventListener("click",()=>{if((page+1)*size<matched.length){page++;render()}});
  if(rows.length>size){toolbar.append(search,prev,next,info);root.append(toolbar)}
  if(!rows.length){root.append(el("p","Nothing here yet.","summary-line"));return}
  const scroll=document.createElement("div");scroll.className="table-scroll";scroll.tabIndex=0;scroll.setAttribute("role","region");scroll.setAttribute("aria-label",humanKey(id.replace(/Table$|Results$|Output$/,""))+" table");scroll.append(t);root.append(scroll);render()
}

/* ---------- Navigation ---------- */
const TABS=["home","inventory","exposure","impact","exercises","team","governance"];
function currentTab(){const t=location.hash.replace(/^#\/?/,"");return TABS.includes(t)?t:"home"}
function go(tab,target=null,{focus=true,push=true}={}){
  if(!TABS.includes(tab))tab="home";
  for(const t of document.querySelectorAll(".tab"))t.hidden=t.id!==tab;
  for(const x of document.querySelectorAll("[data-tab]")){const on=x.dataset.tab===tab;x.classList.toggle("selected",on);if(on)x.setAttribute("aria-current","page");else x.removeAttribute("aria-current")}
  if(push&&location.hash!=="#/"+tab)history.pushState(null,"","#/"+tab);
  const node=target?$(target):null;
  if(node){for(let d=node.closest("details");d;d=d.parentElement.closest("details"))d.open=true;node.scrollIntoView({block:"start"});const h=node.matches("h1,h2,h3")?node:node.querySelector("h2,h3,summary");if(focus&&h){if(!h.hasAttribute("tabindex")&&!h.matches("summary"))h.setAttribute("tabindex","-1");h.focus({preventScroll:true})}}
  else{window.scrollTo(0,0);if(focus)document.querySelector("#"+tab+" h1")?.focus({preventScroll:true})}
  if(typeof consoleTabShown==="function")consoleTabShown(tab);
}
for(const b of document.querySelectorAll("[data-tab]"))b.addEventListener("click",()=>go(b.dataset.tab));
window.addEventListener("popstate",()=>{if(!$("app").hidden&&(!location.hash||location.hash.startsWith("#/")))go(currentTab(),null,{push:false})});
document.querySelector(".skip").addEventListener("click",e=>{e.preventDefault();$("main").focus()});

/* ---------- Session ---------- */
function enterWorkspace(){$("signin").hidden=true;$("app").hidden=false;go(currentTab(),null,{focus:false,push:false})}
async function loadProjects(){
  if(typeof advancedClear==="function")advancedClear();
  let rows=(await api("/projects")).sort((a,b)=>a.name.localeCompare(b.name));
  options("projects",rows,r=>r.name,r=>r.id);
  pid=$("projects").value;
  if(pid)await refresh();
  else{project=null;if(typeof inventoryRefresh==="function")inventoryRefresh(null);if(typeof consoleRefresh==="function")consoleRefresh(null);message("Create a project to begin.")}
}
async function refresh(){
  const owner=pid,p=await api(endpoint());
  if(pid!==owner)return;
  project=p;
  table("assetsTable",p.assets,["asset_id","hostname","type","zone","criticality","environment","ip_address","os","os_version","software","software_version","model","firmware_version"]);
  table("findingsTable",p.findings,["asset_id","advisory_id","status","score","source","fixed_version"]);
  const previousSnapshot=$("snapshots").value;
  options("snapshots",p.snapshots,r=>fmtTime(r.created)+(r.digest===p.model_digest?" (matches current model)":""),r=>r.id);
  const previousSimulation=$("pastSimulations").value;
  options("pastSimulations",[{id:""},...[...(p.simulations||[])].reverse()],r=>r.id?fmtTime(r.created)+": "+r.failed.join(", ")+" fails, "+r.affected.length+" down":"Choose a recorded simulation",r=>r.id);
  if([...$("pastSimulations").options].some(o=>o.value===previousSimulation))$("pastSimulations").value=previousSimulation;
  if(p.snapshots.length&&!p.snapshots.some(s=>s.id===previousSnapshot))$("snapshots").value=p.snapshots[p.snapshots.length-1].id;
  options("failedAsset",[...p.assets].sort((a,b)=>b.criticality-a.criticality||a.hostname.localeCompare(b.hostname)),r=>r.hostname+" ("+r.asset_id+", C"+r.criticality+")",r=>r.asset_id);
  options("failedAsset2",[{asset_id:"",hostname:"None",criticality:0},...[...p.assets].sort((a,b)=>a.hostname.localeCompare(b.hostname))],r=>r.asset_id?r.hostname+" ("+r.asset_id+")":"None",r=>r.asset_id);
  const hostName=id=>p.assets.find(a=>a.asset_id===id)?.hostname||id;
  table("relationsTable",p.relationships.map(r=>({asset:hostName(r.source_id),relation:r.relation_type.replace("_"," "),target:hostName(r.target_id),group:r.group||(["depends_on","runs_on","attached_to"].includes(r.relation_type)?"(mandatory)":"(no failure impact)")})),["asset","relation","target","group"]);
  options("runs",p.labs,r=>(templates[r.template]?.title||r.template)+", "+r.state+" · "+r.id.slice(0,8),r=>r.id);
  options("recoveryRuns",p.recovery||[],r=>(r.spec?.title||r.template)+", "+r.state+" · "+r.id.slice(0,8),r=>r.id);
  options("missionRuns",p.missions||[],r=>(trainingCatalog.missions.find(m=>m.id===r.template)?.title||r.template)+", "+r.state+" · "+r.id.slice(0,8),r=>r.id);
  options("graphZone",["All zones",...new Set(p.assets.map(a=>a.zone))],x=>x,x=>x);
  options("labSnapshot",[{id:"",created:""},...p.snapshots],r=>r.id?fmtTime(r.created):"Generic drill (no snapshot)",r=>r.id);
  options("labTarget",[{asset_id:"",hostname:"No target"},...p.assets],r=>r.hostname,r=>r.asset_id);
  drawGraph();
  if(typeof advancedRefresh==="function")await advancedRefresh(p);
  if(pid!==owner)return;
  const providers=await api(endpoint("/ai-providers"));
  if(pid===owner){for(const id of ["mentorProvider","scenarioProvider"])options(id,providers,x=>x.label+" ("+x.model+")",x=>x.id);$("mentorConsent").checked=false;$("scenarioConsent").checked=false}
  if(pid===owner&&typeof inventoryRefresh==="function")inventoryRefresh(p);
  if(pid===owner&&typeof consoleRefresh==="function")consoleRefresh(p);
}
async function connectSession(){
  await loadProjects();
  await operatorCatalog();
  // Quick drills are retired (ADR-0013); the catalogue may already be gone (410).
  templates=await api("/lab-templates").catch(()=>({}));
  options("templates",Object.entries(templates),r=>r[1].title,r=>r[0]);
  trainingCatalog=await api("/training/catalog");
  options("missionTemplates",trainingCatalog.missions,r=>r.title,r=>r.id);
  options("recoveryTemplates",trainingCatalog.recovery,r=>r.title,r=>r.id);
  if(typeof advancedCatalog==="function")await advancedCatalog();
  enterWorkspace();
}
bind("connect",async()=>{if(typeof clearBrowserSession==="function")clearBrowserSession();token=$("token").value.trim();if(!token)throw Error("Enter the operator token");try{await connectSession();$("token").value=""}catch(e){token="";throw e}});
$("signinForm").addEventListener("submit",e=>{e.preventDefault();$("connect").click()});
$("signOut").addEventListener("click",()=>{if(!$("sessionLogout").hidden){$("sessionLogout").click();return}token="";location.replace(location.origin+"/")});
function resetProjectView(){
  flowRefresh(null);
  operatorRefresh(null);
  lastImpact=null;queueCache=null;incidentRunsCache=[];$("failedAsset2").value="";
  for(const input of document.querySelectorAll('#app input[type="file"]'))input.value="";
  for(const id of ["question","labResult","missionStage","recoveryStage","patchTable","exposureSummary","impactResult","nodeDetail","assetsResult","relationsResult","componentsResult","intelResult","correlationResult","architectureResults","reportView","graph","inventoryMap"])$(id).replaceChildren();
  if(typeof advancedClear==="function")advancedClear();
  if(typeof inventoryReset==="function")inventoryReset();
}
bind("create",async()=>{
  const name=$("projectName").value.trim();if(!name)throw Error("Enter a project name");
  const r=await api("/projects","POST",{name});$("projectName").value="";
  await loadProjects();
  if(r?.id&&[...$("projects").options].some(o=>o.value===r.id)&&$("projects").value!==r.id){$("projects").value=r.id;pid=r.id;resetProjectView();await refresh()}
  go("home");
});
$("projects").addEventListener("change",async()=>{pid=$("projects").value;resetProjectView();try{await refresh()}catch(e){message(e.message,true)}});
$("sessionLogout").addEventListener("click",()=>{$("app").hidden=true;message("Signing out…")});

/* ---------- Imports ---------- */
async function file(id){const f=$(id).files[0];if(!f)throw Error("Choose a file first");if(f.size>2000000)throw Error("File is larger than 2 MB");return f}
function importResult(root,r,noun){
  root.replaceChildren();
  if(r.committed)root.append(notice("Imported "+r.rows+" "+noun+(r.rows===1?"":"s")+".","ok"));
  else if(r.errors.length)root.append(notice(r.errors.length+(r.errors.length===1?" row has":" rows have")+" errors. Nothing was imported. Fix the rows below and try again.","bad"));
  else root.append(notice("File is valid: "+r.rows+" "+noun+(r.rows===1?"":"s")+" ready. Nothing has been imported yet.",""));
  if(r.updates)root.append(el("p",r.updates+(r.updates===1?" row updates an existing asset":" rows update existing assets")+". Columns that are not in the file keep their current values.","hint"));
  if(r.ignored_columns?.length)root.append(el("p","Ignored columns: "+r.ignored_columns.join(", ")+". Attribute columns are named attr.<attribute>, for example attr.base_os.","hint"));
  if(r.errors.length)root.append(simpleTable(r.errors.slice(0,100),["row","error"],["Row","Problem"]));
  if(r.preview?.length){const d=el("details"),s=el("summary","Preview of first "+r.preview.length+" rows");d.append(s,simpleTable(r.preview,Object.keys(r.preview[0])));root.append(d)}
}
/* A commit names the model revision on screen, so a stale import is refused (409) instead of overwriting another edit. */
async function csvImport(fileId,path,result,commit,noun){
  const owner=pid,url=endpoint(path),revision=project.revision;
  const f=await file(fileId),text=await f.text();
  if(pid!==owner)throw Error("Project changed. Choose the file again.");
  if(commit&&fileId==="componentsFile"&&project.components?.length&&!window.confirm("Replace all software lists in this project with "+f.name+"?"))return;
  const r=await api(url,"POST",{text,commit,revision});
  if(pid!==owner)return;
  importResult($(result),r,noun);
  if(r.committed){markModelChanged();await refresh()}
}
bind("previewAssets",()=>csvImport("assetsFile","/assets/import","assetsResult",false,"asset"));bind("commitAssets",()=>csvImport("assetsFile","/assets/import","assetsResult",true,"asset"));
bind("previewRelations",()=>csvImport("relationsFile","/relationships/import","relationsResult",false,"relationship"));bind("commitRelations",()=>csvImport("relationsFile","/relationships/import","relationsResult",true,"relationship"));
bind("previewComponents",()=>csvImport("componentsFile","/components/import","componentsResult",false,"component"));
bind("commitComponents",()=>csvImport("componentsFile","/components/import","componentsResult",true,"component"));
bind("importAdvisories",async()=>{const owner=pid;let f=await file("advisoryFile");let data;try{data=JSON.parse(await f.text())}catch(_){throw Error("Advisory file is not valid JSON")}if(pid!==owner)throw Error("Project changed");await api(endpoint("/advisories"),"PUT",data);if(pid===owner)await refresh()});

/* ---------- Impact ---------- */
bind("snapshot",async()=>{const r=await api(endpoint("/snapshots"),"POST");await refresh();$("snapshots").value=r.id});
/* Every name, criticality, zone and link in a result comes from the snapshot it was computed on (r.model),
   never from the current project (audit A12). */
function impactView(r){
  const root=$("impactResult");root.replaceChildren();
  const model=r.model||{assets:[],relationships:[]},byId=new Map(model.assets.map(a=>[a.asset_id,a]));
  const nameOf=id=>byId.get(id)?.hostname||id;
  const failed=r.failed.map(nameOf).join(" and "),verb=r.failed.length>1?"fail":"fails",others=r.affected.filter(a=>!r.failed.includes(a)),crit=r.critical_affected.filter(a=>!r.failed.includes(a));
  const exhausted=r.redundancy?.exhausted||{},reduced=r.redundancy?.reduced||[];
  const kept=new Set(reduced.map(x=>x.asset_id)).size,tail=kept?" "+kept+" more keep"+(kept===1?"s":"")+" running on reduced redundancy.":"";
  if(r.model_status!=="current")root.append(notice(r.model_status==="snapshot_deleted"?"The snapshot of this result was deleted; names and links cannot be shown.":"Historical result. The model has changed since this snapshot. Names, criticality, zones and links below are the snapshot's, as simulated; save a new snapshot to simulate the current model.","warn"));
  root.append(notice(others.length?"If "+failed+" "+verb+", "+others.length+" dependent asset"+(others.length===1?"":"s")+" go"+(others.length===1?"es":"")+" down"+(crit.length?", including "+crit.length+" with criticality 4–5.":".")+tail:"If "+failed+" "+verb+", no other modeled asset goes down."+tail,others.length?(crit.length?"bad":"warn"):reduced.length?"warn":"ok"));
  if(others.length){
    const rows=others.map(a=>{const x=byId.get(a),g=exhausted[a];return {asset:nameOf(a),criticality:x?x.criticality:"",zone:x?x.zone:"",path:(r.paths[a]||[]).map(nameOf).join(" → ")+(g?" (every member of group "+g.group+" is down: "+g.members.map(nameOf).join(", ")+")":"")}}).sort((a,b)=>(b.criticality||0)-(a.criticality||0));
    const t=simpleTable(rows,["asset","criticality","zone","path"],["Affected asset","Criticality","Zone","Failure path"]);t.id="impactTable";root.append(t);
  }
  if(reduced.length){
    root.append(el("h3","Running on reduced redundancy"));
    root.append(simpleTable(reduced.map(x=>({asset:nameOf(x.asset_id),group:x.group,down:x.unavailable.map(nameOf).join(", "),up:x.available.map(nameOf).join(", ")})),["asset","group","down","up"],["Asset","Redundancy group","Members down","Members still available"]));
    root.append(el("p","These assets stay up only while the remaining members hold. A further failure in the group takes them down.","hint"));
  }
  const snap=project?.snapshots.find(s=>s.id===r.snapshot_id);
  root.append(el("p","Simulated "+fmtTime(r.created)+" on the snapshot saved "+(snap?fmtTime(snap.created):"earlier")+" (content "+String(r.snapshot_digest||"").slice(7,19)+").","hint"),el("p",r.assumptions.join(" "),"hint"),rawDetails(r));
}
bind("simulate",async()=>{
  if(!$("snapshots").value)throw Error("Save a snapshot first");
  const failed=[...new Set([$("failedAsset").value,$("failedAsset2").value].filter(Boolean))];
  const owner=pid,r=await api(endpoint("/simulations"),"POST",{snapshot_id:$("snapshots").value,failed});
  if(pid!==owner)return;
  lastImpact=r;impactView(r);await refresh();$("pastSimulations").value=r.id;
});
bind("openSimulation",async()=>{
  const id=$("pastSimulations").value;if(!id)throw Error("Choose a recorded simulation");
  const owner=pid,r=await api(endpoint("/simulations/"+encodeURIComponent(id)));
  if(pid!==owner)return;
  lastImpact=r;impactView(r);drawGraph();
});
function drawGraph(){if(!project||$("impact").hidden)return;const shown=lastImpact?.model?{assets:lastImpact.model.assets,relationships:lastImpact.model.relationships}:project;CyberGraph.render($("graph"),shown,$("graphZone").value,$("graphSearch").value,a=>{show("nodeDetail",a);$("failedAsset").value=a.asset_id},lastImpact,{group:$("graphGroup").value})}
$("graphZone").addEventListener("change",drawGraph);
$("graphGroup").addEventListener("change",drawGraph);
$("graphSearch").addEventListener("input",drawGraph);
bind("graphReset",async()=>{$("graphSearch").value="";$("graphZone").value="All zones";$("failedAsset2").value="";lastImpact=null;$("impactResult").replaceChildren();drawGraph()});

/* ---------- Quick drills ---------- */
function displayLab(run){
  const q=$("question");q.replaceChildren();$("labResult").replaceChildren();
  const t=templates[run.template];
  q.append(el("h3",(t?.title||run.template)+" ("+run.state+")"));
  if(run.state!=="ready"){if(run.error)q.append(notice(run.error,"bad"));$("labResult").append(summarize(run),rawDetails(run));return}
  if(!t)return;
  if(run.scenario)q.append(el("p",run.scenario.objective+" Target: "+run.scenario.hostname+" in "+run.scenario.zone+". Estimated affected assets: "+run.scenario.simulated_affected+"."));
  q.append(el("p",t.question,"title"));
  t.choices.forEach((choice,i)=>{let b=el("button",choice,"choice");b.type="button";b.addEventListener("click",async()=>{try{displayLab(await api(endpoint("/labs/"+run.id+"/answer"),"POST",{choice:i}));await refresh()}catch(e){message(e.message,true)}});q.append(b)});
}
bind("startLab",async()=>{let r=await api(endpoint("/labs"),"POST",{template:$("templates").value,snapshot_id:$("labSnapshot").value||null,target:$("labSnapshot").value?($("labTarget").value||null):null});await refresh();$("runs").value=r.id;displayLab(r)});
bind("refreshLab",async()=>{if(!$("runs").value)throw Error("No previous drill runs");displayLab(await api(endpoint("/labs/"+$("runs").value)));await refresh()});
bind("stopLab",async()=>{if(!$("runs").value)throw Error("No drill run selected");displayLab(await api(endpoint("/labs/"+$("runs").value+"/stop"),"POST"));await refresh()});

/* ---------- Evidence triage and exports ---------- */
bind("analyze",async()=>{let f=await file("evidenceFile");if(f.size>250000)throw Error("Evidence limit is 250 KB");let bytes=new Uint8Array(await f.arrayBuffer()),raw="";for(let i=0;i<bytes.length;i+=8192)raw+=String.fromCharCode(...bytes.subarray(i,i+8192));show("evidenceResult",await api(endpoint("/evidence"),"POST",{kind:$("evidenceKind").value,content_base64:btoa(raw)}));await refresh()});
function download(data,name){const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"})),a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
bind("report",async()=>download(await api(endpoint("/report")),"cyberforge-report.json"));

/* ---------- Public intelligence lookups ---------- */
function cveView(r){
  const root=$("intelResult");root.replaceChildren();root.append(el("h3",r.id));
  const s=r.sources||{},nvd=s.nvd||{},kev=s.kev||{},epss=s.epss||{};
  const row=el("p");
  row.append(kev.status==="found"?badge("Known exploited (CISA KEV)","bad"):kev.status==="not_listed"?badge("Not in CISA KEV"):badge("KEV unavailable","warn"));
  if(epss.status==="found"){const e=epss.data||{};row.append(badge("EPSS "+(Number(e.epss)*100).toFixed(1)+"% (percentile "+Math.round(Number(e.percentile)*100)+")",Number(e.epss)>=0.1?"warn":""))}
  else row.append(badge(epss.status==="not_listed"?"No EPSS score":"EPSS unavailable"));
  const metrics=nvd.data?.metrics||{},cvss=(metrics.cvssMetricV40||metrics.cvssMetricV31||metrics.cvssMetricV30||[])[0]?.cvssData;
  if(cvss)row.append(badge("CVSS "+cvss.baseScore+" "+(cvss.baseSeverity||""),cvss.baseScore>=9?"bad":cvss.baseScore>=7?"warn":""));
  root.append(row);
  if(nvd.status==="found"){root.append(el("p",nvd.data.description||"No NVD description."));if(nvd.data.status)root.append(el("p","NVD status: "+nvd.data.status,"hint"))}
  else root.append(el("p",nvd.status==="not_listed"?"NVD has no record for this ID.":"NVD was unavailable. Try again later.","hint"));
  if(kev.status==="found"&&kev.data?.requiredAction)root.append(notice("CISA required action: "+kev.data.requiredAction+(kev.data.dueDate?" (federal due date "+kev.data.dueDate+")":""),"bad"));
  root.append(el("p",r.limitations+" Checked "+fmtTime(r.checked_at)+".","hint"),rawDetails(r));
}
function packageView(r){
  const root=$("intelResult");root.replaceChildren();root.append(el("h3",r.ecosystem+" "+r.name+" "+r.version));
  root.append(r.findings.length?notice(r.findings.length+" OSV record"+(r.findings.length===1?"":"s")+" match this exact version"+(r.truncated?" (truncated)":"")+".","warn"):notice("OSV returned no records for this exact version.",""));
  if(r.findings.length)root.append(simpleTable(r.findings.slice(0,50),["id","aliases","summary"],["OSV ID","Aliases","Summary"]));
  root.append(el("p",r.limitations,"hint"),rawDetails(r));
}
bind("lookupCve",async()=>{cveView(await api(endpoint("/intelligence/cve"),"POST",{cve:$("cveId").value}));await refresh()});
bind("lookupPackage",async()=>{packageView(await api(endpoint("/intelligence/package"),"POST",{ecosystem:$("ecosystem").value,name:$("packageName").value,version:$("packageVersion").value}));await refresh()});
bind("correlate",async()=>{const r=await api(endpoint("/intelligence/correlate"),"POST",{consent_public_lookup:$("publicConsent").checked});show("correlationResult",r);await refresh()});

/* ---------- Missions and recovery ---------- */
function appendText(root,tag,text){const e=document.createElement(tag);e.textContent=String(text);root.append(e);return e}
function actionButton(root,label,fn){let b=appendText(root,"button",label);b.type="button";b.addEventListener("click",async()=>{b.disabled=true;try{await fn()}catch(e){message(e.message,true)}finally{b.disabled=false}});return b}
function missionView(run){let root=$("missionStage");root.replaceChildren();let owner=pid;appendText(root,"h3",run.title);appendText(root,"p","Stage "+Math.min(run.step+1,run.total)+" of "+run.total).className="hint";for(const h of run.history){const p=appendText(root,"p","");p.className="notice";p.append(el("strong",h.decision+". "),document.createTextNode(h.consequence))}if(run.state==="completed"){appendText(root,"h3","Score: "+run.score+"%");return}appendText(root,"p",run.evidence);appendText(root,"p",run.question).className="title";for(const c of run.choices)actionButton(root,c.label,async()=>{if(pid!==owner)throw Error("Project changed");let r=await api(endpoint("/missions/"+run.id+"/decision"),"POST",{step:run.step,choice:c.id});if(pid===owner){missionView(r);await refresh()}}).className="choice"}
bind("missionStart",async()=>{const owner=pid;let r=await api(endpoint("/missions"),"POST",{template:$("missionTemplates").value});if(pid!==owner)return;await refresh();if(pid!==owner)return;$("missionRuns").value=r.id;missionView(r)});
bind("missionResume",async()=>{const owner=pid;if(!$("missionRuns").value)throw Error("No previous mission runs");const r=await api(endpoint("/missions/"+$("missionRuns").value));if(pid===owner)missionView(r)});
function timelineList(root,entries){if(!entries?.length)return;const ul=el("ul",null,"timeline");for(const e of entries)ul.append(el("li",typeof e==="string"?e:Object.entries(e).map(([k,v])=>humanKey(k)+": "+(Array.isArray(v)?v.join(", ")||"none":isScalar(v)?scalarText(v):JSON.stringify(v))).join("; ")));root.append(ul)}
function recoveryView(run){
  let root=$("recoveryStage");root.replaceChildren();let owner=pid;
  appendText(root,"h3",run.spec.title);appendText(root,"p",run.spec.briefing);
  const status=el("p");status.append(badge(run.mode==="kubernetes"?"Synthetic Kubernetes workloads":"Logical evaluation"),badge("State: "+run.state),badge(run.state==="completed"?"Final modeled objectives: "+run.score+"%":"Incomplete · modeled progress "+run.assessment.score+"%",run.state==="completed"&&run.score===100?"ok":""));root.append(status);
  appendText(root,"h3","Evidence");timelineList(root,run.spec.evidence);
  let list=document.createElement("div");list.className="recovery-assets";root.append(list);
  for(const a of run.spec.assets){let box=document.createElement("article");box.className="panel";list.append(box);appendText(box,"strong",a.hostname);const state=run.assessment.states[a.asset_id];const sp=el("p");sp.append(badge(state,state==="healthy"?"ok":state==="offline"?"bad":"warn"));box.append(sp);let observed=(run.observed||{})[a.asset_id];if(observed){appendText(box,"p","Pods ready: "+(observed.ready??"pending")+" of "+observed.desired).className="hint";if(observed.profile)appendText(box,"p","Training profile: "+observed.profile+", readiness probes").className="hint"};if(["active","ready","provisioning"].includes(run.state))actionButton(box,run.failed.includes(a.asset_id)?"Restore":"Inject outage",async()=>{if(pid!==owner)throw Error("Project changed");let failed=run.failed.includes(a.asset_id)?run.failed.filter(x=>x!==a.asset_id):[...run.failed,a.asset_id];let r=await api(endpoint("/recovery/"+run.id+"/change"),"POST",{failed});if(pid===owner)recoveryView(r)})}
  if(["active","ready"].includes(run.state))actionButton(root,"Finish and score",async()=>{if(pid!==owner)throw Error("Project changed");const r=await api(endpoint("/recovery/"+run.id+"/finish"),"POST");if(pid===owner){recoveryView(r);await refresh()}}).className="primary";
  if(["active","requested","ready","provisioning","stopping"].includes(run.state))actionButton(root,"Stop lab",async()=>{if(pid!==owner)throw Error("Project changed");const r=await api(endpoint("/recovery/"+run.id+"/stop"),"POST");if(pid===owner){recoveryView(r);await refresh()}}).className="danger";
  if(typeof checkpointControls==="function")checkpointControls(root,run,owner);
  if(run.timeline?.length){appendText(root,"h3","Timeline");timelineList(root,run.timeline)}
}
bind("recoveryStart",async()=>{const owner=pid;let r=await api(endpoint("/recovery"),"POST",{template:$("recoveryTemplates").value});if(pid!==owner)return;await refresh();if(pid!==owner)return;$("recoveryRuns").value=r.id;recoveryView(r)});
bind("recoveryRefresh",async()=>{const owner=pid;if(!$("recoveryRuns").value)throw Error("No previous recovery runs");const r=await api(endpoint("/recovery/"+$("recoveryRuns").value));if(pid===owner)recoveryView(r)});
bind("patchPlan",async()=>{if(typeof loadQueue==="function")await loadQueue()});
bind("behaviorAnalyze",async()=>{let events;try{events=JSON.parse($("behavior").value)}catch(_){throw Error("Behavioral events must be a JSON list")}show("behaviorResult",await api(endpoint("/evidence/behavior"),"POST",{events}))});
for(const [selectId,consentId] of [["mentorProvider","mentorConsent"],["scenarioProvider","scenarioConsent"]])$(selectId).addEventListener("change",()=>{$(consentId).checked=false});
bind("mentorAsk",async()=>{const owner=pid,provider=$("mentorProvider").value;if(!provider||!$("mentorConsent").checked)throw Error("Select an approved provider and confirm consent");$("mentorConsent").checked=false;const r=await api(endpoint("/mentor"),"POST",{question:$("mentorQuestion").value,provider,consent:true});if(pid===owner){const root=$("mentorResult");root.replaceChildren();for(const para of String(r.answer||"").split(/\n{2,}/))root.append(el("p",para));root.append(el("p",(r.warning||"AI-generated guidance; verify against evidence.")+(r.model?" Model: "+r.model+".":""),"hint"));$("mentorConsent").checked=false}});
