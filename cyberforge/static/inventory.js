"use strict";
/* Infrastructure inventory workbench: asset list by layer or by placement, a structured editor that
   adapts to the asset type, and the layered topology. Saves go through the revision-checked design
   API, and a save is refused when the asset changed since it was opened, so concurrent edits are not
   silently overwritten. */
let assetCatalog=null,invSelected="",invIsNew=false,invQuality="",invRel=null,invIdTouched=false,invReopen=false,invBaseline="",invIdx=null,invSearchTimer=0;
const INV_EDITED=["runs_on","attached_to","depends_on","connects_to"];
const INV_CONTROLS=[["mfa","MFA"],["backup","Backup"],["monitoring","Monitoring"],["segmentation","Segmentation"]];
const INV_ENV={production:"Production",staging:"Staging",test:"Test",development:"Development",dr:"Disaster recovery"};
const INV_FIELD_IDS={ip_address:"invIp",vlan:"invVlan",os:"invOs",os_version:"invOsVersion",vendor:"invVendor",model:"invModel",firmware_version:"invFirmware",software:"invSoftware",software_version:"invSoftwareVersion"};
const INV_VERSION_PAIRS=[["software","software_version"],["os","os_version"],["model","firmware_version"]];
const INV_LIST_LIMIT=500,INV_NAME=/^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/;

function invType(t){return assetCatalog?.types.find(x=>x.type===t)||{type:t,label:t,layer:"other",fields:Object.keys(INV_FIELD_IDS)}}
function invShort(t){return invType(t).label.split(" (")[0]}
function invLayers(){return assetCatalog?.layers||[{id:"other",label:"Assets"}]}
function invBuildIndex(p){
  const byId=new Map(p.assets.map(a=>[a.asset_id,a])),out=new Map(),inc=new Map();
  for(const r of p.relationships){if(!out.has(r.source_id))out.set(r.source_id,[]);out.get(r.source_id).push(r);if(!inc.has(r.target_id))inc.set(r.target_id,[]);inc.get(r.target_id).push(r)}
  invIdx={project:p,byId,out,inc};
}
function idx(){if(!invIdx||invIdx.project!==project)invBuildIndex(project);return invIdx}
function invAsset(id){return project?idx().byId.get(id):undefined}
function invName(id){return invAsset(id)?.hostname||id}
function invOut(id,kind){return (idx().out.get(id)||[]).filter(r=>!kind||r.relation_type===kind)}
function invIn(id,kind){return (idx().inc.get(id)||[]).filter(r=>!kind||r.relation_type===kind)}

async function invLoadCatalog(){
  try{const r=await fetch("/static/asset-types.json",{cache:"no-store"});if(!r.ok)throw Error("HTTP "+r.status);assetCatalog=await r.json()}
  catch(_){$("invEditorHint").textContent="Asset types could not be loaded, so the editor is unavailable. Reload the page to try again.";$("invAdd").disabled=true;return}
  const type=$("invType");type.replaceChildren();
  for(const layer of assetCatalog.layers){const g=document.createElement("optgroup");g.label=layer.label;for(const t of assetCatalog.types.filter(x=>x.layer===layer.id)){const o=el("option",t.label);o.value=t.type;g.append(o)}if(g.children.length)type.append(g)}
  for(const layer of assetCatalog.layers){const o=el("option",layer.label);o.value=layer.id;$("invLayer").append(o)}
  const env=$("invEnvironment");env.replaceChildren();const none=el("option","Not set");none.value="";env.append(none);
  for(const e of assetCatalog.environments){const o=el("option",INV_ENV[e]||e);o.value=e;env.append(o)}
  const controls=$("invControls");controls.replaceChildren();
  for(const [key,label] of INV_CONTROLS){const l=el("label",label+" ");const s=el("select");s.id="invCtl-"+key;for(const [v,t] of [["unknown","Unknown"],["yes","In place"],["no","Missing"]]){const o=el("option",t);o.value=v;s.append(o)}l.append(s);controls.append(l)}
  if(project){inventoryRefresh(project);if(typeof drawGraph==="function")drawGraph()}
}

