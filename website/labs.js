'use strict';
const el = id => document.getElementById(id);
function tag(name, text) {
  const item = document.createElement(name);
  item.textContent = text;
  return item;
}

if (location.pathname.startsWith('/static/training/')) el('home-link').href = 'demo.html';
const cases = Object.entries(operations).map(([id, build]) => ({id, ...build()}));
for (const name of new Set(cases.map(item => item.role))) el('role').add(new Option(name));
for (const level of new Set(cases.map(item => item.level))) el('difficulty').add(new Option(level));

// The public site and the embedded training page share the same lab bundle.
const progressKey = 'cyberforge.practice.v1';
const embedded = location.pathname.startsWith('/static/training/');
const levels = new Set(['Junior', 'Mid', 'Senior', 'Architect']);
let runs = [];
function countAction(name) {
  if (embedded) return;
  try {
    const key = 'cyberforge.counts.v1';
    const counts = JSON.parse(localStorage.getItem(key));
    if (!counts || typeof counts !== 'object') return;
    counts[name] = Number.isSafeInteger(counts[name]) ? counts[name] + 1 : 1;
    localStorage.setItem(key, JSON.stringify(counts));
  } catch { /* Optional counters never interrupt a lab. */ }
}
function leaveAttempt() {
  if (active && !report) countAction('lab_abandoned');
}
el('continue-lab').onclick = () => countAction('next_lab_started');
el('feedback').onclick = () => countAction('feedback_clicked');
el('community-actions').querySelector('a').onclick = () => countAction('github_clicked');
function validRun(r) {
  return r && Object.hasOwn(operations, r.id) && levels.has(r.level) &&
    Number.isInteger(r.score) && r.score >= 0 && r.score <= 100 && typeof r.verified === 'boolean';
}
function showProgress() {
  const wins = runs.filter(r => r.verified);
  const completed = new Set(wins.map(r => r.id));
  el('summary-count').textContent = completed.size + '/' + cases.length + ' verified';
  const badges = [];
  if (wins.length) badges.push('First recovery');
  if (wins.some(r => r.score === 100)) badges.push('Perfect run');
  if (completed.size === cases.length) badges.push('All scenarios');
  const roles = new Set(cases.filter(item => completed.has(item.id)).map(item => item.role));
  const pending = cases.filter(item => !completed.has(item.id));
  const byLevel = Array.from(levels, level => {
    const group = cases.filter(item => item.level === level);
    return level + ' ' + group.filter(item => completed.has(item.id)).length + '/' + group.length;
  });
  const practice = pending.find(item => roles.has(item.role)) || pending[0];
  el('milestones').textContent = [
    badges.join(' · ') || 'Verify recovery to earn your first badge.',
    'Original scenario levels: ' + byLevel.join(' · '),
    'Roles practiced: ' + ([...roles].join(', ') || 'none yet'),
    practice ? 'Recommended: ' + practice.title : 'All scenarios verified. Try a higher difficulty.'
  ].join('\n');
  el('attempts').replaceChildren(...runs.slice().reverse().map(r =>
    tag('li', operations[r.id]().title + ' · ' + r.level + ' · ' + r.score + '/100 · ' +
      (r.verified ? 'Verified' : 'Incomplete'))));
}
function persist() {
  try {
    if (el('remember').checked) localStorage.setItem(progressKey, JSON.stringify(runs));
    else localStorage.removeItem(progressKey);
    el('memory-status').textContent = el('remember').checked ? 'Saved on this device.' : 'Device history removed.';
  } catch {
    el('remember').checked = false;
    el('memory-status').textContent = 'Storage unavailable. Check your browser settings to remove saved data.';
  }
}
try {
  const saved = JSON.parse(localStorage.getItem(progressKey));
  if (Array.isArray(saved)) {
    runs = saved.slice(-100).filter(validRun).map(({id, level, score, verified}) => ({id, level, score, verified}));
    el('remember').checked = true;
  }
} catch { /* Storage is optional. */ }
el('remember').onchange = persist;
el('forget').onclick = () => {
  runs = [];
  previous.clear();
  el('remember').checked = false;
  persist();
  catalog();
};
function recommend(id) {
  const others = cases.filter(item => item.id !== id);
  const next = others.find(item => !runs.some(r => r.id === item.id && r.verified)) || others[0];
  el('continue-lab').href = '#' + next.id;
  el('continue-lab').textContent = 'Next → ' + next.title;
}
function resultActions(id, verified, score, level, hints) {
  countAction(verified ? 'lab_completed' : 'lab_abandoned');
  runs.push({id, verified, score, level});
  runs = runs.slice(-100);
  if (el('remember').checked) persist();
  recommend(id);
  el('community-actions').hidden = embedded;
  el('sharing').hidden = !verified;
  el('share-status').textContent = '';
  const title = operations[id]().title;
  el('feedback').href = 'https://github.com/marcrabadan/cyberforge/issues/new?title=' +
    encodeURIComponent('Lab feedback — ' + title);
  const url = 'https://marcrabadan.github.io/cyberforge/labs.html#' + id;
  const text = 'CyberForge · ' + title + ' · ' + level + ' · ' + score + '/100 · ' + hints + ' hints';
  el('share').onclick = async () => {
    try {
      if (navigator.share) await navigator.share({title:'CyberForge', text, url});
      else {
        await navigator.clipboard.writeText(text + ' ' + url);
        el('share-status').textContent = 'Copied. Paste into LinkedIn or send to a teammate.';
      }
    } catch (error) {
      if (error.name !== 'AbortError') el('share-status').textContent = text + ' ' + url;
    }
  };
  el('card').onclick = () => {
    const canvas = document.createElement('canvas');
    canvas.width = 1200;
    canvas.height = 630;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#050a14';
    ctx.fillRect(0,0,1200,630);
    function line(value, y, size, color = '#41e7ff') {
      ctx.font = 'bold ' + size + 'px Arial';
      ctx.fillStyle = color;
      ctx.fillText(value, 70, y, 1060);
    }
    line('CYBERFORGE   /   VERIFIED SIMULATION', 95, 32);
    line(title, 205, 62, '#fff');
    line(score + '/100', 375, 140);
    line(level + '   ·   Hints used: ' + hints, 465, 40, '#fff');
    line(url, 565, 28);
    const link = document.createElement('a');
    link.download = 'cyberforge-' + id + '.png';
    link.href = canvas.toDataURL();
    link.click();
  };
}

