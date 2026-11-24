"use strict";
const $=id=>document.getElementById(id);
let inventory=[],assets=[],failures=[],scenarios=[],active=null,revision=0,findings=[],timeline=[];
const titles={overview:"Operational overview",intelligence:"Intelligence",twin:"Digital Twin",labs:"Training Labs"};
function page(id){document.querySelectorAll(".page").forEach(x=>x.hidden=x.id!==id);document.querySelectorAll("[data-page]").forEach(x=>{if(x.dataset.page===id)x.setAttribute("aria-current","page");else x.removeAttribute("aria-current")});$("heading").textContent=titles[id]}
document.querySelectorAll("[data-page],[data-go]").forEach(b=>b.onclick=()=>page(b.dataset.page||b.dataset.go));
async function api(path,payload){const r=await fetch(path,payload===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});const d=await r.json();if(!r.ok)throw Error(d.error||"Request failed");return d}
function handle(fn){return async()=>{try{$("error").textContent="";await fn()}catch(e){$("error").textContent=e.message}}}
function el(tag,text){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n}
function counts(rows){$("count-assets").textContent=inventory.length;$("count-findings").textContent=findings.length;$("count-impact").textContent=rows.filter(a=>a.state!=="healthy").length;$("count-labs").textContent=scenarios.length;for(const s of ["healthy","degraded","offline"])$(s).textContent=rows.filter(a=>a.state===s).length}
function renderInventory(){const q=$("search").value.toLowerCase();$("inventory").replaceChildren();for(const a of inventory.filter(a=>Object.values(a).join(" ").toLowerCase().includes(q))){const tr=el("tr");for(const t of [a.name,a.type,[a.product,a.version].filter(Boolean).join(" ")||"Unknown",a.criticality||"Unknown",a.owner||"Unassigned"])tr.append(el("td",t));$("inventory").append(tr)}}
function graph(rows){const svg=$("graph");svg.replaceChildren();const visible=rows.slice(0,60),cols=3,w=720,h=Math.max(130,Math.ceil(visible.length/cols)*90+20),positions=new Map();svg.setAttribute("viewBox","0 0 "+w+" "+h);function node(tag,attrs,text){const e=document.createElementNS("http://www.w3.org/2000/svg",tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);if(text!==undefined)e.textContent=text;svg.append(e);return e}visible.forEach((a,i)=>positions.set(a.id,[20+(i%cols)*235,18+Math.floor(i/cols)*90]));for(const a of visible){const [x,y]=positions.get(a.id);for(const d of a.depends_on){if(!positions.has(d))continue;const [dx,dy]=positions.get(d);node("line",{x1:x+105,y1:y+25,x2:dx+105,y2:dy+25,stroke:"#60758e","stroke-width":2})}}for(const a of visible){const [x,y]=positions.get(a.id),c={healthy:"#6ee7b7",degraded:"#facc69",offline:"#fca5a5"}[a.state];node("rect",{x,y,width:210,height:53,rx:8,fill:"#192a3c",stroke:c});node("text",{x:x+12,y:y+21,fill:"#e8eef7","font-size":13},a.name.slice(0,26));node("text",{x:x+12,y:y+40,fill:c,"font-size":11},a.state.toUpperCase())}if(!rows.length)node("text",{x:20,y:55,fill:"#9baec6"},"Import an inventory or start a mission.");else if(rows.length>60)node("text",{x:20,y:h-5,fill:"#9baec6","font-size":12},"Graph shows first 60 assets; full list below.")}
function record(text){if(!active)return;timeline.push(text);$("timeline").replaceChildren(...timeline.map((v,i)=>el("li",(i+1)+". "+v)))}
async function render(){const r=++revision;const rows=assets.length?await api("/api/simulate",{assets,failures}):[];if(r!==revision)return;counts(rows);graph(rows);$("assets").replaceChildren();for(const a of rows){const row=el("article"),label=el("label"),check=el("input");check.type="checkbox";check.checked=failures.includes(a.id);check.onchange=handle(async()=>{failures=check.checked?[...new Set([...failures,a.id])]:failures.filter(x=>x!==a.id);record((check.checked?"Simulated outage: ":"Restored: ")+a.name);$("result").textContent="";await render()});label.append(check,document.createTextNode(a.name+" · requires: "+(a.depends_on.join(", ")||"none")));const status=el("span",a.state);status.className=a.state;row.append(label,status);$("assets").append(row)}}
async function loadInventory(raw){const next=await api("/api/import",{csv:raw});await api("/api/workspace",{assets:next});inventory=next;findings=[];$("findings").replaceChildren();renderInventory();if(!active){assets=inventory;failures=[]}await render()}
$("import").onclick=handle(async()=>{const f=$("file").files[0];if(!f||f.size>900000)throw Error("Choose a CSV under 900 KB");await loadInventory(await f.text())});
$("demo").onclick=handle(async()=>{await loadInventory("id,name,type,depends_on,product,version,owner,criticality\nrouter,Edge Router,router,,Example Router OS,1.0,Network,critical\nswitch,Core Switch,switch,router,,,,high\nmail,Mail Server,server,switch,,,,high\npc,Workstation,endpoint,switch;mail,,,,medium\n");$("advisories").value=JSON.stringify([{id:"DEMO-001",product:"Example Router OS",affected_version:"1.0",fixed_version:"1.1",severity:"high",source:"Synthetic demo"}],null,2)});
$("search").oninput=renderInventory;
$("correlate").onclick=handle(async()=>{const d=await api("/api/intelligence",{assets:inventory,advisories:JSON.parse($("advisories").value)});findings=d.findings;$("count-findings").textContent=findings.length;$("findings").replaceChildren(el("p",findings.length+" candidate findings"));for(const f of d.plan){const p=el("article");p.append(el("div",f.advisory+" · "+f.asset+" · "+f.severity+" · "+f.decision),el("small","Affected: "+f.affected_if_offline.join(", ")));$("findings").append(p)}});
$("email").onclick=handle(async()=>{$("triage").textContent=JSON.stringify(await api("/api/email",{email:$("evidence").value}),null,2)});
$("behavior").onclick=handle(async()=>{$("triage").textContent=JSON.stringify(await api("/api/behavior",{events:JSON.parse($("evidence").value)}),null,2)});
function missionButtons(on){for(const id of ["assess","inspect","end"])$(id).disabled=!on}
async function start(s){active=s;assets=s.assets;failures=[...s.initial_failures];timeline=[];$("timeline").replaceChildren();$("result").textContent="";$("brief").textContent=s.role+" — "+s.briefing;$("mission-evidence").replaceChildren(...s.evidence.map(e=>el("p",e)));$("twin-context").textContent=s.title;missionButtons(true);record("Mission started");await render()}
$("inspect").onclick=()=>page("twin");
$("reset").onclick=handle(async()=>{failures=[];record("All simulated services restored");$("result").textContent="";await render()});
$("assess").onclick=handle(async()=>{if(!active)return;const d=await api("/api/assess",{scenario:active.id,failures});$("result").replaceChildren(el("h2","Recovery score: "+d.score+"/100"),...d.checks.map(c=>el("p",c.asset+": "+(c.passed?"PASS":"FAIL"))));record("Assessment: "+d.score+"/100")});
$("end").onclick=handle(async()=>{active=null;assets=inventory;failures=[];missionButtons(false);$("brief").textContent="Mission ended.";$("mission-evidence").replaceChildren();$("twin-context").textContent="Imported inventory";await render()});
handle(async()=>{scenarios=await api("/api/scenarios");inventory=await api("/api/workspace");assets=inventory;renderInventory();for(const s of scenarios){const b=el("button",s.title);b.append(el("small",s.role));b.onclick=handle(()=>start(s));$("catalog").append(b)}await render()})();
$("osv").onclick=handle(async()=>{if(!confirm("Send package URLs and versions (not host names) to the public OSV API?"))return;const d=await api("/api/osv",{assets:inventory,consent:true});findings=d.findings;$("count-findings").textContent=findings.length;$("findings").replaceChildren(el("p",d.queried+" packages queried; "+d.skipped+" assets skipped; "+findings.length+" matches"));for(const f of d.plan){const r=el("article");r.append(el("div",f.advisory+" · "+f.asset+" · "+f.status),el("small","Affected if offline: "+f.affected_if_offline.join(", ")));$("findings").append(r)}});
$("ask").onclick=handle(async()=>{const b=$("ask");b.disabled=true;$("answer").textContent="Waiting for local model…";try{const d=await api("/api/assistant",{question:$("question").value,context:{}});$("answer").textContent=d.answer+"\n\n"+d.warning}catch(e){$("answer").textContent="Request failed";throw e}finally{b.disabled=false}});

