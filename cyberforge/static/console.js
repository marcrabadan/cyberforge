"use strict";
/* Product experience layer: readiness overview, remediation queue, exercise library,
   sample environment and printable readiness report. It only calls existing API
   endpoints and only shows numbers computed from project data. */
let incidentRunsCache=[], queueCache=null, queueTotal=0, queueOwner="", queueSort="score", queueLimit=50;

const KIND_LABEL={study:"Operator case",flow:"Flow practice",incident:"Incident command",recovery:"Recovery lab",mission:"Decision mission",drill:"Quick drill"};
const RUNNER={study:"operatorPanel",flow:"flowPanel",incident:"incidentRunner",recovery:"recoveryRunner",mission:"missionRunner",drill:"drillRunner"};

function exerciseCount(p){return [...(p.my_cases||[]),...(p.missions||[]),...(p.recovery||[]),...incidentRunsCache].filter(r=>r.state==="completed").length}
function kevAdvisories(p){return new Set((p.advisories||[]).filter(a=>a.known_exploited).map(a=>a.id))}
function isKev(row,kev){return !!row.known_exploited||kev.has(row.advisory_id)}
function latestSnapshot(){return project?.snapshots?.length?project.snapshots[project.snapshots.length-1]:null}
function button(text,cls,fn){const b=el("button",text,cls);b.type="button";b.addEventListener("click",async()=>{b.disabled=true;try{await fn()}catch(e){message(e.message,true)}finally{b.disabled=false}});return b}

const STEPS=[
  {title:"Build your inventory",detail:"Add assets in the inventory, or import them from CSV or infrastructure-as-code files.",done:p=>p.assets.length>0,tab:"inventory",target:"invListTitle",cta:"Open inventory"},
  {title:"Record how things connect",detail:"Where each asset runs, which networks it uses and what it depends on.",done:p=>p.relationships.some(r=>["depends_on","runs_on","attached_to"].includes(r.relation_type)),tab:"inventory",target:"invListTitle",cta:"Open inventory"},
  {title:"Add vulnerability sources",detail:"Advisories or software components to match against the model.",done:p=>(p.advisories||[]).length>0||(p.components||[]).length>0,tab:"exposure",target:"sourcesTitle",cta:"Add sources"},
  {title:"Simulate an outage",detail:"See the blast radius of a critical asset in a saved snapshot.",done:p=>(p.simulations||[]).length>0,tab:"impact",target:"blastRadius",cta:"Open blast radius"},
  {title:"Rehearse an incident",detail:"Complete a scored exercise, ideally on your own model.",done:p=>exerciseCount(p)>0,tab:"exercises",target:"libraryTitle",cta:"Browse exercises"},
];