/* ---------- Data quality ---------- */
function invHasVersion(a){return INV_VERSION_PAIRS.some(([p,v])=>a[p]&&a[v])}
function invQualityCheck(p){
  const layer=a=>invType(a.type).layer,i=idx();
  const hasHosts=p.assets.some(a=>invType(a.type).host&&a.type!=="other");
  const hasSegments=p.assets.some(a=>a.type==="network_segment");
  const placed=a=>(i.out.get(a.asset_id)||[]).some(r=>r.relation_type==="runs_on"||r.relation_type==="hosts")||(i.inc.get(a.asset_id)||[]).some(r=>r.relation_type==="hosts");
  const networked=a=>(i.out.get(a.asset_id)||[]).some(r=>r.relation_type==="attached_to"||(r.relation_type==="depends_on"&&layer(i.byId.get(r.target_id)||{type:""})==="network"));
  const versionable=a=>(invType(a.type).fields||[]).some(f=>f==="software_version"||f==="os_version"||f==="firmware_version");
  return {
    unplaced:hasHosts?p.assets.filter(a=>["platform","application"].includes(layer(a))&&!placed(a)):[],
    network:hasSegments?p.assets.filter(a=>["compute","endpoint"].includes(layer(a))&&a.type!=="kubernetes_cluster"&&!networked(a)):[],
    version:p.assets.filter(a=>versionable(a)&&!invHasVersion(a)),
  };
}
const INV_QUALITY={unplaced:["without a host","Record where it runs so host failures reach it."],network:["without a network","Attach it to a segment so network failures reach it."],version:["without product and version","Exposure cannot match advisories to it."]};

function invSummary(p){
  const root=$("inventorySummary");root.replaceChildren();if(!p)return;
  const counts=el("div",null,"inv-counts");
  for(const layer of invLayers()){const n=p.assets.filter(a=>invType(a.type).layer===layer.id).length;if(!n)continue;
    const b=el("button",null,"count-chip");b.type="button";b.append(el("strong",n),document.createTextNode(" "+layer.label));
    b.addEventListener("click",()=>{$("invLayer").value=layer.id;invQuality="";invList()});counts.append(b)}
  const n=k=>p.relationships.filter(r=>r.relation_type===k).length;
  counts.append(el("span",n("runs_on")+" placements, "+n("attached_to")+" network attachments, "+n("depends_on")+" dependencies","summary-line"));
  root.append(counts);
  const q=invQualityCheck(p),gaps=el("div",null,"inv-quality");
  for(const [key,[label,why]] of Object.entries(INV_QUALITY)){if(!q[key].length)continue;
    const b=el("button",null,"badge warn quality-chip");b.type="button";b.textContent=q[key].length+" "+label;b.title=why;b.setAttribute("aria-pressed",String(invQuality===key));
    b.addEventListener("click",()=>{invQuality=invQuality===key?"":key;invSummary(project);invList()});gaps.append(b)}
  if(!gaps.children.length&&p.assets.length)gaps.append(badge("Placement, network and versions recorded for every asset that needs them","ok"));
  root.append(gaps);
}

