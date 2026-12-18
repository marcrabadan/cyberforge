'use strict';

const $ = id => document.getElementById(id);
const example = `source_id,target_id
portal,orders-api
orders-api,orders-db
orders-api,dns
orders-db,volume
billing,orders-api`;

// Only hard prerequisites propagate. Postorder also gives a safe repair sequence.
function dependencyOrder(graph, service) {
  const visiting = new Set(), ordered = new Set();
  function visit(id) {
    if (ordered.has(id)) return;
    if (visiting.has(id)) throw Error('Circular dependency. Use an acyclic model for this drill.');
    visiting.add(id);
    graph.get(id).forEach(visit);
    visiting.delete(id);
    ordered.add(id);
  }
  visit(service);
  return [...ordered];
}

function parseCSV(text) {
  // IDs cannot contain commas, embedded quotes or newlines, even in quoted fields.
  const lines = text.replace(/^\uFEFF/, '').trimEnd().split(/\r?\n/);
  const fields = line => line.split(',').map(value => value.trim().replace(/^"([^"]*)"$/, '$1'));
  const header = fields(lines.shift());
  const columns = ['source_id', 'target_id', 'relation_type', 'group'];
  if (header.length < 2 || header.some((name, i) => name !== columns[i])) {
    throw Error('Expected source_id,target_id with optional relation_type and group columns. See CSV format.');
  }
  if (lines.length > 200) throw Error('Use at most 200 relationship rows.');
  const graph = new Map(), groups = new Map();
  let skipped = 0;
  lines.forEach((line, i) => {
    const row = fields(line);
    const [source, target, type = 'depends_on', group] = row;
    const invalid = reason => { throw Error(`Row ${i + 2} · ${reason}`); };
    if (row.length !== header.length) invalid('Column count differs from the header.');
    if (![source, target].every(id => /^[A-Za-z0-9][A-Za-z0-9_.-]{0,47}$/.test(id))) invalid('Invalid asset ID.');
    if (group && !/^[a-zA-Z0-9_.-]{1,48}$/.test(group)) invalid('Invalid dependency group.');
    if (['hosts', 'connects_to'].includes(type)) {
      skipped++;
      return;
    }
    if (!['depends_on', 'runs_on', 'attached_to'].includes(type)) invalid('Unsupported relationship.');
    if (source === target) invalid('An asset cannot depend on itself.');
    for (const id of [source, target]) if (!graph.has(id)) graph.set(id, new Set());
    if (graph.size > 50) invalid('Use at most 50 assets.');
    if (graph.get(source).has(target)) invalid('Duplicate dependency.');
    graph.get(source).add(target);
    if (group) groups.set(source+'|'+target,group);
  });
  if (!graph.size) throw Error('No required dependencies found. Include at least one source and target.');
  const services = [...graph.keys()].filter(id => graph.get(id).size);
  const orders = new Map(services.map(id => [id, dependencyOrder(graph, id)]));
  services.sort((a, b) => orders.get(b).length - orders.get(a).length);
  return {graph, groups, services, orders, skipped};
}

let model, run, generation = 0;
const practiceFaults = new Set();

function clearData() {
  generation++;
  practiceFaults.clear();
  $('preview-status').textContent = '';
  original = model = run = pilot = undefined;
  $('patch-lab').open=false;
  $('metadata').hidden=true;
  $('edit-group').value=$('declarations').value='';
  for(const id of ['pilot','patch-status','patch-events','resources','unresolved','edit-from','edit-to','edit-result'])$(id).replaceChildren();
  $('file').value = '';
  $('level').selectedIndex = 0;
  for (const id of ['service','standby','summary','brief','target','assets','wave','status','message','log','steps','error']) {
    $(id).replaceChildren();
  }
  $('summary').textContent = 'Load a model to select a service.';
  $('setup').hidden = false;
  $('options').disabled = true;
  for (const id of ['clear','design','map','mission','solution']) $(id).hidden = true;
}

// The editor operates on a disposable working copy. A failed edit never replaces the graph.
let original;
function installGraph(next) {
  model=next;
  $('summary').textContent = model.graph.size+' assets · '+model.services.length+' services · '+model.skipped+' informational links skipped';
  for (const id of ['edit-from','edit-to']) $(id).replaceChildren(...[...model.graph.keys()].map(x=>new Option(x,x)));
  $('service').replaceChildren(...model.services.map(id=>new Option(id,id)));
  $('clear').hidden = $('options').disabled = false;
  $('edit-result').textContent='';
  configure();
}
function loadModel(text) {
  original=parseCSV(text);
  installGraph(original);
  $('service').focus();
}