/* ---------- Home ---------- */
function renderMetrics(p){
  const root=$("metrics");root.replaceChildren();
  if(!p)return;
  const kev=kevAdvisories(p),known=p.findings.filter(f=>isKev(f,kev)).length;
  const rows=[
    ["Assets",p.assets.length,p.assets.filter(a=>a.criticality>=4).length+" with criticality 4–5"],
    ["Dependencies",p.relationships.filter(r=>r.relation_type==="depends_on").length,p.relationships.length+" relationships in total"],
    ["Exposure candidates",p.findings.length,"On "+new Set(p.findings.map(f=>f.asset_id)).size+" assets"],
    ["Known exploited",known,known?"Listed as exploited by the source":"None among candidates",known>0],
    ["Completed exercises",exerciseCount(p)+(p.my_flows||[]).filter(r=>r.state==="completed").length,(p.snapshots.length)+" snapshot"+(p.snapshots.length===1?"":"s")+" saved"],
  ];
  for(const [name,value,detail,alert] of rows){const m=el("div",null,"metric"+(alert?" alert":""));m.append(el("strong",value),el("span",name,"metric-name"),el("small",detail));root.append(m)}
}
function renderChecklist(p){
  const list=$("homeChecklist"),next=$("homeNext");list.replaceChildren();next.replaceChildren();
  if(!p){next.append(el("p","Create a project to start. A project holds one infrastructure model and its exercises."),button("Name a project","primary",async()=>$("projectName").focus()));return}
  let current=-1;
  STEPS.forEach((s,i)=>{
    const done=s.done(p);if(!done&&current<0)current=i;
    const li=el("li",null,done?"done":i===current?"current":"");
    const text=el("div");text.append(el("span",s.title,"step-title"),el("span",done?"Done.":s.detail,"step-detail"));
    li.append(text);
    li.append(done||i===current?el("span",""):button(s.cta,"link",async()=>go(s.tab,s.target)));
    list.append(li);
  });
  if(current>=0){const s=STEPS[current];next.append(el("p","Next step"),el("strong",s.title),el("p",s.detail),button(s.cta,"primary",async()=>go(s.tab,s.target)))}
  else next.append(el("p","Every step is done. Export a readiness report as evidence of what you modeled, simulated and rehearsed."),button("Build readiness report","primary",async()=>go("governance","readinessReport")));
  $("sampleLoad").hidden=!!(p.assets.length||p.advisories?.length||p.snapshots.length);
}
function renderActivity(p){
  const root=$("homeActivity");root.replaceChildren();
  if(!p){root.append(el("p","No project selected.","summary-line"));return}
  const items=[
    ...(p.my_cases||[]).map(r=>({kind:"study",id:r.id,title:r.title,state:r.state})),
    ...(p.my_flows||[]).map(r=>({kind:"flow",id:r.id,title:r.title,state:r.state})),
    ...incidentRunsCache.map(r=>({kind:"incident",id:r.id,title:r.title,state:r.state})),
    ...(p.recovery||[]).map(r=>({kind:"recovery",id:r.id,title:r.spec?.title||r.template,state:r.state})),
    ...(p.missions||[]).map(r=>({kind:"mission",id:r.id,title:trainingCatalog.missions.find(m=>m.id===r.template)?.title||r.template,state:r.state})),
  ];
  if(!items.length){root.append(el("p","No exercises yet. Start with one that uses your own model.","summary-line"),button("Browse exercises","",async()=>go("exercises","libraryTitle")));return}
  const groups={study:[],flow:[],incident:[],recovery:[],mission:[],drill:[]};for(const x of items)groups[x.kind].push(x);
  const recent=Object.values(groups).flatMap(g=>g.slice(-3).reverse()).slice(0,8);
  const ul=el("ul",null,"library");
  for(const x of recent){const li=el("li"),text=el("div");text.append(el("div",x.title,"title"));const meta=el("div",null,"detail");meta.append(badge(KIND_LABEL[x.kind]),badge(x.state,x.state==="completed"?"ok":["failed","stopped","expired"].includes(x.state)?"warn":""));text.append(meta);li.append(text,button("Open","",async()=>openRun(x)));ul.append(li)}
  root.append(ul);
}
function openRun(x){
  go("exercises",RUNNER[x.kind]);
  const map={study:["operatorAttempts","operatorOpen"],flow:["flowRuns","flowOpen"],incident:["incidentRuns","incidentResume"],recovery:["recoveryRuns","recoveryRefresh"],mission:["missionRuns","missionResume"],drill:["runs","refreshLab"]}[x.kind];
  $(map[0]).value=x.id;$(map[1]).click();
}
function renderHomeExposure(){
  const root=$("homeExposure");root.replaceChildren();const p=project;
  if(!p){root.append(el("p","No project selected.","summary-line"));return}
  if(!p.findings.length){root.append(el("p",p.assets.length?"No candidates yet. Add advisories or software components to see which vulnerabilities threaten critical services.":"Import assets first, then add vulnerability sources.","summary-line"));return}
  if(!queueCache||queueOwner!==pid){root.append(el("p","Loading remediation queue…","summary-line"));return}
  const kev=kevAdvisories(p),groups=new Map();
  for(const r of sortedQueue()){if(!groups.has(r.advisory_id))groups.set(r.advisory_id,[]);groups.get(r.advisory_id).push(r)}
  const ul=el("ul",null,"queue compact");
  for(const [id,rows] of [...groups].slice(0,3)){
    const top=rows[0],size=r=>[reach(r).blast.length,reach(r).crit.length],worst=rows.reduce((m,r)=>{const a=size(r),b=size(m);return a[0]>b[0]||a[0]===b[0]&&a[1]>b[1]?r:m},top),w=reach(worst),li=el("li");
    const score=el("div",null,"score");score.append(document.createTextNode(Math.max(...rows.map(r=>r.score))),el("small","max score"));
    const body=el("div");body.append(el("div",id+" in "+(top.product||"component")+(top.version?" "+top.version:""),"title"));
    body.append(el("div","On "+rows.length+" asset"+(rows.length===1?"":"s")+". Largest blast radius: "+w.blast.length+" dependent"+(w.blast.length===1?"":"s")+(w.crit.length?" ("+w.crit.length+" critical)":"")+" from "+assetName(worst.asset_id)+".","detail"));
    const tags=el("p");if(rows.some(r=>isKev(r,kev)))tags.append(badge("Known exploited in the wild","bad"));tags.append(top.fixed_version?badge("Fixed in "+top.fixed_version,"ok"):badge("No fixed version recorded"));body.append(tags);
    li.append(score,body);ul.append(li);
  }
  root.append(ul,button("Open remediation queue ("+queueTotal+")","",async()=>go("exposure")));
}