let decisionRevision=0;
function drawDecision(d,rev){if(rev!==decisionRevision)return;const root=$("decision-stage");root.replaceChildren(el("h3",d.title),el("p",d.finished?"Assessment: "+d.score+"/100":"Stage "+(d.step+1)+" of "+d.total));for(const h of d.history){root.append(el("p",h.decision+" — "+h.consequence))}if(d.finished)return;root.append(el("p",d.evidence),el("h3",d.question));const choices=el("div");choices.className="cards";for(const c of d.choices){const b=el("button",c.label);b.onclick=handle(async()=>{for(const x of choices.querySelectorAll("button"))x.disabled=true;try{drawDecision(await api("/api/mission/decide",{session:d.session,step:d.step,choice:c.id}),rev)}catch(e){for(const x of choices.querySelectorAll("button"))x.disabled=false;throw e}});choices.append(b)}root.append(choices)}
handle(async()=>{for(const s of await api("/api/missions")){const b=el("button",s.title);b.append(el("small",s.role));b.onclick=handle(async()=>{const rev=++decisionRevision;drawDecision(await api("/api/mission/start",{scenario:s.id}),rev)});$("decision-catalog").append(b)}})();

let liveBusy=false;
async function refreshLive(){
 if(liveBusy)return;
 liveBusy=true;
 try{
  const d=await api("/api/live/status");
  const available=Object.values(d.dependencies).every(Boolean);
  const changing=["provisioning","stopping"].includes(d.phase);
  $("live-status").textContent=d.enabled?(d.phase.toUpperCase()+(d.scenario?" · "+d.scenario:"")+(d.cluster?" · "+d.cluster:"")+(d.error?" · "+d.error:"")):"Runtime disabled on host";
  $("live-note").textContent=Object.entries(d.dependencies).map(([k,v])=>k+": "+(v?"available":"missing")).join(" · ")+" · Synthetic workloads only";
  $("live-start").disabled=!d.enabled||!available||d.managed||changing||!$("live-select").value;
  $("live-stop").disabled=!d.enabled||!d.managed||changing;
  $("live-select").disabled=changing||d.managed;
  if(d.managed&&!changing&&d.enabled){
   try{const rows=await api("/api/live/workloads");$("live-workloads").replaceChildren(...rows.map(a=>{const tr=el("tr");for(const v of [a.asset,a.name,a.desired,a.ready])tr.append(el("td",String(v)));return tr}))}catch(e){$("live-workloads").replaceChildren();$("live-note").textContent+=" · "+e.message}
  }else $("live-workloads").replaceChildren();
 }catch(e){$("live-status").textContent="Runtime status unavailable: "+e.message;$("live-start").disabled=true;$("live-stop").disabled=true}
 finally{liveBusy=false}
}
$("live-start").onclick=handle(async()=>{const scenario=$("live-select").value;if(!confirm("Create a dedicated local Kubernetes cluster for "+scenario+"? This consumes local Docker resources."))return;$("live-start").disabled=true;try{await api("/api/live/start",{scenario,confirm:true})}finally{await refreshLive()}});
$("live-stop").onclick=handle(async()=>{if(!confirm("Destroy the managed lab cluster and all its workloads?"))return;$("live-stop").disabled=true;try{await api("/api/live/stop",{confirm:true})}finally{await refreshLive()}});
$("live-select").onchange=refreshLive;
handle(async()=>{for(const s of await api("/api/scenarios")){const option=el("option",s.title);option.value=s.id;$("live-select").append(option)}await refreshLive();setInterval(refreshLive,5000)})();
