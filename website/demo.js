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

// Each group requires one available member. Listed in prerequisite order.
function infrastructure() {
  const links = new Map([
    ['edge-fw', []], ['orders-db', []], ['replica', []], ['analyst-pc', []],
    ['orders-api', [['edge-fw'], ['orders-db', 'replica']]],
    ['billing', [['orders-api']]], ['portal', [['billing']]],
  ]);
  const nodes = new Map([...document.querySelectorAll('#infra [data-asset]')]
    .map(button => [button.dataset.asset, button]));
  const faults = new Set(['orders-db']);
  const replica = byId('redundancy');
  const services = [...links.keys()].filter(id => links.get(id).length);
  const map = document.querySelector('.topology');

  // Draw between actual button edges so links follow the compact phone layout.
  function draw() {
    const bounds = map.getBoundingClientRect();
    if (!bounds.width) return;
    const paths = byId('paths');
    paths.replaceChildren();
    function connect(from, to, optional = false) {
      const a = nodes.get(from).getBoundingClientRect();
      const b = nodes.get(to).getBoundingClientRect();
      const x = a.left + a.width / 2 - bounds.left;
      const y = a.top + a.height / 2 - bounds.top;
      const dx = b.left + b.width / 2 - bounds.left - x;
      const dy = b.top + b.height / 2 - bounds.top - y;
      const inset = box => 0.5 / Math.max(Math.abs(dx) / box.width, Math.abs(dy) / box.height);
      const start = inset(a), end = 1 - inset(b);
      const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      path.setAttribute('d', `M${x + start*dx} ${y + start*dy} L${x + end*dx} ${y + end*dy}`);
      if (optional) path.setAttribute('stroke-dasharray', '4 5');
      paths.append(path);
    }
    for (const id of services) {
      for (const dep of links.get(id).flat()) {
        if (dep !== 'replica' || replica.checked) connect(id, dep);
      }
    }
    connect('analyst-pc', 'orders-api', true);
  }

  function render(action) {
    const blocked = new Map();
    const enabled = id => id !== 'replica' || replica.checked;
    const unavailable = id => faults.has(id) || blocked.has(id);
    byId('impactlist').replaceChildren();
    for (const [id, groups] of links) {
      const button = nodes.get(id);
      const state = document.createElement('span');
      const name = document.createElement('strong');
      const hint = document.createElement('small');
      button.replaceChildren(name, state, hint);
      if (!enabled(id)) {
        button.removeAttribute('aria-pressed');
        button.dataset.state = 'extra';
        name.textContent = '+ Replica';
        state.textContent = 'Optional';
        hint.textContent = 'Add standby';
        continue;
      }
      const missing = groups.map(group => group.filter(enabled)).filter(group => group.every(unavailable)).flat();
      const failed = faults.has(id);
      if (!failed && missing.length) blocked.set(id, missing);
      name.textContent = id;
      const status = failed ? 'Failed' : missing.length ? 'Blocked' : 'Available';
      button.dataset.state = status;
      state.textContent = status;
      hint.textContent = failed ? 'Repair' : 'Inject fault';
      button.setAttribute('aria-pressed', String(failed));
      if (groups.length) {
        const row = document.createElement('div');
        row.className = 'entry';
        const label = document.createElement('span');
        label.className = failed ? 'bad' : missing.length ? 'warn' : 'good';
        label.textContent = status;
        row.append(id, label);
        if (missing.length) {
          const note = document.createElement('small');
          note.textContent = 'Waiting for ' + missing.join(' + ');
          row.append(note);
        }
        byId('impactlist').append(row);
      }
    }
    const total = links.size - Number(!replica.checked);
    byId('asset-count').textContent = total;
    byId('failed').textContent = faults.size;
    byId('affected').textContent = blocked.size;
    byId('available').textContent = total - faults.size - blocked.size;
    byId('simstatus').textContent = unavailable('portal') ? 'Portal offline' : 'Portal available';
    byId('simstatus').className = unavailable('portal') ? 'bad' : 'good';
    byId('last-action').textContent = `${action} ${faults.size} direct fault${faults.size === 1 ? '' : 's'} · ${blocked.size} blocked.`;
    byId('fail').disabled = faults.size === 0;
    const failedCopies = Number(faults.has('orders-db')) + Number(faults.has('replica'));
    byId('replica-status').textContent = !replica.checked ? 'Try adding a standby while orders-db is down.' :
      ['Both databases available. Either can serve the API.', 'Reduced redundancy. One database remains available.',
       'Both databases failed. Repair either one to restore database access.'][failedCopies];
    draw();
  }

  replica.checked = false;
  replica.onchange = () => {
    faults.delete('replica');
    render(replica.checked ? 'Database replica added.' : 'Database replica removed.');
  };
  for (const [id, button] of nodes) {
    button.onclick = () => {
      if (id === 'replica' && !replica.checked) {
        replica.click();
        return;
      }
      const repair = faults.delete(id);
      if (!repair) faults.add(id);
      render(id + (repair ? ' fault cleared.' : ' failed.'));
    };
  }
  byId('fail').onclick = () => {
    faults.clear();
    render('All faults cleared.');
  };
  new ResizeObserver(draw).observe(map);
  render('orders-db failed.');
}
infrastructure();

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