/* ---------- Remediation queue ---------- */
function reach(r){return {blast:r.affected_if_offline.filter(a=>a!==r.asset_id),crit:r.critical_affected.filter(a=>a!==r.asset_id)}}
/* The server ranks every finding before it returns a page (audit D4), so the order is never a re-sort of a truncated list. */
function sortedQueue(){return [...(queueCache||[])]}
const STATUS={candidate:["Exact version match",""],unknown_version:["Version unknown","warn"],package_candidate:["Package match (OSV)",""],stale_candidate:["Package data older than 24 h","warn"]};
function queueList(rows,compact=false){
  const kev=kevAdvisories(project),ul=el("ul",null,"queue"+(compact?" compact":""));
  for(const r of rows){
    const a=project.assets.find(x=>x.asset_id===r.asset_id)||{hostname:r.asset_id,zone:"",criticality:"?"};
    const {blast,crit}=reach(r),li=el("li");
    const score=el("div",null,"score");score.append(document.createTextNode(r.score),el("small","score"));
    const body=el("div");
    body.append(el("div",r.advisory_id+" in "+(r.product||"component")+(r.version?" "+r.version:""),"title"));
    body.append(el("div",a.hostname+" ("+r.asset_id+"), "+(a.zone||"no zone")+", criticality "+a.criticality,"detail"));
    const kept=(r.reduced_redundancy||[]).map(assetName);
    body.append(el("div",(blast.length?"Blast radius: "+blast.length+" dependent"+(blast.length===1?"":"s")+(crit.length?" ("+crit.length+" critical)":"")+" if it fails or goes offline to patch.":"No dependent goes down if it fails or goes offline to patch.")+(kept.length?" Redundancy keeps "+kept.join(", ")+" running; patch one group member at a time.":""),"reach"));
    const tags=el("p");
    if(isKev(r,kev))tags.append(badge("Known exploited in the wild","bad"));
    if(crit.length)tags.append(badge("Reaches critical services","warn"));
    const [label,kind]=STATUS[r.status]||[r.status,""];tags.append(badge(label,kind));
    tags.append(r.fixed_version?badge("Fixed in "+r.fixed_version,"ok"):badge("No fixed version recorded"));
    body.append(tags);
    li.append(score,body);
    if(!compact){
      const actions=el("div",null,"row-actions");
      actions.append(button("Show blast radius","",async()=>showBlast(r.asset_id)),
        button("Rehearse incident","",async()=>rehearse(r.asset_id)));
      if(r.status==="candidate"&&r.version&&r.fixed_version&&r.version!==r.fixed_version)
        actions.append(button("Rehearse patch","",()=>loadEstateTargets(r)));
      li.append(actions);
    }
    ul.append(li);
  }
  return ul;
}
function renderQueue(){
  const root=$("patchTable"),summary=$("exposureSummary");root.replaceChildren();summary.replaceChildren();
  if(!project)return;
  if(!queueCache||queueOwner!==pid){summary.textContent=project.findings.length?"Loading…":"";}
  if(!project.findings.length){root.append(el("p",project.assets.length?"No candidate vulnerabilities. Import advisories or check public components below.":"Import assets first. Candidates are matched against asset OS, firmware and software components.","summary-line"));return}
  if(!queueCache||queueOwner!==pid)return;
  const kev=kevAdvisories(project),rows=sortedQueue();
  const critReach=rows.filter(r=>reach(r).crit.length).length,known=rows.filter(r=>isKev(r,kev)).length;
  summary.textContent=queueTotal+" candidate"+(queueTotal===1?"":"s")+(rows.length<queueTotal?" (the first "+rows.length+" in this order are loaded)":"")+". Of those loaded: "+new Set(rows.map(r=>r.asset_id)).size+" asset"+(rows.length===1?"":"s")+", "+known+" listed as exploited by the source, "+critReach+" with critical dependents if the asset goes offline. No exposure is confirmed by this model.";
  const bar=el("div",null,"fields");const label=el("label","Order by ");const sel=el("select");
  for(const [v,t] of [["score","Risk score (severity, asset criticality, exploitation)"],["blast_radius","Blast radius (critical services reached)"]]){const o=el("option",t);o.value=v;sel.append(o)}
  sel.value=queueSort;sel.addEventListener("change",()=>{queueSort=sel.value;loadQueue().catch(e=>message(e.message,true))});label.append(sel);bar.append(label);root.append(bar);
  root.append(el("p","Each row is one advisory on one asset. Blast radius counts assets that depend on it in the current model. Confirm vendor applicability before acting.","hint"),queueList(rows.slice(0,queueLimit)));
  if(rows.length>queueLimit)root.append(button("Show all "+rows.length+" loaded","",async()=>{queueLimit=rows.length;renderQueue()}));
  if(queueTotal>rows.length)root.append(el("p","Showing the top "+rows.length+" of "+queueTotal+" in this order. The ranking covers all "+queueTotal+".","hint"));
}
async function loadQueue(){
  if(!pid||!project)return;
  if(!project.findings.length){queueCache=[];queueTotal=0;queueOwner=pid;renderQueue();renderHomeExposure();return}
  const owner=pid,plan=await api(endpoint("/patch-plan?sort="+queueSort+"&limit=1000"));
  if(pid!==owner)return;
  queueCache=plan.items;queueTotal=plan.total;queueOwner=owner;renderQueue();renderHomeExposure();
}
async function useLatestSnapshot(){
  const owner=pid;
  let snap=latestSnapshot();
  if(!snap||snapshotStale(snap.id)){const r=await api(endpoint("/snapshots"),"POST");await refresh();if(pid!==owner)throw Error("Project changed");snap=latestSnapshot();if(snap?.id!==r.id)snap={id:r.id,created:new Date().toISOString()}}
  $("snapshots").value=snap.id;return snap;
}
async function showBlast(assetId){
  go("impact","blastRadius");
  await useLatestSnapshot();
  $("failedAsset").value=assetId;$("failedAsset2").value="";$("simulate").click();
}
async function rehearse(assetId){
  if(![...$("incidentTemplate").options].some(o=>o.value==="custom"))throw Error("The custom incident template is unavailable");
  go("exercises","incidentRunner");
  const snap=await useLatestSnapshot();
  $("incidentTemplate").value="custom";$("incidentSnapshot").value=snap.id;$("incidentTarget").value=assetId;
  await startIncident();
}

