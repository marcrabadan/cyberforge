const labs = [['Broken Update','Architecture','Rollback and compensating controls.'],
  ['Zero Trust Migration','Architecture','Least-privilege continuity and architecture choices.'],
  ['Black Horizon','SOC','Investigate an endpoint alert and restore checkout safely.'],
  ['Ghost Process','SOC','Investigate suspicious activity and choose defensive actions.'],
  ['The Human Factor','SOC','Review social engineering and response decisions.'],
  ['Critical Grid','Sector','Electric utility continuity and restoration authorization.'],
  ['Care Continuity','Sector','Healthcare record integrity and continuity of care.'],
  ['Sovereign Shield','Sector','Fictional public-service coordination.'],
  ['Broken Settlement','Sector','Financial ledger integrity and reconciliation.'],
  ['DNS Eclipse','Architecture','Practice continuity during a DNS disruption.']];
const byId = id => document.getElementById(id);
const navigation = document.querySelectorAll('button.nav');
if (location.pathname.startsWith('/static/training/')) {
  const brand = document.querySelector('.brand');
  brand.href = '#assessment';
  brand.setAttribute('aria-label', 'CyberForge training');
}
byId('open-infra').onclick = () => show('infra');
byId('fail').onclick = toggleFailure;
document.querySelectorAll('.filter').forEach(button => {
  button.onclick = () => filterLabs(button.dataset.category, button);
});

function renderView() {
  const route = location.hash.slice(1);
  const scenario = scenarios.find(item => item.id === route);
  const view = scenario ? 'incident' :
    [...navigation].find(button => button.dataset.view === route)?.dataset.view ?? 'assessment';
  if (view === 'assessment') assessment(route);
  if (view === 'incident') practice.select(scenario);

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
  location.hash = view === 'incident' ? practice.currentId() : view;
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
        ${practice.link(name)}
      </div>`).join('');
}
filterLabs('All', document.querySelector('.filter'));