function catalog() {
  showProgress();
  const matches = cases.filter(item => (!el('role').value || item.role === el('role').value) &&
    (!el('difficulty').value || item.level === el('difficulty').value));
  el('cases').replaceChildren();
  if (!matches.length) el('cases').append(tag('p', 'No lab matches both filters. Choose Show all to reset.'));
  for (const item of matches) {
    const link = document.createElement('a');
    link.href = '#' + item.id;
    link.className = 'pane';
    link.append(tag('small', item.level + ' / ' + item.duration), tag('h2', item.title),
      tag('b', item.role), tag('p', item.objective), tag('strong', 'Start challenge →'));
    const best = runs.filter(r => r.id === item.id && r.verified).sort((a,b) => b.score - a.score)[0];
    if (best) link.append(tag('small', 'Best verified · ' + best.score + '/100 · ' + best.level));
    el('cases').append(link);
  }
}
el('role').onchange = el('difficulty').onchange = catalog;
el('reset-filter').onclick = () => {
  el('role').value = el('difficulty').value = el('variant').value = '';
  catalog();
};

let active, report;
const previous = new Map();
function logEvents() {
  const query = el('query').value.toLowerCase();
  el('events').textContent = active.events.filter(line => line.toLowerCase().includes(query)).join('\n') || 'No matching events.';
}
el('query').oninput = logEvents;

function record(label, result, penalty = 0) {
  const {minutes, history} = active;
  history.push({minutes, label, result, penalty});
  const item = tag('li', '');
  item.append(tag('b', 'T+' + minutes + ' · ' + label), tag('div', result));
  if (penalty) item.append(tag('strong', '−' + penalty + ' safety points before the zero floor'));
  el('history').append(item);
}

function diagnose(raw) {
  const command = raw.trim().replace(/\s+/g, ' ');
  const reads = active.lab.reads;
  el('command').value = '';
  if (!Object.hasOwn(reads, command)) {
    el('output').textContent = (command === 'help' ? 'Available' : 'Unsupported command. Available') +
      ' simulated commands\n' + Object.keys(reads).join('\n');
    return;
  }
  const value = reads[command];
  const text = typeof value === 'function' ? value() : value;
  el('output').textContent = '$ ' + command + '\n' + text;
  active.seen.add(command);
  record(command, text);
  for (const button of el('reads').children) {
    if (button.textContent === command) button.classList.add('read');
  }
  if (innerWidth < 800) el('output').scrollIntoView({block:'nearest'});
}
el('execute').onclick = () => diagnose(el('command').value);
el('command').onkeydown = event => {
  if (event.key === 'Enter') diagnose(event.target.value);
};