/* ---------- Exercise library ---------- */
function libraryItems(){
  const items=[];
  for(const x of (incidentChoices.length?incidentChoices:builtInIncidents))items.push({kind:"incident",id:x.id,title:x.title,topic:[x.topic,x.goal].filter(Boolean).join(". "),sector:x.sector||"Enterprise",difficulty:x.difficulty==="custom"?"":x.difficulty||"",own:!!x.own||x.id==="custom",needsTarget:x.id==="custom"||String(x.id).startsWith("authored-")});
  for(const x of trainingCatalog.recovery)items.push({kind:"recovery",id:x.id,title:x.title,topic:"Role: "+x.role+". Restore services in dependency order.",sector:"Cross-sector",difficulty:"",own:false});
  for(const x of trainingCatalog.missions)items.push({kind:"mission",id:x.id,title:x.title,topic:"Role: "+x.role+". Staged decisions with feedback.",sector:"Cross-sector",difficulty:"",own:false});
  return items;
}
function renderLibrary(){
  const items=libraryItems(),q=$("librarySearch").value.trim().toLowerCase(),kind=$("libraryType").value,own=$("libraryOwn").checked;
  const sectors=[...new Set(items.map(x=>x.sector))].sort();
  const sectorSel=$("librarySector"),old=sectorSel.value;sectorSel.replaceChildren(el("option","All sectors"));sectorSel.options[0].value="";
  for(const s of sectors){const o=el("option",s);o.value=s;sectorSel.append(o)}
  sectorSel.value=sectors.includes(old)?old:"";
  const sector=sectorSel.value;
  const shown=items.filter(x=>(!kind||x.kind===kind)&&(!sector||x.sector===sector)&&(!own||x.own)&&(!q||[x.title,x.topic,x.sector,KIND_LABEL[x.kind]].join(" ").toLowerCase().includes(q)));
  shown.sort((a,b)=>Number(b.own)-Number(a.own));
  $("libraryCount").textContent="Showing "+shown.length+" of "+items.length+" exercises.";
  const list=$("libraryList");list.replaceChildren();
  for(const x of shown){
    const li=el("li"),text=el("div");
    text.append(el("div",x.title,"title"));
    if(x.topic)text.append(el("div",x.topic,"detail"));
    const tags=el("div");tags.append(badge(KIND_LABEL[x.kind]));if(x.own)tags.append(badge("Your model","model"));if(x.sector!=="Cross-sector")tags.append(badge(x.sector));if(x.difficulty)tags.append(badge(x.difficulty));text.append(tags);
    li.append(text,button(x.needsTarget?"Choose target":"Start","",async()=>startExercise(x)));
    list.append(li);
  }
  if(!shown.length)list.append(el("li","No exercises match these filters."));
}
async function startExercise(x){
  if(!pid)throw Error("Create or select a project first");
  go("exercises",RUNNER[x.kind]);
  if(x.kind==="incident"){
    $("incidentTemplate").value=x.id;
    if(x.needsTarget){
      const snap=latestSnapshot();
      if(!snap){message("Save a snapshot in Impact first. Custom exercises run on a frozen copy of your model.",true);return}
      $("incidentSnapshot").value=snap.id;$("incidentTarget").focus();message("Choose the target asset, then start the incident.");return;
    }
    $("incidentStart").click();
  }else if(x.kind==="recovery"){$("recoveryTemplates").value=x.id;$("recoveryStart").click()}
  else if(x.kind==="mission"){$("missionTemplates").value=x.id;$("missionStart").click()}
  else{$("templates").value=x.id;$("labSnapshot").value="";$("startLab").click()}
}
for(const id of ["librarySearch","libraryType","librarySector","libraryOwn"])$(id).addEventListener(id==="librarySearch"?"input":"change",renderLibrary);