/* ---------- Asset list ---------- */
function invPlacementText(id){
  const hosts=invOut(id,"runs_on").map(r=>r.target_id);
  if(!hosts.length)return "";
  if(hosts.length>1)return "on any of "+hosts.map(invName).join(", ");
  const chain=[];let cur=hosts[0];const seen=new Set([id]);
  while(cur&&!seen.has(cur)&&chain.length<4){seen.add(cur);chain.push(invName(cur));const next=invOut(cur,"runs_on");cur=next.length===1?next[0].target_id:""}
  return "on "+chain.join(" › ");
}
function invItem(a,gaps){
  const b=el("button",null,"inv-item"+(a.asset_id===invSelected?" selected":""));b.type="button";b.dataset.id=a.asset_id;
  if(a.asset_id===invSelected)b.setAttribute("aria-current","true");
  const top=el("span",null,"inv-item-top");top.append(el("span",a.hostname,"name"),el("span","C"+a.criticality,"crit-tag"+(a.criticality>=4?" high":"")));
  const detail=a.type==="network_segment"?[a.vlan?"VLAN "+a.vlan:"",a.ip_address].filter(Boolean).join(" "):(a.software?(a.software+" "+(a.software_version||"")).trim():a.os?(a.os+" "+(a.os_version||"")).trim():"");
  b.append(top,el("span",[invShort(a.type),a.zone,detail,invPlacementText(a.asset_id)].filter(Boolean).join(", "),"meta"));
  const flags=Object.keys(INV_QUALITY).filter(k=>gaps[k].has(a.asset_id));
  if(flags.length){const f=el("span",null,"flags");for(const k of flags)f.append(badge(INV_QUALITY[k][0].replace("without ","no "),"warn"));b.append(f)}
  b.addEventListener("click",()=>invOpen(a.asset_id));
  return b;
}
function invList(){
  const root=$("invList");root.replaceChildren();const note=$("invFilterNote");note.replaceChildren();
  if(!project){root.append(el("p","Select or create a project first.","summary-line"));return}
  if(!project.assets.length){root.append(el("p","No assets yet. Add one, import a CSV or IaC file, or load the sample environment from Home.","summary-line"));return}
  const q=invQualityCheck(project),gaps=Object.fromEntries(Object.entries(q).map(([k,v])=>[k,new Set(v.map(a=>a.asset_id))]));
  const term=$("invSearch").value.trim().toLowerCase(),layer=$("invLayer").value;
  const match=a=>(!layer||invType(a.type).layer===layer)&&(!invQuality||gaps[invQuality].has(a.asset_id))&&(!term||[a.hostname,a.asset_id,invType(a.type).label,a.zone,a.ip_address,a.software,a.os,a.vendor,a.model,a.site,a.owner].some(x=>String(x||"").toLowerCase().includes(term)));
  const shown=project.assets.filter(match);
  if(invQuality){note.append(document.createTextNode("Showing "+shown.length+" asset"+(shown.length===1?"":"s")+" "+INV_QUALITY[invQuality][0]+". "),button("Show all","link",async()=>{invQuality="";invSummary(project);invList()}))}
  else if(shown.length!==project.assets.length)note.textContent="Showing "+shown.length+" of "+project.assets.length+" assets.";
  // The placement tree needs every host present, so filters fall back to the flat list.
  const filtered=term||invQuality||layer;
  if($("invView").value==="placement"&&!filtered){invTree(root,shown,gaps);return}
  if($("invView").value==="placement")note.append(document.createTextNode((note.textContent?" ":"")+"Filters show a flat list; clear them to see where things run."));
  let budget=INV_LIST_LIMIT;
  for(const l of invLayers()){
    const items=shown.filter(a=>invType(a.type).layer===l.id).sort((a,b)=>invType(a.type).label.localeCompare(invType(b.type).label)||a.hostname.localeCompare(b.hostname));
    if(!items.length||budget<=0)continue;
    const section=el("section",null,"inv-group");section.append(el("h3",l.label+" ("+items.length+")"));
    const ul=el("ul");for(const a of items.slice(0,budget)){const li=el("li");li.append(invItem(a,gaps));ul.append(li)}
    budget-=items.length;section.append(ul);root.append(section);
  }
  if(shown.length>INV_LIST_LIMIT)root.append(el("p","Showing the first "+INV_LIST_LIMIT+" of "+shown.length+" matches. Search or filter to narrow the list.","summary-line"));
  if(!root.children.length)root.append(el("p","No assets match.","summary-line"));
}
function invTree(root,assets,gaps){
  const ids=new Set(assets.map(a=>a.asset_id)),children=new Map(),hostsOf=new Map();
  for(const r of project.relationships)if(r.relation_type==="runs_on"&&ids.has(r.source_id)&&ids.has(r.target_id)){
    if(!children.has(r.target_id))children.set(r.target_id,[]);children.get(r.target_id).push(r.source_id);
    if(!hostsOf.has(r.source_id))hostsOf.set(r.source_id,[]);hostsOf.get(r.source_id).push(r.target_id)}
  const order=invLayers().map(l=>l.id),rank=a=>order.indexOf(invType(a.type).layer);
  const sort=list=>list.map(invAsset).filter(Boolean).sort((a,b)=>rank(b)-rank(a)||a.hostname.localeCompare(b.hostname));
  const first=new Map();let budget=INV_LIST_LIMIT;
  const node=(a,depth)=>{
    budget--;const li=el("li");
    if(first.has(a.asset_id)){li.append(invItem(a,gaps),el("span","Shown under "+invName(first.get(a.asset_id))+" with everything that runs on it.","tree-note"));return li}
    first.set(a.asset_id,depth.at(-1)||"");li.append(invItem(a,gaps));
    const kids=sort(children.get(a.asset_id)||[]);
    if(kids.length&&depth.length<8&&budget>0){const ul=el("ul");for(const k of kids)if(budget>0)ul.append(node(k,[...depth,a.asset_id]));li.append(ul)}
    return li;
  };
  const roots=sort(assets.filter(a=>!hostsOf.has(a.asset_id)).map(a=>a.asset_id));
  const hosts=roots.filter(a=>children.has(a.asset_id)||invType(a.type).host),rest=roots.filter(a=>!hosts.includes(a));
  if(hosts.length){const s=el("section",null,"inv-group inv-tree");s.append(el("h3","Hosts and what runs on them"));const ul=el("ul");for(const a of hosts)if(budget>0)ul.append(node(a,[]));s.append(ul);root.append(s)}
  if(rest.length&&budget>0){const s=el("section",null,"inv-group");s.append(el("h3","Not placed on a host ("+rest.length+")"),el("p","Network devices, segments and endpoints usually stand on their own. Software listed here has no recorded host.","hint"));const ul=el("ul");for(const a of rest.slice(0,budget)){const li=el("li");li.append(invItem(a,gaps));ul.append(li)}s.append(ul);root.append(s)}
  if(budget<=0)root.append(el("p","The tree is cut at "+INV_LIST_LIMIT+" entries. Use the layer view with a search for larger inventories.","summary-line"));
}