function updateStats() {
  el('stats').replaceChildren();
  for (const [label, value] of Object.entries({'Simulated time':active.minutes + ' min', ...active.lab.stats()})) {
    const stat = tag('div', '');
    stat.append(tag('small', label), tag('strong', value));
    el('stats').append(stat);
  }
}

function controls(focusKey) {
  const {lab} = active;
  const actions = lab.actions();
  el('prompt').textContent = lab.prompt?.() || 'Operator controls';
  el('choices').replaceChildren();
  for (const [key, label, change] of actions) {
    const button = tag('button', label);
    button.className = 'tool';
    button.dataset.action = key;
    button.onclick = () => {
      lab.beforeChange?.();
      const [result, penalty = 0, cost = 1, next] = change(active.seen);
      active.minutes += cost;
      active.events.unshift('T+' + active.minutes + ' · ' + result);
      if (next) active.events.unshift('T+' + active.minutes + ' · ' + next);
      record(label, result, penalty);
      el('outcome').textContent = result;
      el('output').textContent = 'State changed. Run a command again for the current reading.';
      logEvents();
      updateStats();
      controls(key);
      el('action-result').textContent = result;
      el('action-result').scrollIntoView({block:'nearest'});
    };
    el('choices').append(button);
  }
  if (focusKey) {
    const target = el('choices').querySelector('[data-action="' + focusKey + '"]') || el('verify');
    target.focus({preventScroll: true});
  }
}

// Each challenge adds observable requirements to the same underlying model.
function variant(id, level) {
  const high = ['Senior','Architect'].includes(level);
  const lab = operations[id]({incompatible:high});
  if (!level) return lab;
  const verify = lab.verify;
  const actions = lab.actions;
  const describe = lab.stats;
  let signal = true, confirmed = false, brief = false, changes = 0;
  lab.level = level;
  lab.objective += ' ' + {
    Junior:'Guided practice. Use the evidence hints when you need them.',
    Mid:'Review every diagnostic source before closing.',
    Senior:'A telemetry gap will open during recovery. Obtain an independent reading after your last change.',
    Architect:'Manage telemetry loss. Validate the final state independently, then brief the service owner before closing.'
  }[level];
  if (high && id === 'patch') {
    lab.logs.unshift('09:02 Staging discrepancy · invoice adapter differs from production. Validate compatibility before rollout.');
    lab.solution.splice(2,0,'Update the incompatible invoice adapter on the baseline. Roll back any failed pilot first.');
  }
  if (high) {
    lab.stats = () => ({...describe(), 'Telemetry':signal?'Normal':confirmed?'Independently checked':'Unknown',
      ...(level==='Architect'?{Handover:brief?'Delivered':'Pending'}:{})});
    lab.reads['check independently'] = () => {
      confirmed = !signal;
      return 'External observation · ' + Object.entries(describe()).map(([k,v])=>k+' '+v).join(' · ');
    };
    lab.actions = () => {
      const current = actions().map(([key,label,apply])=>[key,label,seen=>{
        changes++;
        confirmed = brief = false;
        const result = apply(seen);
        if (changes===1) {
          signal = false;
          result[0] += ' Collector unavailable. Health is unknown without an independent check.';
        }
        return result;
      }]);
      if (level==='Architect') current.push(['brief-owner','Send verified state and residual risks to service owner',seen=>{
        if (!confirmed || verify(seen)) return ['Handover deferred. Verify the service and independent signal first.',5,0];
        brief=true;
        return ['Service owner received the current checks and outstanding risks.',0,0];
      }]);
      return current;
    };
    lab.solution.push('Run check independently after the final change. Telemetry loss cannot confirm recovery.');
    if (level==='Architect') lab.solution.push('Brief the service owner after recovery and verification.');
  }
  lab.verify = seen => verify(seen) || (level!=='Junior' && seen.size<Object.keys(lab.reads).length ?
    'Review the remaining diagnostic sources.' : high && !confirmed ? 'Refresh the independent reading.' :
    level==='Architect' && !brief ? 'Brief the service owner.' : '');
  return lab;
}