/* ---------- Example environments ---------- */
let sampleCatalog=null;
async function sampleExamples(){
  if(!sampleCatalog){
    const res=await fetch("/static/samples/catalog.json",{cache:"no-store"});
    if(!res.ok)throw Error("Example environments are unavailable");
    sampleCatalog=await res.json();
  }
  return sampleCatalog;
}
function sampleSelected(){return sampleCatalog?.examples.find(x=>x.id===$("sampleChoice").value)}
function sampleDescribe(){
  const x=sampleSelected(),root=$("sampleDetail");root.replaceChildren();if(!x)return;
  const p=el("p");p.append(el("strong",x.level+". "),document.createTextNode(x.summary+" "+x.assets+" assets, "+x.relationships+" relationships, "+x.components+" software components and "+x.advisories+" advisories."));
  const ul=el("ul",null,"sample-practice");for(const step of x.practice)ul.append(el("li",step));
  root.append(p,el("p","Try this after loading:","hint"),ul);
}
async function sampleSetup(){
  try{
    const c=await sampleExamples();
    options("sampleChoice",c.examples,x=>x.number+". "+x.title+" ("+x.level.toLowerCase()+")",x=>x.id);
    $("sampleChoice").value=c.default;sampleDescribe();
  }catch(e){$("sampleDetail").replaceChildren(el("p",e.message,"hint"));for(const b of ["sampleLoad","sampleNew"])$(b).disabled=true}
}
$("sampleChoice").addEventListener("change",sampleDescribe);
$("sampleLink").addEventListener("click",e=>{e.preventDefault();go("home","sampleBox")});
async function sampleImport(x,owner){
  await api("/projects/"+encodeURIComponent(owner)+"/examples/"+encodeURIComponent(x.id),"POST");
  if(pid===owner)await refresh();
}
bind("sampleLoad",async()=>{
  if(!pid||!project)throw Error("Create a project first, or load the example into a new project");
  if(project.assets.length)throw Error("Examples load only into an empty project; load it into a new project instead");
  const x=sampleSelected();if(!x)throw Error("Choose an example");
  await sampleImport(x,pid);
});
bind("sampleNew",async()=>{
  const x=sampleSelected();if(!x)throw Error("Choose an example");
  const r=await api("/projects","POST",{name:"Example "+x.number+": "+x.title});
  if(!r?.id)throw Error("The project could not be created");
  await loadProjects();
  if($("projects").value!==r.id){$("projects").value=r.id;pid=r.id;resetProjectView();await refresh()}
  await sampleImport(x,r.id);
});
sampleSetup();

