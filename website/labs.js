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

function catalog() {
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
    el('cases').append(link);
  }
}
el('role').onchange = el('difficulty').onchange = catalog;
el('reset-filter').onclick = () => {
  el('role').value = el('difficulty').value = '';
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
  const command = raw.trim().toLowerCase().replace(/\s+/g, ' ');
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

function start(id) {
  const lab = operations[id]();
  active = {lab, id, minutes:0, seen:new Set(), events:lab.logs.slice(), history:[]};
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
  const safety = history.some(item => item.label !== 'Verify recovery' && !Object.hasOwn(lab.reads, item.label))
    ? Math.max(0, 20 - history.reduce((sum, item) => sum + item.penalty, 0)) : 0;
  const recovery = verified ? 50 : 0;
  const score = investigation + recovery + safety;
  const notes = el('notes').value.trim();
  report = {scenario:lab.title, level:lab.level, role:lab.role, status, reason, minutes, score, investigation,
    safety, recovery, notes, history, finalState:lab.stats(), events:active.events, solution:lab.solution, simulated:true};
  el('work').hidden = el('give-up').hidden = true;
  el('review').hidden = false;
  el('verdict').textContent = status + ' · ' + score + '/100';
  el('reason').textContent = reason;
  const missing = Object.keys(lab.reads).filter(key => !seen.has(key));
  el('grade').textContent = 'Investigation ' + investigation + '/30 · Safe changes ' + safety +
    '/20 · Recovery ' + recovery + '/50. ' + (missing.length ? 'Try these next time — ' + missing.join(', ') : 'All diagnostic sources reviewed.');
  el('comparison').textContent = previous.has(id) ? 'Previous attempt in this page · ' + previous.get(id) : '';
  previous.set(id, status + ' · ' + score + '/100');
  el('solution').replaceChildren(...lab.solution.map(line => tag('li',line)));
  el('handover').textContent = notes ? 'Handover · ' + notes : 'No handover notes recorded.';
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
el('print').onclick = () => window.print();
el('download').onclick = () => {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], {type:'application/json'}));
  link.download = 'cyberforge-' + active.id + '.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};

// Local reader is independent of every lab. Raw input is never sent to the journal.
let generation = 0, lines = [];
function clearFile() {
  generation++;
  lines = [];
  el('local-file').value = el('local-query').value = '';
  el('local-count').textContent = el('local-results').textContent = '';
  el('local-results').hidden = true;
}
function filterFile() {
  const query = el('local-query').value.toLowerCase();
  const matches = lines.filter(line => line.toLowerCase().includes(query));
  el('local-count').textContent = matches.length + ' matching lines · first 200 shown';
  el('local-results').hidden = !matches.length;
  el('local-results').textContent = matches.slice(0,200).join('\n');
}
el('clear-log').onclick = clearFile;
el('local-query').oninput = filterFile;
el('local-file').onchange = async () => {
  const file = el('local-file').files[0];
  clearFile();
  if (!file) return;
  const ticket = generation;
  try {
    if (file.size > 262144 || !/\.(txt|log)$/i.test(file.name)) throw Error();
    const text = new TextDecoder('utf-8', {fatal:true}).decode(await file.arrayBuffer());
    if (ticket !== generation) return;
    if (!text.trim() || text.includes('\0')) throw Error();
    lines = text.split(/\r?\n/).map(line =>
      /password|passwd|secret|authorization|bearer|token|api[_-]?key|private key|cookie/i.test(line)
        ? '[Sensitive line hidden]' : line);
    filterFile();
  } catch {
    if (ticket === generation) el('local-count').textContent = 'Choose a non-empty UTF-8 .log or .txt file up to 256 KiB.';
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
  clearFile();
  previous.clear();
  el('notes').value = el('command').value = el('query').value = '';
  el('handover').replaceChildren();
  active = report = null;
});
window.addEventListener('pageshow', event => { if (event.persisted) route(); });
route();