function requestHint() {
  countAction('hint_requested');
  const {lab,seen} = active;
  const missing = Object.keys(lab.reads).find(key=>!seen.has(key));
  const unanswered = missing && active.hints.at(-1)?.command!==missing;
  const advice = unanswered ? 'Which hypothesis can you test with “' + missing + '”? Compare it with the event history.' :
    lab.solution[Math.min(active.tip++,lab.solution.length-1)];
  active.hints.push({minutes:active.minutes,command:missing,advice});
  el('advice').textContent=advice;
  record('Requested hint',advice);
}

el('hint').onclick = requestHint;
function start(id) {
  leaveAttempt();
  if (active?.id === id || runs.some(run => run.id === id)) countAction('lab_replayed');
  countAction('lab_started');
  const lab = variant(id,el('variant').value);
  el('advice').textContent = '';
  active = {lab, id, minutes:0, seen:new Set(), events:lab.logs.slice(), history:[], hints:[], tip:0};
  report = null;
  el('session').dataset.case = id;
  el('badge').textContent = [lab.level, lab.role, lab.duration].join(' / ');
  el('case-title').textContent = lab.title;
  el('objective').textContent = lab.objective;
  el('work').hidden = el('give-up').hidden = false;
  el('review').hidden = true;
  el('query').value = el('command').value = el('notes').value = '';
  el('output').textContent = 'Ready. Type help to see available commands.';
  el('action-result').textContent = '';
  el('outcome').textContent = 'Read the evidence, then choose an action.';
  for (const key of ['history','reads','solution','handover']) el(key).replaceChildren();
  for (const command of Object.keys(lab.reads)) {
    const button = tag('button', command);
    button.className = 'tool';
    button.onclick = () => diagnose(command);
    el('reads').append(button);
  }
  logEvents();
  updateStats();
  controls();
  el('case-title').focus({preventScroll:true});
  window.scrollTo({top:0, behavior:'instant'});
}

function finish(verified) {
  const {lab, id, seen, history, minutes} = active;
  const status = verified ? 'Verified' : 'Incomplete';
  const reason = verified ? lab.success : 'You ended this run without verifying recovery. The solution is now open.';
  const investigation = Math.round(30 * seen.size / Object.keys(lab.reads).length);
  const safety = history.some(item => item.label !== 'Requested hint' && item.label !== 'Verify recovery' && !Object.hasOwn(lab.reads, item.label))
    ? Math.max(0, 20 - history.reduce((sum, item) => sum + item.penalty, 0)) : 0;
  const recovery = verified ? 50 : 0;
  const score = investigation + recovery + safety;
  const notes = el('notes').value.trim();
  report = {scenario:lab.title, level:lab.level, role:lab.role, status, reason, minutes, score, investigation,
    safety, recovery, notes, history, hints:active.hints, variant:el("variant").value || "original", finalState:lab.stats(), events:active.events, evidence:lab.evidence?.(), solution:lab.solution, simulated:true};
  el('work').hidden = el('give-up').hidden = true;
  el('review').hidden = false;
  el('verdict').textContent = status + ' · ' + score + '/100';
  el('reason').textContent = reason;
  const missing = Object.keys(lab.reads).filter(key => !seen.has(key));
  el('grade').textContent = 'Investigation ' + investigation + '/30 · Safe changes ' + safety +
    '/20 · Recovery ' + recovery + '/50. ' + (missing.length ? 'Try these next time — ' + missing.join(', ') : 'All diagnostic sources reviewed.');
  const key=id+'-'+report.variant;
  const prior=previous.get(key);
  const actions=history.map(x=>x.label);
  const shared=prior && actions.findIndex((a,i)=>prior.actions[i]!==a);
  el('comparison').textContent = (prior ? 'Previous attempt · '+prior.status+' · '+prior.score+'/100 · '+
    (shared<0 && actions.length===prior.actions.length ? 'Same action sequence.' :
      'First difference at step '+(1+(shared<0 ? actions.length : shared))+'. ') : '')+
    ' Hints requested · '+active.hints.length+'. Practice hints do not change the score.';
  if (prior?.evidence && report.evidence) {
    const downtime=e=>e.intervals.reduce((s,x)=>s+x.end-x.start,0);
    el('comparison').textContent += ' Prior '+prior.evidence.decision+' plan · '+downtime(prior.evidence)+' min down, €'+prior.evidence.modeledCost+
      ' at risk. Current '+report.evidence.decision+' plan · '+downtime(report.evidence)+' min down, €'+report.evidence.modeledCost+' at risk.';
  }
  previous.set(key,{actions,status,score,evidence:report.evidence});
  el('solution').replaceChildren(...lab.solution.map(line => tag('li',line)));
  el('handover').textContent = notes ? 'Handover · ' + notes : 'No handover notes recorded.';
  resultActions(id, verified, score, lab.level, active.hints.length);
  el('verdict').focus();
}
el('verify').onclick = () => {
  const problem = active.lab.verify(active.seen);
  record('Verify recovery', problem || active.lab.success);
  if (problem) el('outcome').textContent = problem;
  else finish(true);
};
el('give-up').onclick = () => finish(false);
el('restart').onclick = el('retry').onclick = () => start(active.id);
el('print').onclick = () => { countAction('report_exported'); window.print(); };
el('download').onclick = () => {
  countAction('report_exported');
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], {type:'application/json'}));
  link.download = 'cyberforge-' + active.id + '.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};