/* ---------- Readiness report ---------- */
function section(root,title){const s=el("section");s.append(el("h3",title));root.append(s);return s}
bind("reportBuild",async()=>{
  const owner=pid;
  $("reportPrint").disabled=true;
  $("reportView").replaceChildren();
  const rep=await api(endpoint("/report?printable=true"));
  if(pid!==owner||rep.project_id!==owner)return;
  const {plan,review,resilience,snapshot:snap}=rep;
  const names=new Map(rep.assets.map(a=>[a.asset_id,a.hostname]));
  const root=$("reportView");root.replaceChildren();
  root.append(el("h2","Readiness report: "+rep.project));
  root.append(el("p","Generated "+fmtTime(rep.generated)+" by CyberForge 1.0.0-rc.1. Figures come from the project model and simulated exercises. They are supporting evidence, not a certification or a measurement of production systems.","hint"));
  const zones=new Set(rep.assets.map(a=>a.zone)),crit=rep.assets.filter(a=>a.criticality>=4).length;
  const m=section(root,"Infrastructure model");
  const grouped=rep.relationships.filter(r=>r.group).length;
  const count=k=>rep.relationships.filter(r=>r.relation_type===k).length;
  m.append(el("p",rep.assets.length+" assets in "+zones.size+" zones, "+crit+" with criticality 4–5. "+count("runs_on")+" placements, "+count("attached_to")+" network attachments and "+count("depends_on")+" dependencies, of which "+grouped+" are in redundancy groups; "+(count("connects_to")+count("hosts"))+" context links with no failure impact. "+(rep.components||[]).length+" software components."));
  const groupKeys=[...new Set(rep.relationships.filter(r=>r.group).map(r=>r.source_id))];
  const groupNames=[...new Set(rep.relationships.filter(r=>r.group).map(r=>r.group))].sort();
  m.append(el("p",groupKeys.length?"Redundancy declared for "+groupKeys.length+" dependent"+(groupKeys.length===1?"":"s")+" (groups: "+groupNames.join(", ")+"). A grouped dependent fails only when every member of its group fails.":"No redundancy groups declared, so every dependency is treated as mandatory and blast radius may be overstated."));
  const shared=review.findings.filter(f=>f.rule==="shared-prerequisite");
  if(shared.length){m.append(el("p","Redundancy that does not protect against a shared prerequisite:"));const ul=el("ul");for(const f of shared)ul.append(el("li",names.get(f.asset_id)+": "+f.evidence+"."));m.append(ul)}
  const e=section(root,"Top exposure");
  e.append(el("p","Ordered by risk score (severity, asset criticality, known exploitation), then by critical dependents.","hint"));
  if(plan.total){const kev=kevAdvisories(rep);e.append(simpleTable(plan.items.map(r=>({advisory:r.advisory_id,asset:names.get(r.asset_id),basis:STATUS[r.status]?.[0]||r.status,score:r.score,kev:isKev(r,kev)?"Yes":"No",blast:reach(r).blast.length,critical:reach(r).crit.length,fix:r.fixed_version||"None recorded"})),["advisory","asset","basis","score","kev","blast","critical","fix"],["Advisory","Asset","Basis","Score","Known exploited","Dependents affected","Critical dependents","Fixed version"]));e.append(el("p","Showing "+plan.items.length+" of "+plan.total+" candidates. Candidates require vendor verification.","hint"))}
  else e.append(el("p","No candidate vulnerabilities recorded."));
  const s=section(root,"Single points of failure");
  if(snap?.historical)s.append(notice("Historical snapshot. The current model has changed since this analysis input was saved.","warn"));
  if(resilience){s.append(el("p","Latest snapshot ("+fmtTime(snap.created)+"): mean modelled availability "+resilience.mean_availability_basis.percent+"% ("+resilience.mean_availability_basis.numerator+" / "+resilience.mean_availability_basis.denominator+" "+resilience.mean_availability_basis.unit+") across "+resilience.sampled+" single-asset failures. Declared controls are reported separately."));const spof=resilience.cases.filter(c=>c.affected>1).slice(0,5);if(!spof.length)s.append(el("p","No single asset failure takes down another asset."));else s.append(simpleTable(spof.map(c=>({asset:c.hostname,availability:c.availability+"%",affected:c.affected,critical:c.critical_affected})),["asset","availability","affected","critical"],["Failed asset","Modeled availability","Assets affected","Critical affected"]))}
  else s.append(el("p",rep.analysis_error?"Analysis unavailable. "+rep.analysis_error:"No snapshot saved, so no failure analysis is available."));
  if((rep.simulations||[]).length)s.append(el("p",rep.simulations.length+" outage simulation"+(rep.simulations.length===1?"":"s")+" recorded in this project.","hint"));
  const x=section(root,"Exercises");
  const summary=rep.exercise_summary;
  x.append(el("p",summary.completed+" completed, "+summary.incomplete+" incomplete. "+summary.scope));
  const rows=[];
  for(const [kind,runs] of [["incident",rep.incidents],["mission",rep.missions],["recovery",rep.recovery],["flow",rep.flow_runs||[]],["study",rep.operator_cases||[]]]){
    for(const run of runs){
      const row={exercise:run.title||run.spec?.title||run.template,session:run.id.slice(0,8),
        format:KIND_LABEL[kind]+(run.assessment_scope?" ("+run.assessment_scope+")":""),
        state:run.state,result:"Incomplete",lesson:""};
      if(run.state==="completed"){
        if(kind==="study"){
          row.result=(run.passed?"Passed":"Needs review")+" · "+run.score+"/100";
          row.lesson=run.outcome;
        }else if(kind==="incident"){
          const values=Object.values(run.scores);
          const mean=values.length?Math.round(values.reduce((a,b)=>a+b,0)/values.length)+"% mean":"Unscored";
          row.result=run.debrief.outcome+" · "+mean;
          row.lesson=run.debrief.lesson;
        }else{
          row.result=run.score==null?"Unscored":run.score+"%"+(kind==="recovery"?" of modeled objectives":"");
        }
      }
      rows.push(row);
    }
  }
  if(rows.length)x.append(simpleTable(rows,["exercise","session","format","state","result","lesson"],["Exercise","Run","Format","State","Result","Debrief lesson"]));
  if(!summary.completed)x.append(el("p","No completed exercises yet."));
  for(const run of rep.incidents||[]){
    if(run.assessment_scope!=="team")continue;
    const actions=run.timeline.filter(event=>event.actor&&event.action);
    if(!actions.length)continue;
    const team=section(root,run.title+" · team decisions · "+run.id.slice(0,8));
    team.append(el("p","Team assessment. Roles reflect the time of each decision. Older entries may have no role or rationale."),
      simpleTable(actions,["minute","actor","role","action","reason","event"]));
  }
  for(const run of rep.operator_cases||[]){
    if(run.state!=="completed")continue;
    const evidence=section(root,run.title+" · "+run.id.slice(0,8));
    if(run.estate){
      const e=run.estate;
      evidence.append(el("p",e.source+" · "+e.candidate.advisory_id+" · "+e.candidate.asset_id+" · "+
        e.change+" · running "+e.running+". "+e.exposure),el("p",run.contradiction),
        el("p","Predicted downstream outage · "+(e.predicted_down.join(", ")||"none")+
          ". Reduced redundancy · "+(e.reduced.join(", ")||"none")));
    }
    evidence.append(el("p",run.participant+" · "+run.role+" · "+run.mode+" · "+run.rubric+" · "+run.minutes+" simulated minutes"),
      simpleTable(run.history,["minute","kind","label","reason"]),
      el("p","Verification · "+run.outcome),
      simpleTable(Object.entries(run.points).map(([k,v])=>({dimension:humanKey(k),earned:v,maximum:run.possible[k]})),
        ["dimension","earned","maximum"]),
      el("p","Alternative · "+run.alternative),el("p",run.metrics.unknown,"hint"));
  }
  const l=section(root,"Limitations");
  const ul=el("ul");for(const t of ["Vulnerability results are candidates from exact product and version matches and require vendor verification.","Outage simulations follow declared dependencies and redundancy groups; capacity, partial degradation and failover timing are not modeled.","Exercise events, attackers and metrics are simulated. Scores measure decisions in the exercise, not production performance.",rep.limitations])ul.append(el("li",t));l.append(ul);
  $("reportPrint").disabled=false;
});
$("reportPrint").addEventListener("click",()=>window.print());