function blockedBy(id, down) {
  const missing=[], groups=new Map();
  for(const dep of model.graph.get(id)){
    const group=model.groups.get(id+'|'+dep);
    if(!group){if(down.has(dep))missing.push(dep);continue;}
    if(!groups.has(group))groups.set(group,[]);
    groups.get(group).push(dep);
  }
  let reduced=false;
  for(const members of groups.values()){
    if(members.every(dep=>down.has(dep))) missing.push('one of '+members.join(' or '));
    else if(members.some(dep=>down.has(dep))) reduced=true;
  }
  return {missing,reduced};
}

$('edit-undo').onclick=()=>installGraph(original);
$('edit-apply').onclick=()=>{
  const from=$('edit-from').value,to=$('edit-to').value;
  const rows=['source_id,target_id,relation_type,group'];
  for(const [source,targets] of model.graph) for(const target of targets){
    if(source===from&&target===to)continue;
    rows.push([source,target,'depends_on',model.groups.get(source+'|'+target)||''].join(','));
  }
  const link=$('edit-kind').value, group=$('edit-group').value.trim();
  if(link==='group'&&!/^[A-Za-z0-9_.-]{1,48}$/.test(group)){
    $('edit-result').textContent='Enter a group ID.';return;
  }
  if(link!=='remove')rows.push([from,to,'depends_on',link==='group'?group:''].join(','));
  try{
    const draft=parseCSV(rows.join('\n'));
    draft.skipped=model.skipped;
    for(const node of model.graph.keys())if(!draft.graph.has(node))draft.graph.set(node,new Set());
    installGraph(draft);
    $('edit-result').textContent='Working copy updated. Reset to compare with the original.';
  }catch(error){$('edit-result').textContent=error.message;}
};

// Allow only selected metadata, never plan values, secret resources or user variables.
function previewMetadata(data) {
  const names=new Set(), links=[];
  const id=value=>{
    if(typeof value!=='string'||!/^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,47}$/.test(value))throw Error();
    return value;
  };
  function add(name){names.add(id(name));if(names.size>50)throw Error();}
  function link(from,to){links.push([id(from),id(to)]);if(links.length>200)throw Error();}
  if(data.services){
    for(const [name,body] of Object.entries(data.services)){
      if(!body||typeof body!=='object'||Array.isArray(body))throw Error();
      add(name);
      const deps=body.depends_on||[];
      if(typeof deps!=='object')throw Error();
      for(const dep of Array.isArray(deps)?deps:Object.keys(deps))link(name,dep);
    }
  }else if(Array.isArray(data.resource_changes)){
    for(const r of data.resource_changes) if(r.mode==='managed'&&r.change?.actions?.join()!=='delete')add(r.address);
    for(const r of data.configuration?.root_module?.resources||[])if(names.has(r.address))
      for(const dep of r.depends_on||[])link(r.address,dep);
  }else if(data.kind){
    const workloads=[],services=[];
    for(const r of data.kind==='List'?data.items:[data]){
      if(!['Deployment','StatefulSet','DaemonSet','Service','Ingress','Job','CronJob','Pod'].includes(r.kind))continue;
      const zone=id(r.metadata.namespace||'default'),name=[zone,r.kind,id(r.metadata.name)].join('.');
      add(name);
      if(r.kind==='Service')services.push({zone,name,selector:r.spec?.selector});
      if(['Deployment','StatefulSet','DaemonSet','Pod'].includes(r.kind))
        workloads.push({zone,name,labels:(r.kind==='Pod'?r.metadata:r.spec?.template?.metadata)?.labels});
    }
    for(const service of services){
      const keys=Object.keys(service.selector||{});
      if(!keys.length)continue;
      const matches=workloads.filter(w=>w.zone===service.zone&&keys.every(k=>
        w.labels&&Object.hasOwn(w.labels,k)&&w.labels[k]===service.selector[k]));
      if(matches.length===1)link(service.name,matches[0].name);
      else links.push([service.name,null]);
    }
  }else if(data.all){
    function group(node,depth){
      if(depth>15)throw Error();
      for(const name of Object.keys(node.hosts||{}))add(name);
      for(const child of Object.values(node.children||{}))group(child,depth+1);
    }
    group(data.all,0);
  }else{
    for(const asset of data.assets||[])add(asset.asset_id);
    for(const rel of data.relationships||[]){
      if(rel.relation_type!=='depends_on'||rel.group)throw Error();
      link(rel.source_id,rel.target_id);
    }
  }
  if(!names.size)throw Error();
  $('metadata').hidden=false;
  $('resources').textContent=[...names].join(' · ');
  const known=links.filter(([a,b])=>names.has(a)&&names.has(b));
  $('declarations').value=['source_id,target_id',...known.map(pair=>pair.join(','))].join('\n');
  $('unresolved').textContent=known.length+' proposed links · '+(links.length-known.length)+' unresolved. Other relationships are unknown. Review and declare required links before starting.';
}
$('accept-metadata').onclick=()=>{
  try{
    const draft=parseCSV($('declarations').value);
    const allowed=new Set($('resources').textContent.split(' · '));
    if([...draft.graph.keys()].some(id=>!allowed.has(id)))throw Error('Use only the identifiers in the preview.');
    original=draft;
    installGraph(original);
    $('metadata').hidden=true;
    $('error').textContent='';
  }catch(error){$('error').textContent=error.message;}
};