// Files, notes and evidence stay separate from the scenario journal.
let generation = 0, lines = [];
const marked = new Set();
function clearFile() {
  generation++;
  lines = [];
  marked.clear();
  for (const id of ['local-file','local-syntax','local-query','local-from','local-to','local-group','local-hypothesis','local-next','local-line'])
    el(id).value = '';
  for (const id of ['local-count','local-results','local-evidence','local-chart','local-debrief']) el(id).replaceChildren();
  el('query-example').textContent = 'Search sanitized rows. Choose a syntax for a simulated query.';
  el('local-results').hidden = el('local-tools').hidden = true;
}

function sanitize(text) {
  if (/password|passwd|secret|authorization|bearer|token|api[_-]?key|private key|cookie|credential|%[a-f0-9]{2}|[a-z0-9+/_-]{32}/i.test(text))
    return '[Sensitive line hidden]';
  return text.replace(/[\w.+-]{1,128}@[\w.-]+/g,'[email]').replace(/\b(?:\d{1,3}\.){3}\d{1,3}\b/g,'[address]');
}

function decodeLogs(text, ext) {
  if(ext==='evtx')return normalizeEntries(localFormats.evtx(text));
  if (!text.trim() || text.includes('\0')) throw Error();
  const raw = text.trimEnd().split(/\r?\n/);
  if (raw.length>5000) throw Error();
  let entries;
  if (ext==='json') {
    const data=JSON.parse(text);
    entries=Array.isArray(data)?data:[data];
  } else if (ext==='jsonl') entries=raw.map(line=>JSON.parse(line));
  else if (ext==='csv') {
    if (raw.shift().trim()!=='timestamp,source,message') throw Error();
    entries=raw.map(line=>{
      const match=line.match(/^([^,]*),([^,]*),(.+)$/);
      if(!match)throw Error();
      return {timestamp:match[1],source:match[2],message:match[3]};
    });
  } else {
    let block=false, continuation=false;
    entries=raw.map(line=>{
      if (/-----BEGIN .*PRIVATE KEY-----/.test(line)) block=true;
      const hidden=block || (continuation && (/^\s/.test(line) || continuation==='next'));
      if (/-----END .*PRIVATE KEY-----/.test(line)) block=false;
      continuation=/(?:password|secret|token|credential)\s*[:=]\s*[|>]?\s*$/i.test(line)?'next':hidden;
      const parts=line.match(/^(?:<\d{1,3}>1 )?(\d{4}-\d\d-\d\dT[^ ]+) (\S+) (.+)$/);
      if(hidden || sanitize(line)==='[Sensitive line hidden]')return {message:'[Sensitive line hidden]'};
      return parts?{timestamp:parts[1],source:parts[2],message:parts[3]}:{message:line};
    });
  }
  return normalizeEntries(entries);
}