/* ---------- Hooks called by app.js and advanced.js ---------- */
function visibleTab(){return document.querySelector(".tab:not([hidden])")?.id||"home"}
function consoleRefresh(p){
  flowRefresh(p);
  operatorRefresh(p);
  if(!p)incidentRunsCache=[];
  queueCache=null;queueLimit=50;
  renderMetrics(p);renderChecklist(p);renderActivity(p);renderHomeExposure();renderQueue();
  if(!p)$("sampleLoad").hidden=true;
  $("reportView").replaceChildren();$("reportPrint").disabled=true;
  const tab=visibleTab();
  if(p&&(tab==="home"||tab==="exposure")&&p.findings.length)loadQueue().catch(e=>message(e.message,true));
  if(tab==="exercises")renderLibrary();
}
function consoleRuns(runs){incidentRunsCache=runs;if(project){renderMetrics(project);renderChecklist(project);renderActivity(project)}if(visibleTab()==="exercises")renderLibrary()}
function consoleTabShown(tab){
  if(tab==="exercises")renderLibrary();
  if((tab==="exposure"||tab==="home")&&project&&project.findings.length&&(!queueCache||queueOwner!==pid))loadQueue().catch(e=>message(e.message,true));
  if(tab==="impact"&&project)drawGraph();
  if(tab==="inventory"&&typeof invDrawMap==="function")invDrawMap();
}
