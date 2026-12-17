'use strict';
const assert = require('node:assert/strict');
const operations = require('../website/operations.js');

function exercise(caseId, actions) {
  const lab = operations[caseId]();
  const evidence = new Set(Object.keys(lab.reads));
  assert.ok(lab.verify(evidence), 'fresh session must be incomplete');
  let penalty = 0;
  const events = actions.map(key => {
    const action = lab.actions().find(([id]) => key === id);
    assert.ok(action, key);
    lab.beforeChange?.();
    const [result, loss = 0] = action[2](evidence);
    penalty += loss;
    return {result, status:lab.stats(), error:lab.verify(evidence)};
  });
  return {events, penalty, error:lab.verify(evidence), status:lab.stats()};
}

const account = exercise('account', ['unlock','bind','unlock']);
assert.match(account.events[0].result, /4740/);
assert.ok(account.events[1].error);
assert.equal(account.error, '');
assert.equal(account.penalty, 10);

const rotation = host => ['snapshot','drain','patch','restart','check','join'].map(key => key + '-web-' + host);
const patch = exercise('patch', [...rotation('b'), ...rotation('a')]);
assert.equal(patch.error, '');
assert.equal(patch.penalty, 0);
assert.ok(patch.events.every(item => item.status.Checkout === 'HTTP 200'));
assert.equal(exercise('patch', ['patch-web-a','patch-web-b']).status.Checkout, 'HTTP 503');
assert.ok(exercise('patch', [...rotation('a'), ...rotation('b'), 'restore-web-a']).error);

const network = exercise('network', ['arp','vlan','arp','dns','route','open','scope']);
assert.match(network.events[0].result, /absent/);
assert.match(network.events[5].error, /isolation/);
assert.equal(network.error, '');
assert.equal(network.penalty, 20);

for (const strategy of ['revert','hotfix']) {
  const path = ['limit',strategy,'reconcile','unlock','transaction'];
  const run = exercise('friday',path);
  assert.ok(run.events[3].error);
  assert.equal(run.error,'');
  assert.equal(run.status['Modeled lost sales'],'€320');
  assert.deepEqual(run, exercise('friday',path));
}
assert.ok(exercise('friday',['grow','revert','transaction','reconcile']).error);

const plan = [0,1,1,0,1,1,0,0,1].map(n => 'decision-' + n);
assert.equal(exercise('crisis',plan).error,'');
assert.ok(exercise('crisis',plan.slice(0,8)).error);
for (const unsafe of [0,1,3,4,7,8]) {
  const alternative = plan.slice();
  alternative[unsafe] = plan[unsafe] === 'decision-0' ? 'decision-1' : 'decision-0';
  assert.ok(exercise('crisis',alternative).error);
}
console.log('PASS · five simulation models, alternate recoveries, replay and unsafe paths');