function normalizeEntries(entries) {
  if(!entries.length||entries.length>5000) throw Error();
  const seen=new Set();
  return entries.map((item,i)=>{
    let eventId;
    if (Number.isInteger(item?.Id)&&item.Id>=0&&item.Id<=65535&&typeof item.TimeCreated==='string'){
      eventId=String(item.Id);
      const provider=typeof item.ProviderName==='string'?item.ProviderName:'Windows';
      item={source:provider,timestamp:item.TimeCreated,message:'Event ID '+item.Id+' · '+(typeof item.Message==='string'?item.Message:'')};
    }
    if (!item || typeof item.message!=='string') throw Error();
    const source=typeof item.source==='string'?sanitize(item.source).slice(0,80):'unknown';
    const stamp=typeof item.timestamp==='string'?item.timestamp:'';
    const at=/^\d{4}-\d\d-\d\dT.*(?:Z|[+-]\d\d:\d\d)$/.test(stamp)?Date.parse(stamp):NaN;
    const time=Number.isFinite(at)?new Date(at).toISOString():'unknown';
    const message=sanitize(item.message).replace(/[\u0000-\u001f]/g,' ');
    const key=JSON.stringify([stamp,item.source,item.message]);
    const duplicate=seen.has(key);
    seen.add(key);
    return {id:i+1,source,message,eventId,binary:source==='EVTX',at,minute:time.slice(0,16),duplicate,
      label:'#'+(i+1)+' · '+time+' · '+source+' · '+message+(duplicate?' [duplicate]':'')};
  }).sort((a,b)=>(Number.isNaN(a.at)?Infinity:a.at)-(Number.isNaN(b.at)?Infinity:b.at)||a.id-b.id);
}

