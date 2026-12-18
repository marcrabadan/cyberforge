const menu = document.getElementById('menu');
const links = document.getElementById('links');

function expand(open) {
  menu.setAttribute('aria-expanded', String(open));
}

menu.hidden = false;
menu.addEventListener('click', () => expand(menu.getAttribute('aria-expanded') !== 'true'));
links.addEventListener('click', () => expand(false));
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') {
    expand(false);
    menu.focus();
  }
});

const toggle = document.getElementById('toggle');
const model = document.querySelector('.model');
toggle.hidden = false;
toggle.addEventListener('click', () => {
  const failed = model.dataset.failed !== 'true';
  model.dataset.failed = String(failed);
  model.querySelector('output').textContent = failed
    ? 'Orders DB failed · 3 affected'
    : 'Baseline · 4 available';
  toggle.textContent = failed ? 'Restore database' : 'Simulate failure';
});

// Counts are reviewed and shared manually. There is no remote tracking pixel.
const countKey = 'cyberforge.counts.v1';
const consent = document.getElementById('count-actions');
const totals = document.getElementById('totals');
const exportCounts = document.getElementById('export-counts');
const allowed = ['landing_view', 'lab_started', 'lab_completed', 'lab_abandoned',
  'hint_requested', 'lab_replayed', 'next_lab_started', 'report_exported',
  'github_clicked', 'updates_clicked', 'team_demo_clicked', 'feedback_clicked'];
function refreshCounts(event) {
  try {
    const saved = JSON.parse(localStorage.getItem(countKey));
    consent.checked = !!saved;
    exportCounts.hidden = !saved;
    if (!saved) {
      totals.textContent = '';
      return;
    }
    const counts = {};
    for (const name of allowed) {
      counts[name] = Number.isSafeInteger(saved[name]) && saved[name] > 0 ? saved[name] : 0;
    }
    if (allowed.includes(event)) counts[event]++;
    localStorage.setItem(countKey, JSON.stringify(counts));
    totals.textContent = JSON.stringify(counts, null, 2);
  } catch {
    consent.checked = false;
    exportCounts.hidden = true;
    totals.textContent = 'Check browser storage settings.';
  }
}
consent.onchange = () => {
  try {
    if (consent.checked) localStorage.setItem(countKey, '{}');
    else localStorage.removeItem(countKey);
    refreshCounts('landing_view');
  } catch {
    consent.checked = false;
    totals.textContent = 'Storage unavailable. Check browser settings.';
  }
};
exportCounts.onclick = () => {
  const link = document.createElement('a');
  link.href = 'data:application/json;charset=utf-8,' + encodeURIComponent(totals.textContent);
  link.download = 'cyberforge-counts.json';
  link.click();
};
document.addEventListener('click', event => {
  const link = event.target.closest('a');
  if (link?.hostname !== 'github.com') return;
  refreshCounts(link.hasAttribute('data-demo') ? 'team_demo_clicked' :
    link.id === 'watch' ? 'updates_clicked' : link.pathname.endsWith('/issues/new') ? 'feedback_clicked' : 'github_clicked');
});
window.addEventListener('pageshow', () => refreshCounts('landing_view'));
window.addEventListener('storage', event => { if (event.key === countKey) refreshCounts(); });
document.querySelector('a[href="#home"]').addEventListener('click', () => refreshCounts());
for (const id of ['privacy', 'metrics']) {
  if (location.hash === '#' + id) document.getElementById(id).open = true;
}