/* ---------- Editor ---------- */
function invPicker(rootId,candidates,selected,onChange,emptyText){
  const root=$(rootId);root.replaceChildren();
  const ul=el("ul",null,"chips");
  for(const id of selected){const li=el("li",null,"chip");li.append(el("span",invName(id)));const x=el("button","×","chip-remove");x.type="button";x.setAttribute("aria-label","Remove "+invName(id));x.addEventListener("click",()=>onChange(selected.filter(s=>s!==id)));li.append(x);ul.append(li)}
  if(!selected.length)ul.append(el("li",emptyText,"chip-empty"));
  root.append(ul);
  const choices=candidates.filter(a=>!selected.includes(a.asset_id));
  if(choices.length){
    const labelId=root.getAttribute("aria-labelledby"),s=el("select");s.setAttribute("aria-label","Add to "+(labelId?$(labelId).textContent:root.getAttribute("aria-label")||"list"));
    const first=el("option","Add…");first.value="";s.append(first);
    for(const a of choices.sort((x,y)=>x.hostname.localeCompare(y.hostname))){const o=el("option",a.hostname+" ("+invShort(a.type)+")");o.value=a.asset_id;s.append(o)}
    s.addEventListener("change",()=>{if(s.value)onChange([...selected,s.value])});root.append(s);
  }
}
function invRenderRelations(){
  const id=invIsNew?null:invSelected,others=project.assets.filter(a=>a.asset_id!==id),R=invRel;
  invPicker("invRunsOn",others.filter(a=>invType(a.type).host),R.runs,v=>{R.runs=v;invRenderRelations()},"Not recorded");
  if(R.netLocked){
    const root=$("invNetwork");root.replaceChildren(el("p","Attached to "+R.netOriginal.map(r=>invName(r.target_id)+(r.group?" (group "+r.group+")":"")).join(", ")+". These links use several redundancy groups, which this form cannot edit; they are kept as they are. Change them with the relationships CSV.","notice"));
    $("invNetMode").closest("label").hidden=true;
  }else{
    invPicker("invNetwork",others.filter(a=>a.type==="network_segment"),R.net,v=>{R.net=v;invRenderRelations()},project.assets.some(a=>a.type==="network_segment")?"None":"No network segments yet");
    $("invNetMode").closest("label").hidden=R.net.length<2;$("invNetMode").value=R.netMode;
  }
  invPicker("invDepends",others,R.deps,v=>{R.deps=v;invRenderRelations()},"None");
  invPicker("invTalks",others,R.talks,v=>{R.talks=v;invRenderRelations()},"None");
  const groups=$("invGroups");groups.replaceChildren();
  R.groups.forEach((g,i)=>{
    const box=el("div",null,"group-box"),head=el("div",null,"group-head");
    const name=el("input");name.value=g.name;name.maxLength=64;name.setAttribute("aria-label","Redundancy group name");name.addEventListener("input",()=>{g.name=name.value.trim()});
    head.append(el("span","Group"),name,button("Remove group","link",async()=>{R.groups.splice(i,1);invRenderRelations()}));
    const pick=el("div",null,"picker");pick.id="invGroupPick-"+i;pick.setAttribute("aria-label","members of group "+g.name);box.append(head,pick);groups.append(box);
    invPicker(pick.id,others,g.members,v=>{g.members=v;invRenderRelations()},"Pick at least two alternatives");
  });
}
$("invNetMode").addEventListener("change",()=>{if(invRel)invRel.netMode=$("invNetMode").value});
function invShowFields(asset){
  const t=invType($("invType").value),fields=new Set(t.fields||[]);
  // Fields that already hold data stay visible even if the type would not normally use them.
  if(asset)for(const f of Object.keys(INV_FIELD_IDS))if(asset[f])fields.add(f);
  for(const [field,id] of Object.entries(INV_FIELD_IDS))$(id).closest("label").hidden=!fields.has(field);
  $("invIpLabel").textContent=t.type==="network_segment"?"Subnet (CIDR)":t.layer==="network"||t.type==="storage"?"Management IP":"IP addresses";
  $("invTech").hidden=!fields.size;
}
function invFillDatalists(){
  for(const [id,key] of [["invZones","zone"],["invSites","site"],["invOwners","owner"]]){const dl=$(id);dl.replaceChildren();for(const v of [...new Set(project.assets.map(a=>a[key]).filter(Boolean))].sort().slice(0,200)){const o=el("option");o.value=v;dl.append(o)}}
}
function invContext(id){
  const root=$("invContext");root.replaceChildren();if(!id)return;
  const by=k=>invIn(id,k).map(r=>invName(r.source_id));
  for(const [label,list] of [["Runs here",by("runs_on")],["Attached here",by("attached_to")],["Needed by",by("depends_on")]])if(list.length)root.append(el("p",label+": "+list.join(", ")+".","hint"));
  const legacy=[...invOut(id,"hosts").map(r=>invName(r.target_id)),...invIn(id,"hosts").map(r=>invName(r.source_id))];
  if(legacy.length)root.append(el("p","Older 'hosts' context links with "+legacy.join(", ")+" are kept as they are and do not cause failures. Record placement with Runs on instead.","notice"));
}
function invState(d,id){
  // The parts of the model one asset's editor owns; used to detect edits made elsewhere since opening.
  const a=d.assets.find(x=>x.asset_id===id),rels=d.relationships.filter(r=>r.source_id===id).map(r=>[r.target_id,r.relation_type,r.group||""].join("|")).sort();
  return JSON.stringify([a?Object.keys(a).sort().map(k=>[k,a[k]]):null,rels,(d.controls||{})[id]||{}]);
}
function invOpen(id){
  const a=invAsset(id);if(!a)return;
  if(!assetCatalog){message("Asset types could not be loaded; reload the page",true);return}
  invSelected=id;invIsNew=false;invIdTouched=true;invBaseline=invState(project,id);
  const rel=invOut(id),net=rel.filter(r=>r.relation_type==="attached_to"),netGroups=new Set(net.map(r=>r.group||""));
  const groups={};for(const r of rel.filter(r=>r.relation_type==="depends_on"&&r.group)){(groups[r.group]??=[]).push(r.target_id)}
  const runs=rel.filter(r=>r.relation_type==="runs_on");
  invRel={runs:runs.map(r=>r.target_id),runsGroup:runs.find(r=>r.group)?.group||"",net:net.map(r=>r.target_id),netGroup:net.find(r=>r.group)?.group||"",netMode:net.some(r=>r.group)?"any":"all",
    netLocked:netGroups.size>1,netOriginal:net,deps:rel.filter(r=>r.relation_type==="depends_on"&&!r.group).map(r=>r.target_id),groups:Object.entries(groups).map(([name,members])=>({name,members})),talks:rel.filter(r=>r.relation_type==="connects_to").map(r=>r.target_id)};
  $("invEditorTitle").textContent=a.hostname+" ("+invShort(a.type)+")";$("invEditorHint").hidden=true;$("invForm").hidden=false;
  $("invName").value=a.hostname;$("invType").value=a.type;$("invId").value=a.asset_id;$("invId").readOnly=true;$("invZone").value=a.zone;
  $("invEnvironment").value=a.environment||"";$("invCriticality").value=String(a.criticality);$("invSite").value=a.site||"";$("invOwner").value=a.owner||"";
  for(const [field,fid] of Object.entries(INV_FIELD_IDS))$(fid).value=a[field]||"";
  const ctl=project.controls?.[id]||{};for(const [key] of INV_CONTROLS)$("invCtl-"+key).value=ctl[key]||"unknown";
  for(const b of ["invDelete","invSimulate","invRehearse"])$(b).disabled=false;
  invShowFields(a);invFillDatalists();invContext(id);invRenderRelations();invList();invDrawMap();
}
function invStartNew(){
  if(!project)throw Error("Select or create a project first");
  if(!assetCatalog)throw Error("Asset types could not be loaded; reload the page");
  invSelected="";invIsNew=true;invIdTouched=false;invBaseline="";
  invRel={runs:[],runsGroup:"",net:[],netGroup:"",netMode:"all",netLocked:false,netOriginal:[],deps:[],groups:[],talks:[]};
  $("invEditorTitle").textContent="New asset";$("invEditorHint").hidden=true;$("invForm").hidden=false;
  for(const f of ["invName","invId","invSite","invOwner",...Object.values(INV_FIELD_IDS)])$(f).value="";
  $("invId").readOnly=false;$("invZone").value=$("invZone").value||"Internal";$("invEnvironment").value="production";$("invCriticality").value="3";
  const layer=$("invLayer").value,firstOfLayer=assetCatalog.types.find(t=>t.layer===layer);$("invType").value=firstOfLayer?.type||"server";
  for(const [key] of INV_CONTROLS)$("invCtl-"+key).value="unknown";
  for(const b of ["invDelete","invSimulate","invRehearse"])$(b).disabled=true;
  invShowFields(null);invFillDatalists();$("invContext").replaceChildren();invRenderRelations();invList();
  $("invName").focus();
}
$("invType").addEventListener("change",()=>invShowFields(invIsNew?null:invAsset(invSelected)));
$("invId").addEventListener("input",()=>{invIdTouched=true});
$("invName").addEventListener("input",()=>{if(invIsNew&&!invIdTouched)$("invId").value=$("invName").value.toLowerCase().replace(/[^a-z0-9_.-]+/g,"-").replace(/^[^a-z0-9]+|-+$/g,"").slice(0,64)});
function invClose(){invSelected="";invIsNew=false;invRel=null;invBaseline="";$("invForm").hidden=true;$("invEditorHint").hidden=false;$("invEditorTitle").textContent="Select an asset"}