$('clear').onclick = () => { clearData(); $('sample').focus(); };
window.addEventListener('pagehide', clearData);
window.addEventListener('pageshow', () => { $('file').value = ''; });
$('sample').onclick = () => { clearData(); loadModel(example); };
$('browse').onclick = () => $('file').click();
$('file').onchange = async () => {
  const file = $('file').files[0];
  if (!file) return;
  clearData();
  const ticket = generation;
  $('clear').hidden = false;
  try {
    if (file.size > 65536) throw Error('Use a file of 64 KiB or less.');
    let text;
    try {
      text = new TextDecoder('utf-8', {fatal: true}).decode(await file.arrayBuffer());
    } catch {
      throw Error('Could not read the file. Choose a UTF-8 file.');
    }
    if (ticket !== generation) return;
    const ext=file.name.toLowerCase().split('.').pop();
    if(ext==='csv')loadModel(text);
    else try{
      if(ext==='json')previewMetadata(JSON.parse(text));
      else if(['yaml','yml'].includes(ext))previewMetadata(localFormats.yaml(text));
      else if(ext==='mmd')previewMetadata(localFormats.diagram(text));
      else throw Error();
    }catch{throw Error('Unsupported or invalid metadata. Use simple JSON, YAML or Mermaid dependencies.');}
  } catch (error) {
    if (ticket === generation) $('error').textContent = error.message;
  }
};

// Separate pilot state from practice faults. A failed dependency cannot pass a service check.
let pilot;
function resetPilot(){
  pilot={reviewed:false,saved:false,staged:false,restarting:false,running:false,interrupted:false};
  $('patch-status').textContent='Candidate only. Verify the installed and running versions.';
  $('patch-events').replaceChildren();
}
$('pilot').onchange=()=>{
  resetPilot();
  showMap(model.orders.get($('service').value));
};
function rehearse(action){
  const id=$('pilot').value, service=$('service').value, order=model.orders.get(service);
  function result(text){
    entry($('patch-events'),id+' · '+text,true);
    const risk=!pilot.reviewed?'Candidate':pilot.running?'Fixed runtime':pilot.restarting?'Activation pending':'Affected';
    $('patch-status').textContent=risk+' · installed '+(pilot.staged?'1.1':'1.0')+
      ' · running '+(pilot.restarting?'offline':pilot.running?'1.1':'1.0');
  }
  if(action==='inspect'){
    pilot.reviewed=true;
    const down=new Set([id,...practiceFaults]);
    for(const node of order)if(blockedBy(node,down).missing.length)down.add(node);
    return result('Simulated restart forecast · '+service+(down.has(service)?' would be unavailable. Review redundancy.':' would remain available.'));
  }
  if(!pilot.reviewed)return result('Confirm the affected runtime first.');
  if(action==='save-pilot'){
    if(pilot.staged)return result('Keep the original rollback point.');
    if(showMap(order).has(id))return result('Restore the pilot before testing a backup.');
    pilot.saved=true;
    return result('Test restore passed on the baseline.');
  }
  if(!pilot.saved)return result('Test a backup before changing the pilot.');
  if(action==='rollback-pilot'){
    pilot.staged=pilot.restarting=pilot.running=false;
    showMap(order);
    return result('Restored baseline. Exposure reopened. Independent faults remain in effect.');
  }
  if(action==='stage-pilot'){
    if(pilot.staged)return result('Update already installed.');
    if(showMap(order).has(id))return result('Pilot unavailable.');
    pilot.staged=true;
    return result('Build installed. Restart required to close exposure.');
  }
  if(!pilot.staged)return result('Install the approved build first.');
  if(action==='activate-pilot'){
    if(pilot.running||pilot.restarting)return result('Run verification.');
    if(showMap(order).has(id))return result('Repair the pilot path first.');
    pilot.restarting=true;
    pilot.interrupted=showMap(order).has(service);
    return result(pilot.interrupted?'Service interruption during restart.':'Service available during restart.');
  }
  if(!pilot.restarting&&!pilot.running)return result('Old runtime still active. Restart the pilot.');
  pilot.restarting=false;
  const down=showMap(order);
  if(down.has(id)||down.has(service)){
    if(!pilot.running)pilot.restarting=true;
    showMap(order);
    return result('Verification failed. Restore dependencies or roll back.');
  }
  pilot.running=true;
  result('Verified 1.1 and '+service+(pilot.interrupted?' after an interruption.':' with no restart outage.'));
}
for(const action of ['inspect','save-pilot','stage-pilot','activate-pilot','check-pilot','rollback-pilot'])
  $(action).onclick=()=>rehearse(action);

