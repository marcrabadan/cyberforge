"use strict";
let iacDraft=null,sdkDraft=null,policyOwner="";
function governanceClear(){iacDraft=null;sdkDraft=null;policyOwner="";for(const id of ["iacOutput","regOutput","sdkOutput","adminOutput"])$(id).replaceChildren();for(const id of ["iacFile","sdkFile","adminMembers"])$(id).value="";for(const id of ["sdkReview","adminConfirm","adminRestricted","adminWebhook"])$(id).checked=false;$("adminRetention").value="0"}
function governanceRefresh(p){for(const id of ["regBase","regCandidate"])options(id,p.snapshots,r=>fmtTime(r.created)+" ("+r.id.slice(0,8)+")",r=>r.id)}
async function boundedFile(id,limit){let f=$(id).files[0];if(!f||f.size>limit)throw Error("Choose a supported file within size limit");return f.text()}
bind("iacPreview",async()=>{const owner=pid,format=$("iacFormat").value,text=await boundedFile("iacFile",1000000);if(pid!==owner)throw Error("Project changed");const r=await api(endpoint("/iac"),"POST",{format,text});if(pid!==owner)return;iacDraft={owner,format,text,revision:r.revision};iacView(r)});
for(const id of ["iacFormat","iacFile"])$(id).addEventListener("change",()=>{iacDraft=null;$("iacOutput").textContent=""});
bind("iacCommit",async()=>{if(!iacDraft||iacDraft.owner!==pid)throw Error("Preview current project first");const {owner,format,text,revision}=iacDraft;const r=await api(endpoint("/iac"),"POST",{format,text,revision,commit:true});if(pid!==owner)return;iacDraft=null;iacView(r);await refresh()});
async function regLoad(){const owner=pid;const r=await api(endpoint("/regression"));if(pid!==owner)return;options("regPlans",r,x=>x.id.slice(0,8)+" · "+(x.enabled?"enabled":"paused"),x=>x.id);show("regOutput",r)}
bind("regLoad",regLoad);
bind("regCreate",async()=>{const owner=pid;await api(endpoint("/regression"),"POST",{baseline:$("regBase").value,candidate:$("regCandidate").value,failures:$("regFailures").value.split(",").map(x=>x.trim()).filter(Boolean),max_drop:Number($("regDrop").value),min_availability:Number($("regMin").value),interval_minutes:Number($("regInterval").value)});if(pid===owner)await regLoad()});
bind("regRun",async()=>{const owner=pid,id=$("regPlans").value;if(!id)throw Error("Select a plan");await api(endpoint("/regression/"+id+"/run"),"POST");if(pid===owner)await regLoad()});
for(const [id,enabled] of [["regPause",false],["regEnable",true]])bind(id,async()=>{const owner=pid,r=$("regPlans").value;if(!r)throw Error("Select a plan");await api(endpoint("/regression/"+r),"PUT",{enabled});if(pid===owner)await regLoad()});
bind("sdkPreview",async()=>{const owner=pid,text=await boundedFile("sdkFile",100000);if(pid!==owner)throw Error("Project changed");const r=await api(endpoint("/sdk"),"POST",{text});if(pid!==owner)return;sdkDraft={owner,text};$("sdkReview").checked=false;show("sdkOutput",r)});
$("sdkFile").addEventListener("change",()=>{sdkDraft=null;$("sdkReview").checked=false;$("sdkOutput").textContent=""});
bind("sdkPublish",async()=>{if(!sdkDraft||sdkDraft.owner!==pid||!$("sdkReview").checked)throw Error("Validate and review current lab first");const owner=pid,r=await api(endpoint("/sdk"),"POST",{text:sdkDraft.text,reviewed:true});if(pid!==owner)return;sdkDraft=null;$("sdkReview").checked=false;show("sdkOutput",r);await advancedRefresh(project);$("incidentTemplate").value=r.id});
bind("adminLoad",async()=>{const owner=pid,r=await api(endpoint("/administration"));if(pid!==owner)return;policyOwner=owner;$("adminRestricted").checked=r.restricted;$("adminMembers").value=JSON.stringify(r.members,null,2);$("adminRetention").value=r.retention_days;$("adminWebhook").checked=r.webhook_enabled;$("adminWebhook").disabled=!r.webhook_configured;$("adminConfirm").checked=false;show("adminOutput",r)});
bind("adminSave",async()=>{if(policyOwner!==pid||!$("adminConfirm").checked)throw Error("Load and confirm policy first");const owner=pid,r=await api(endpoint("/administration"),"PUT",{restricted:$("adminRestricted").checked,members:JSON.parse($("adminMembers").value||"{}"),retention_days:Number($("adminRetention").value),webhook_enabled:$("adminWebhook").checked});if(pid===owner){$("adminConfirm").checked=false;show("adminOutput",r)}});
bind("integrationExport",async()=>{const owner=pid,r=await api(endpoint("/integration-export"));if(pid!==owner)return;const url=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:"application/json"})),a=document.createElement("a");a.href=url;a.download="cyberforge-integration.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});

function checkpointControls(root,run,owner){if(run.readiness_history?.length){appendText(root,"p","Observed readiness changes: "+run.readiness_history.length)}if(!["active","ready","provisioning"].includes(run.state))return;const label=document.createElement("input");label.placeholder="Checkpoint label";label.maxLength=80;root.append(label);actionButton(root,"Save checkpoint",async()=>{if(pid!==owner)throw Error("Project changed");const r=await api(endpoint("/recovery/"+run.id+"/checkpoints"),"POST",{label:label.value});if(pid===owner)recoveryView(r)});const choices=document.createElement("select");for(const x of [{id:"initial",label:"Initial failure state"},...(run.checkpoints||[])]){const opt=appendText(choices,"option",x.label);opt.value=x.id}root.append(choices);actionButton(root,"Restore checkpoint / reset",async()=>{if(pid!==owner)throw Error("Project changed");const r=await api(endpoint("/recovery/"+run.id+"/checkpoints/"+choices.value+"/restore"),"POST");if(pid===owner)recoveryView(r)})}

function iacView(r){
  const root=$("iacOutput");root.replaceChildren();
  const host=Object.fromEntries(r.assets.map(a=>[a.asset_id,a.hostname]));
  const counts=r.assets.length+" asset"+(r.assets.length===1?"":"s")+" and "+r.relationships.length+" dependenc"+(r.relationships.length===1?"y":"ies");
  root.append(r.committed?notice("Merged "+counts+" from this file into the model. Assets already in the model were kept as they were.","ok"):notice("Found "+counts+". Nothing has been merged yet."));
  for(const w of r.warnings||[])root.append(notice(w,"warn"));
  root.append(el("h3","Assets"),simpleTable(r.assets,["hostname","type","zone"],["Name","Type","Zone"]));
  if(r.relationships.length)root.append(el("h3","Dependencies"),simpleTable(r.relationships.map(x=>({from:host[x.source_id]||x.source_id,to:host[x.target_id]||x.target_id})),["from","to"],["Dependent","Depends on"]));
  else root.append(el("p","No dependencies found in this file. Add them in the visual model editor after merging.","hint"));
  root.append(rawDetails(r));
}