function invLink(source,target,kind,group){const r={source_id:source,target_id:target,relation_type:kind};if(group)r.group=group;return r}
function invCollect(){
  const existing=invIsNew?{}:invAsset(invSelected)||{};
  const a={asset_id:$("invId").value.trim(),type:$("invType").value,hostname:$("invName").value.trim(),zone:$("invZone").value.trim(),criticality:Number($("invCriticality").value),environment:$("invEnvironment").value,site:$("invSite").value.trim(),owner:$("invOwner").value.trim()};
  // Visible fields come from the form; hidden ones keep their stored values, so nothing is erased.
  for(const [field,fid] of Object.entries(INV_FIELD_IDS))a[field]=$(fid).closest("label").hidden?(existing[field]||""):$(fid).value.trim();
  if(!a.hostname||!a.zone)throw Error("Name and zone are required");
  if(!INV_NAME.test(a.asset_id))throw Error("Asset ID must start with a letter or digit and use only letters, digits, '.', '_' or '-'");
  const R=invRel,links=[],reserved=new Map();
  const hosts=R.runs.filter(h=>invType(invAsset(h)?.type).host),runsGroup=hosts.length>1?R.runsGroup||"hosts":"";
  for(const h of hosts)links.push(invLink(a.asset_id,h,"runs_on",runsGroup));
  if(runsGroup)reserved.set(runsGroup,"placement");
  if(R.netLocked)links.push(...R.netOriginal.map(r=>invLink(a.asset_id,r.target_id,"attached_to",r.group||"")));
  else{const netGroup=R.net.length>1&&R.netMode==="any"?R.netGroup||"networks":"";for(const n of R.net)links.push(invLink(a.asset_id,n,"attached_to",netGroup));if(netGroup)reserved.set(netGroup,"network")}
  for(const r of links)if(r.group&&r.relation_type==="attached_to")reserved.set(r.group,"network");
  for(const d of R.deps)links.push(invLink(a.asset_id,d,"depends_on",""));
  for(const g of R.groups){
    if(!INV_NAME.test(g.name))throw Error("Give each redundancy group a name using letters, digits, '.', '_' or '-'");
    if(reserved.has(g.name))throw Error("Group name "+g.name+" is already used by this asset's "+reserved.get(g.name)+" links; choose another");
    reserved.set(g.name,"dependency");
    if(g.members.length<2)throw Error("Redundancy group "+g.name+" needs at least two alternatives");
    for(const m of g.members){if(R.deps.includes(m))throw Error(invName(m)+" is both a mandatory dependency and in group "+g.name);links.push(invLink(a.asset_id,m,"depends_on",g.name))}
  }
  for(const t of R.talks)links.push(invLink(a.asset_id,t,"connects_to",""));
  const keys=new Set();for(const l of links){const k=l.target_id+"|"+l.relation_type;if(keys.has(k))throw Error(invName(l.target_id)+" appears twice as "+l.relation_type.replace("_"," "));keys.add(k)}
  const controls=Object.fromEntries(INV_CONTROLS.map(([k])=>[k,$("invCtl-"+k).value]));
  return {asset:a,links,controls};
}
function invDropOrphanGroups(rels){
  const count={};for(const r of rels)if(r.group){const k=r.source_id+"|"+r.group;count[k]=(count[k]||0)+1}
  return rels.map(r=>r.group&&count[r.source_id+"|"+r.group]<2?(({group,...rest})=>rest)(r):r);
}
async function invSaveDesign(change){
  // Both requests target the project that was selected when the save started.
  const owner=pid,base="/projects/"+encodeURIComponent(owner),d=await api(base+"/design");
  change(d);d.relationships=invDropOrphanGroups(d.relationships);
  if(d.assets.length>1000)throw Error("The inventory editor handles up to 1,000 assets; use CSV import for larger inventories");
  if(d.relationships.length>5000)throw Error("The model is limited to 5,000 relationships");
  const saved=await api(base+"/design","PUT",d);
  if(typeof markModelChanged==="function")markModelChanged();
  return pid===owner?saved:null;
}
function invGuard(d,id){if(invBaseline&&invState(d,id)!==invBaseline){const e=Error(invName(id)+" was changed by someone else since you opened it. The latest version is now loaded; reapply your edits and save again.");e.conflict=true;throw e}}
async function invOnConflict(e,id){if(e.conflict){invSelected=id;invReopen=true;await refresh()}throw e}
bind("invAdd",async()=>invStartNew());
bind("invSave",async()=>{
  const {asset,links,controls}=invCollect(),isNew=invIsNew,id=asset.asset_id;
  if(isNew&&invAsset(id))throw Error("Asset ID "+id+" already exists");
  const saved=await invSaveDesign(d=>{
    const i=d.assets.findIndex(x=>x.asset_id===id);
    if(isNew){if(i>=0)throw Error("Asset ID "+id+" already exists");d.assets.push(asset)}
    else{if(i<0)throw Error("This asset was deleted elsewhere; reload the project");invGuard(d,id);d.assets[i]={...d.assets[i],...asset}}
    d.relationships=d.relationships.filter(r=>!(r.source_id===id&&INV_EDITED.includes(r.relation_type))).concat(links);
    d.controls[id]=controls;
  }).catch(e=>invOnConflict(e,id));
  if(!saved)return;
  invSelected=id;invIsNew=false;invReopen=true;
  await refresh();
});
bind("invCancel",async()=>{if(invIsNew)invClose();else invOpen(invSelected)});
bind("invDelete",async()=>{
  const id=invSelected;if(!id)return;
  const incoming=invIn(id).length,outgoing=invOut(id).length;
  if(!window.confirm("Delete "+invName(id)+"? Its "+incoming+" incoming and "+outgoing+" outgoing relationships are removed too."))return;
  const saved=await invSaveDesign(d=>{
    invGuard(d,id);
    d.assets=d.assets.filter(a=>a.asset_id!==id);d.relationships=d.relationships.filter(r=>r.source_id!==id&&r.target_id!==id);delete d.controls[id];delete d.layout[id];
  }).catch(e=>invOnConflict(e,id));
  if(!saved)return;
  invClose();await refresh();
});
bind("invSimulate",async()=>{if(invSelected&&typeof showBlast==="function")await showBlast(invSelected)});
bind("invRehearse",async()=>{if(invSelected&&typeof rehearse==="function")await rehearse(invSelected)});
bind("invAddGroup",async()=>{if(!invRel)return;let n=invRel.groups.length+1;while(invRel.groups.some(g=>g.name==="group-"+n))n++;invRel.groups.push({name:"group-"+n,members:[]});invRenderRelations()});
$("invSearch").addEventListener("input",()=>{clearTimeout(invSearchTimer);invSearchTimer=setTimeout(invList,150)});
for(const id of ["invLayer","invView"])$(id).addEventListener("change",invList);