function configure() {
  practiceFaults.clear();
  run = undefined;
  $('setup').hidden = false;
  $('mission').hidden = $('solution').hidden = true;
  $('map').hidden = false;
  const order = model.orders.get($('service').value);
  $('pilot').replaceChildren(...order.slice(0,-1).map(id=>new Option(id,id)));
  resetPilot();
  const level = $('level').value;
  $('design').hidden = level !== 'Architect';
  $('standby').replaceChildren(...order.slice().reverse().map(id => new Option(id, id)));
  $('brief').textContent = {
    Junior: 'One fault with repair hints. Three spare minutes.',
    Mid: 'Two simultaneous faults. One spare minute.',
    Senior: 'Two waves. Verify after each one. One spare minute across both.',
    Architect: `Two waves. A repeat outage threatens ${order[0]} in both. Choose one standby to absorb direct faults on that asset. Its dependencies still matter. No spare time.`
  }[level];
  showMap(order);
}

$('service').onchange = $('level').onchange = configure;
$('retry').onclick = () => { configure(); $('service').focus(); };

function entry(list, text, latest = false) {
  const item = document.createElement('li');
  item.textContent = text;
  if (latest) list.prepend(item);
  else list.append(item);
}

function showMap(order, focusId) {
  const down = new Set();
  $('explore').hidden = Boolean(run);
  $('costs').hidden = !run;
  const faults = run ? run.faults : practiceFaults;
  $('target').textContent = `${$('service').value} · ${order.length} assets in scope`;
  $('assets').replaceChildren();
  for (const id of order) {
    const needs = [...model.graph.get(id)];
    const restarting = !run && pilot.restarting && id===$('pilot').value;
    const fault = faults.has(id) || restarting;
    const {missing,reduced}=blockedBy(id,down);
    const blocked=missing.length>0;
    if (fault || blocked) down.add(id);
    const row = document.createElement('div');
    row.className = 'node';
    const name = document.createElement('div');
    name.textContent = id;
    const detail = document.createElement('small');
    detail.textContent = needs.length ? 'Requires → ' + needs.map(dep=>dep+(model.groups.has(id+'|'+dep)?' [any '+model.groups.get(id+'|'+dep)+']':'')).join(', ') : 'No prerequisites';
    name.append(detail);
    const state = document.createElement('span');
    state.className = fault ? 'fault' : blocked || reduced ? 'blocked' : 'ok';
    state.textContent = restarting ? 'Restarting' : fault ? (blocked ? 'Fault + blocked' : 'Fault') : blocked ? 'Blocked' : reduced ? 'Reduced redundancy' : 'Healthy';
    row.append(name, state);
    if (!restarting && (!run || (!run.ended && (fault || blocked)))) {
      const repair = document.createElement('button');
      repair.className = 'btn secondary';
      repair.textContent = run || fault ? 'Repair' : 'Inject fault';
      repair.setAttribute('aria-label', repair.textContent + ' ' + id);
      repair.onclick = () => {
        if (run) return act(id);
        if (!practiceFaults.delete(id)) practiceFaults.add(id);
        showMap(order, id);
      };
      row.append(repair);
    }
    $('assets').prepend(row);
    if (id === focusId) row.querySelector('button')?.focus({preventScroll: true});
  }
  if (!run) {
    const direct=faults.size+Number(pilot.restarting);
    $('restore').disabled = !direct;
    $('preview-status').textContent = `${direct} direct fault${direct === 1 ? '' : 's'} · ${down.size - direct} blocked`;
  }
  return down;
}

