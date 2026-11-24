"use strict";
const $ = id => document.getElementById(id);
let assets=[], failures=[], scenarios=[], active=null, revision=0;
async function api(path, payload){
  const response=await fetch(path,payload===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
  const data=await response.json();
  if(!response.ok) throw Error(data.error || "Request failed");
  return data;
}
function handle(fn){return async()=>{try{$("error").textContent="";await fn()}catch(e){$("error").textContent=e.message}}}
async function render(){
  const current=++revision;
  $("result").textContent="";
  const rows=assets.length?await api("/api/simulate",{assets,failures}):[];
  if(current!==revision)return;
  $("assets").replaceChildren();
  for(const a of rows){
    const row=document.createElement("article");
    const label=document.createElement("label");
    const check=document.createElement("input");check.type="checkbox";check.checked=failures.includes(a.id);
    check.addEventListener("change",handle(async()=>{failures=check.checked?[...new Set([...failures,a.id])]:failures.filter(x=>x!==a.id);await render()}));
    label.append(check,document.createTextNode(a.name+" · "+a.type+" · requires: "+(a.depends_on.join(", ")||"none")));
    const status=document.createElement("span");status.className=a.state;status.textContent=a.state;
    row.append(label,status);$("assets").append(row);
  }
}
$("import").onclick=handle(async()=>{const f=$("file").files[0];if(!f||f.size>900000)throw Error("Choose a CSV under 900 KB");assets=await api("/api/import",{csv:await f.text()});failures=[];active=null;$("brief").textContent="";$("assess").disabled=true;await render()});
$("start").onclick=handle(async()=>{active=scenarios.find(s=>s.id===$("scenarios").value);if(!active)return;assets=active.assets;failures=[...active.initial_failures];$("brief").textContent=active.role+": "+active.briefing+" Evidence: "+active.evidence.join("; ");$("assess").disabled=false;await render()});
$("reset").onclick=handle(async()=>{failures=[];await render()});
$("assess").onclick=handle(async()=>{const r=await api("/api/assess",{scenario:active.id,failures});$("result").textContent="Recovery score: "+r.score+"/100 · "+r.checks.map(c=>c.asset+": "+(c.passed?"pass":"fail")).join(", ")});
handle(async()=>{scenarios=await api("/api/scenarios");for(const s of scenarios){const o=document.createElement("option");o.value=s.id;o.textContent=s.title;$("scenarios").append(o)}})();

$("correlate").onclick=handle(async()=>{$("findings").textContent=JSON.stringify(await api("/api/intelligence",{assets,advisories:JSON.parse($("advisories").value)}),null,2)});
$("email").onclick=handle(async()=>{$("triage").textContent=JSON.stringify(await api("/api/email",{email:$("evidence").value}),null,2)});
$("behavior").onclick=handle(async()=>{$("triage").textContent=JSON.stringify(await api("/api/behavior",{events:JSON.parse($("evidence").value)}),null,2)});
