const labs = [['Broken Update','Architecture','Rollback and compensating controls.'],
  ['Zero Trust Migration','Architecture','Least-privilege continuity and architecture choices.'],
  ['Ghost Process','SOC','Investigate suspicious activity and choose defensive actions.'],
  ['The Human Factor','SOC','Review social engineering and response decisions.'],
  ['Critical Grid','Sector','Electric utility continuity and restoration authorization.'],
  ['Care Continuity','Sector','Healthcare record integrity and continuity of care.'],
  ['Sovereign Shield','Sector','Fictional public-service coordination.'],
  ['Broken Settlement','Sector','Financial ledger integrity and reconciliation.'],
  ['DNS Eclipse','Architecture','Practice continuity during a DNS disruption.']];
const byId = id => document.getElementById(id);
const navigation = document.querySelectorAll('.nav');

function renderView() {
  const view = [...navigation].find(button => button.dataset.view === location.hash.slice(1))
    ?.dataset.view ?? 'infra';
  for (const section of document.querySelectorAll('.view')) {
    section.classList.toggle('active', section.id === view);
  }
  for (const button of navigation) {
    const current = button.dataset.view === view;
    button.classList.toggle('active', current);
    button.setAttribute('aria-pressed', String(current));
  }
  window.scrollTo({top: 0, behavior: 'instant'});
}

function show(view) {
  location.hash = view;
}

navigation.forEach(button => button.onclick = () => show(button.dataset.view));
window.addEventListener('hashchange', renderView);
renderView();

let active = true;
function toggleFailure() {
  active = !active;
  byId('failed').textContent = active ? '1' : '0';
  byId('affected').textContent = active ? '3' : '0';
  byId('simstatus').textContent = active ? 'SIMULATION ACTIVE' : 'BASELINE VIEW';
  byId('fail').textContent = active ? 'Reset simulation' : 'Simulate database failure';
  for (const status of byId('impactlist').querySelectorAll('span')) {
    status.textContent = active ? 'Affected' : 'Available';
    status.className = active ? 'warn' : 'good';
  }
  for (const node of document.querySelectorAll('#infra .impact, #dbnode')) {
    const db = node.id === 'dbnode';
    const box = node.querySelector('rect');
    const status = node.querySelector('text:last-child');
    box.setAttribute('fill', active ? (db ? '#44282e' : '#443324') : '#143838');
    box.setAttribute('stroke', active ? (db ? '#ff8b89' : '#e6a14e') : '#45cbb9');
    status.setAttribute('fill', active ? (db ? '#ff8b89' : '#ffc479') : '#8abdb8');
    status.textContent = active ? (db ? 'FAILED' : 'DEPENDENT') : 'AVAILABLE';
  }
}

const initialIncident = byId('incident').cloneNode(true);
const actions = new Set();

byId('incident').addEventListener('click', event => {
  if (event.target.id !== 'replay') return;
  actions.clear();
  byId('incident').replaceChildren(...initialIncident.cloneNode(true).children);
  byId('running').textContent = '1';
  document.querySelector('#incident .action').focus();
});
function decide(action) {
  let message;
  if (actions.has('recover')) return;
  if (action === 'evidence') {
    byId('evidence').textContent = 'Preserved';
    message = 'Evidence preservation recorded.';
  } else if (action === 'contain') {
    byId('contain').textContent = 'Contained';
    byId('exposure').textContent = 'Reduced';
    message = 'Containment reduces simulated exposure.';
  } else if (action === 'verify' && actions.has('evidence') && actions.has('contain')) {
    byId('recovery').textContent = 'Verified';
    message = 'Recovery prerequisites verified.';
  } else if (action === 'recover' && actions.has('verify')) {
    byId('recovery').textContent = 'Restored';
    byId('exercise-status').textContent = 'SIMULATION COMPLETE';
    byId('running').textContent = '0';
    byId('replay').hidden = false;
    message = 'Illustrative service recovery recorded.';
    document.querySelectorAll('#incident .action').forEach(button => button.disabled = true);
  }
  if (message) actions.add(action);
  else message = action === 'verify'
    ? 'Preserve evidence and contain before verification.'
    : 'Recovery blocked. Verify prerequisites first.';
  byId('decisionnote').textContent = message;
  const entry = document.createElement('div');
  entry.className = 'time';
  const label = document.createElement('small');
  label.textContent = 'OPERATOR DECISION';
  entry.append(label, message);
  byId('timeline').prepend(entry);
}

function filterLabs(category, button) {
  document.querySelectorAll('.filter').forEach(item => {
    item.classList.toggle('active', item === button);
    item.setAttribute('aria-pressed', String(item === button));
  });
  byId('labgrid').innerHTML = labs
    .filter(([, group]) => category === 'All' || category === group)
    .map(([name, group, description]) => `
      <div class="panel lab">
        <span class="category">${group}</span>
        <h2>${name}</h2><p>${description}</p>
        <span class="tag">Defensive scenario</span>
      </div>`).join('');
}
filterLabs('All', document.querySelector('.filter'));