function beginWave() {
  const hits = run.waves[run.index];
  run.faults = new Set(hits.filter(id => id !== run.standby));
  const saved = hits.includes(run.standby) ? ` Standby protected ${run.standby}.` : '';
  return `Wave ${run.index + 1} hit ${hits.join(', ')}.${saved}`;
}

$('restore').onclick = () => {
  resetPilot();
  practiceFaults.clear();
  showMap(model.orders.get($('service').value));
};

$('start-map').onclick = $('start').onclick = () => {
  practiceFaults.clear();
  const service = $('service').value, level = $('level').value;
  const order = model.orders.get(service);
  const waves = [level === 'Junior' ? [order[0]] : [order[0], service]];
  if (level === 'Senior' || level === 'Architect') {
    waves.push(order.length > 2 ? [order[0], order[1]] : [order[0]]);
  }
  const standby = level === 'Architect' ? $('standby').value : null;
  // Budget against the optimal design, even if the operator chooses another standby.
  const repairs = waves.flat().length - (standby ? waves.length : 0);
  const spare = standby ? 0 : level === 'Junior' ? 3 : 1;
  run = {service, level, order, waves, standby, index: 0, minutes: 2 * repairs + waves.length + spare};
  $('setup').hidden = true;
  $('mission').hidden = $('verify').hidden = false;
  $('log').replaceChildren();
  update(beginWave());
};

$('verify').onclick = () => act();

function act(id) {
  if (!run || run.ended) return;
  let cost = 1, outcome;
  if (!id) {
    if (run.faults.size) outcome = 'Verification failed. The service still has unavailable dependencies or a direct fault.';
    else if (run.index + 1 === run.waves.length) {
      outcome = `${run.service} passed the final service check.`;
      run.won = true;
    } else {
      run.index++;
      outcome = 'Check passed. ' + beginWave();
    }
  } else {
    const {missing} = blockedBy(id,run.down);
    if (missing.length) outcome = `${id} is blocked. Restore ${missing.join(', ')} first.`;
    else {
      if (run.minutes < 2) {
        outcome = `Time ran out during repair of ${id}.`;
      } else {
        run.faults.delete(id);
        cost = 2;
        outcome = `Repaired ${id}.`;
      }
    }
  }
  run.minutes -= cost;
  run.ended = run.won || run.minutes === 0;
  update(`−${cost} min · ${outcome}`);
}

function update(event) {
  run.down = showMap(run.order);
  entry($('log'), event, true);
  $('log').scrollTop = 0;
  $('wave').textContent = `${run.level} / Wave ${run.index + 1} of ${run.waves.length} / ${run.minutes} min left`;
  $('status').textContent = run.ended ? (run.won ? 'Service verified' : 'Recovery incomplete') :
    run.down.size ? `${run.service} ${run.down.has(run.service)?'offline':'available with faults'} · ${run.down.size} affected` : `Verify ${run.service}`;
  $('message').textContent = run.ended ? event : !run.down.size ? 'All dependencies are healthy. Run the service check.' :
    run.level === 'Junior' ? `Find ${[...run.faults][0]} on the map and repair it first.` : 'Repair direct faults in dependency order, then check the service.';
  $('verify').hidden = run.ended;
  if (run.ended) debrief();
  $('status').focus();
}

function debrief() {
  $('solution').hidden = false;
  const steps = $('steps');
  steps.replaceChildren();
  const best = run.standby && run.order[0];
  if (best) entry(steps, `Choose the standby for ${best}. It fails in both waves. Your standby was ${run.standby}.`);
  run.waves.forEach((hits, index) => {
    for (const id of run.order) {
      if (!hits.includes(id) || id === best) continue;
      const needs = [...model.graph.get(id)];
      entry(steps, `Wave ${index + 1} · Repair ${id}` +
        (needs.length ? ` after confirming ${needs.join(', ')} healthy.` : ' first. It has no prerequisites.'));
    }
    entry(steps, `Wave ${index + 1} · Verify ${run.service} once the entire path is healthy.`);
  });
}

clearData();
