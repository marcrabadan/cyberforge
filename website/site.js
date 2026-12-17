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