// Fixed, anchored grammars only. Captured values are data, never regular expressions or commands.
const filters = new Map([
  ['grep', ["grep -F 'offline'", /^grep -F '([^']+)'$/, text=>row=>row.message.includes(text)]],
  ['awk', ["awk '$1 == \"db\"'", /^awk '\$1 == "([^"]+)"'$/]],
  ['journalctl', ['journalctl -u db', /^journalctl -u ([\w.@-]+)$/]],
  ['Get-WinEvent', ['Get-WinEvent -FilterHashtable @{Id=4625}', /^Get-WinEvent -FilterHashtable @\{Id=(\d{1,5})\}$/,
    value=>row=>!row.binary&&(row.eventId!==undefined?row.eventId===value:row.message.split(/\D+/).includes(value))]],
  ['SQL', ["SELECT * FROM events WHERE source = 'db'", /^SELECT \* FROM events WHERE source = '([^']+)'$/]],
  ['LogQL', ['{source="db"} |= "offline"', /^\{source="([^"]+)"\} \|= "([^"]+)"$/,
    (source,text)=>row=>row.source===source && row.message.includes(text)]],
  ['Kusto', ['events | where source == "db"', /^events \| where source == "([^"]+)"$/]],
  ['Kibana', ['source: "db"', /^source: "([^"]+)"$/]],
  ['SPL', ['search source="db"', /^search source="([^"]+)"$/]],
  ['Anchored text', ['^offline$', /^\^([a-zA-Z0-9 ._-]+)\$$/, text=>row=>row.message===text]]
]);
el('local-syntax').onchange=()=>{
  const syntax=filters.get(el('local-syntax').value);
  el('query-example').textContent=syntax?'Simulated syntax · '+syntax[0]:'Search sanitized rows.';
  el('local-query').value='';
  filterFile();
};
function predicate(query) {
  if (!query) return ()=>true;
  const syntax=filters.get(el('local-syntax').value);
  if (!syntax) return row=>row.label.toLowerCase().includes(query.toLowerCase());
  const [,grammar,compile=source=>row=>row.source===source]=syntax;
  const match=grammar.exec(query);
  return match && compile(...match.slice(1));
}

function filterFile() {
  const match = predicate(el('local-query').value);
  if (!match) {
    el('local-count').textContent = 'Unsupported query. Follow the example exactly.';
    el('local-chart').replaceChildren();
    el('local-results').textContent = '';
    el('local-results').hidden = true;
    return;
  }
  const from = el('local-from').value, to = el('local-to').value;
  const start = from?Date.parse(from+'Z'):-Infinity, end = to?Date.parse(to+'Z'):Infinity;
  const matches = lines.filter(line => match(line) &&
    ((!from&&!to) || (line.at>=start && line.at<end)));
  el('local-count').textContent = matches.length+' matching lines · first 200 shown · '+
    matches.filter(x=>x.duplicate).length+' duplicates · '+lines.filter(x=>Number.isNaN(x.at)).length+' unknown timestamps in file';
  el('local-results').hidden = !matches.length;
  el('local-results').textContent = matches.slice(0,200).map(x=>x.label).join('\n');
  const chart=el('local-chart'), group=el('local-group').value;
  chart.replaceChildren();
  if (group) {
    const counts=new Map();
    for(const row of matches) counts.set(row[group],(counts.get(row[group])||0)+1);
    for(const [name,count] of [...counts].slice(0,50)){
      const label=tag('label',name+' · '+count+' ');
      const meter=tag('meter','');
      meter.max=matches.length; meter.value=count;
      label.append(meter);chart.append(label);
    }
    if(counts.size>50)chart.append(tag('p','Showing the first 50 groups.'));
  }
}
function invalidateReview(){el('local-debrief').textContent='';}
el('local-next').oninput=el('local-hypothesis').oninput=invalidateReview;
el('local-review').onclick=()=>{
  const evidence=lines.filter(x=>marked.has(x.id));
  const sources=new Set(evidence.map(x=>x.source).filter(x=>x!=='unknown'&&x!=='[Sensitive line hidden]'));
  const timed=evidence.filter(x=>Number.isFinite(x.at));
  const feedback=[];
  if(!evidence.length)feedback.push('Mark the observations you want to test.');
  if(evidence.some(x=>x.duplicate))feedback.push('Check duplicate delivery before counting events.');
  if(sources.size<2)feedback.push('Corroborate the observation with a second independent source.');
  if(timed.length!==evidence.length)feedback.push('Resolve unknown timestamps before inferring event order.');
  if(!el('local-hypothesis').value.trim()||!el('local-next').value.trim())
    feedback.push('Record a hypothesis and one check that could disprove it.');
  const span=timed.length>1?' · '+((timed.at(-1).at-timed[0].at)/1000)+' s between timed observations':'';
  el('local-debrief').textContent=evidence.length+' marked · '+sources.size+' named sources'+span+'. '+
    (feedback.join(' ')||'Review clock skew and common data sources before deciding whether the events are related.')+
    ' Unverified local exercise. No incident classification or score.';
};
el('local-flag').onclick=()=>{
  invalidateReview();
  const id=el('local-line').valueAsNumber;
  if(!lines.some(x=>x.id===id)){el('local-count').textContent='Enter an existing line number.';return;}
  if(!marked.delete(id))marked.add(id);
  el('local-evidence').replaceChildren(...lines.filter(x=>marked.has(x.id)).map(x=>tag('li',x.label)));
};
el('clear-log').onclick = clearFile;
for(const id of ['local-query','local-from','local-to','local-group']) el(id).oninput = filterFile;
el('local-file').onchange = async () => {
  const file = el('local-file').files[0];
  clearFile();
  if (!file) return;
  const ticket = generation;
  try {
    const binary=/\.evtx$/i.test(file.name);
    if(binary?file.size>8388608:file.size>262144||!/\.(txt|log|jsonl?|csv)$/i.test(file.name))throw Error();
    const buffer=await file.arrayBuffer();
    const text=binary?buffer:new TextDecoder('utf-8', {fatal:true}).decode(buffer);
    if (ticket !== generation) return;
    lines=decodeLogs(text,file.name.split('.').pop().toLowerCase());
    el('local-tools').hidden=false;
    filterFile();
  } catch {
    if (ticket === generation) el('local-count').textContent = /\.evtx$/i.test(file.name)?'Unsupported or truncated EVTX. Use complete EVTX 3.x chunks up to 8 MiB and 5,000 records.':'Use valid UTF-8 logs up to 256 KiB and 5,000 lines. CSV header must be timestamp,source,message. JSON records need a message string.';
  }
};

function route() {
  clearFile();
  const id = location.hash.slice(1);
  const opened = Object.hasOwn(operations, id);
  el('catalog').hidden = opened;
  el('session').hidden = !opened;
  if (opened) start(id);
  else {
    leaveAttempt();
    active = report = null;
    el('notes').value = el('command').value = el('query').value = '';
    for (const key of ['history','handover','solution']) el(key).replaceChildren();
    catalog();
    if (id === 'reader') el('reader').scrollIntoView();
    else el('catalog-title').focus();
  }
}
window.addEventListener('hashchange', route);
window.addEventListener('pagehide', () => {
  leaveAttempt();
  clearFile();
  previous.clear();
  el('notes').value = el('command').value = el('query').value = '';
  el('handover').replaceChildren();
  active = report = null;
});
window.addEventListener('pageshow', event => { if (event.persisted) route(); });
route();