/* ---------- Topology and export ---------- */
function invDrawMap(){if(project&&!$("inventory").hidden)CyberGraph.render($("inventoryMap"),project,"All zones",$("topoSearch").value,a=>invOpen(a.asset_id),null,{group:$("topoGroup").value,focus:invSelected})}
$("topoGroup").addEventListener("change",invDrawMap);$("topoSearch").addEventListener("input",invDrawMap);
function invCsv(rows,cols){
  const cell=v=>{let s=String(v??"");if(/^[=+\-@\t\r]/.test(s))s="'"+s;return /[",\n\r]/.test(s)?'"'+s.replaceAll('"','""')+'"':s};
  return [cols.join(","),...rows.map(r=>cols.map(c=>cell(r[c])).join(","))].join("\n")+"\n";
}
function invDownload(text,name){const url=URL.createObjectURL(new Blob([text],{type:"text/csv"})),a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
const INV_COLUMNS=["asset_id","type","hostname","zone","criticality","environment","site","owner","ip_address","vlan","os","os_version","vendor","model","firmware_version","software","software_version"];
bind("exportAssets",async()=>{if(!project)throw Error("Select a project");invDownload(invCsv(project.assets,INV_COLUMNS),"cyberforge-assets.csv")});
bind("exportRelations",async()=>{if(!project)throw Error("Select a project");invDownload(invCsv(project.relationships,["source_id","target_id","relation_type","group"]),"cyberforge-relationships.csv")});

/* ---------- Hooks ---------- */
function inventoryRefresh(p){
  if(!p){invClose();$("inventorySummary").replaceChildren();$("invList").replaceChildren();$("inventoryMap").replaceChildren();return}
  invBuildIndex(p);
  if(invSelected&&!invAsset(invSelected))invClose();
  invSummary(p);invList();
  if(invReopen&&invSelected){invReopen=false;invOpen(invSelected)}
  else if(!invIsNew&&invSelected)invContext(invSelected);
  invDrawMap();
}
function inventoryReset(){invClose();invQuality="";invIdx=null;for(const id of ["invSearch","topoSearch"])$(id).value="";$("invLayer").value="";for(const id of ["inventorySummary","invList","invFilterNote","inventoryMap"])$(id).replaceChildren()}
invLoadCatalog();
