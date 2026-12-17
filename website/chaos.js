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
  const graph = new Map();
  let skipped = 0;
  lines.forEach((line, i) => {
    const row = fields(line);
    const [source, target, type = 'depends_on', group] = row;
    const invalid = reason => { throw Error(`Row ${i + 2} · ${reason}`); };
    if (row.length !== header.length) invalid('Column count differs from the header.');
    if (![source, target].every(id => /^[A-Za-z0-9][A-Za-z0-9_.-]{0,47}$/.test(id))) invalid('Invalid asset ID.');
    if (group) invalid('Dependency groups require the full app.');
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
  });
  if (!graph.size) throw Error('No required dependencies found. Include at least one source and target.');
  const services = [...graph.keys()].filter(id => graph.get(id).size);
  const orders = new Map(services.map(id => [id, dependencyOrder(graph, id)]));
  services.sort((a, b) => orders.get(b).length - orders.get(a).length);
  return {graph, services, orders, skipped};
}

let model, run, generation = 0;
const practiceFaults = new Set();

function clearData() {
  generation++;
  practiceFaults.clear();
  $('preview-status').textContent = '';
  model = run = undefined;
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

function loadModel(text) {
  model = parseCSV(text);
  $('summary').textContent = `${model.graph.size} assets · ${model.services.length} services · ${model.skipped} informational links skipped`;
  $('service').replaceChildren(...model.services.map(id => new Option(id, id)));
  $('clear').hidden = $('options').disabled = false;
  configure();
  $('service').focus();
}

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
    if (file.size > 65536) throw Error('Use a CSV of 64 KiB or less.');
    let text;
    try {
      text = new TextDecoder('utf-8', {fatal: true}).decode(await file.arrayBuffer());
    } catch {
      throw Error('Could not read the file. Choose a UTF-8 CSV.');
    }
    if (ticket === generation) loadModel(text);
  } catch (error) {
    if (ticket === generation) $('error').textContent = error.message;
  }
};

function configure() {
  practiceFaults.clear();
  run = undefined;
  $('setup').hidden = false;
  $('mission').hidden = $('solution').hidden = true;
  $('map').hidden = false;
  const order = model.orders.get($('service').value);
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
    const fault = faults.has(id);
    const blocked = needs.some(dep => down.has(dep));
    if (fault || blocked) down.add(id);
    const row = document.createElement('div');
    row.className = 'node';
    const name = document.createElement('div');
    name.textContent = id;
    const detail = document.createElement('small');
    detail.textContent = needs.length ? 'Requires → ' + needs.join(', ') : 'No prerequisites';
    name.append(detail);
    const state = document.createElement('span');
    state.className = fault ? 'fault' : blocked ? 'blocked' : 'ok';
    state.textContent = fault ? (blocked ? 'Fault + blocked' : 'Fault') : blocked ? 'Blocked' : 'Healthy';
    row.append(name, state);
    if (!run || (!run.ended && (fault || blocked))) {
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
    if (id === focusId) row.querySelector('button').focus({preventScroll: true});
  }
  if (!run) {
    $('restore').disabled = !faults.size;
    $('preview-status').textContent = `${faults.size} direct fault${faults.size === 1 ? '' : 's'} · ${down.size - faults.size} blocked`;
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
    const missing = [...model.graph.get(id)].filter(dep => run.down.has(dep));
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
    run.down.size ? `${run.service} offline · ${run.down.size} affected` : `Verify ${run.service}`;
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
