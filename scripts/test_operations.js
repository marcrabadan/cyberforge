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
const patch = exercise('patch', ['window', ...rotation('b'), ...rotation('a')]);
assert.equal(patch.error, '');
assert.equal(patch.penalty, 0);
assert.ok(patch.events.every(item => item.status.Checkout === 'HTTP 200'));
assert.equal(exercise('patch', ['window','snapshot-web-a','snapshot-web-b','patch-web-a','patch-web-b']).status.Checkout, 'HTTP 503');
assert.match(exercise('patch', ['snapshot-web-a','patch-web-a']).events.at(-1).result,/frozen/);

const network = exercise('network', ['arp','vlan','arp','dns','route','return','open','scope']);
assert.match(network.events[0].result, /absent/);
assert.match(network.events[6].error, /isolation/);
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

const noBackup = exercise('patch',['window','drain-web-a','patch-web-a']);
assert.match(noBackup.events.at(-1).result,/Snapshot/);
assert.match(exercise('patch',['window','snapshot-web-a','drain-web-a','patch-web-a']).status.Exposure,/Affected/);
assert.match(exercise('patch',['window',...rotation('a'), ...rotation('b'),'restore-web-a']).status.Exposure,/Affected/);
const recovery=operations.patch({incompatible:true});
const operate=key=>recovery.actions().find(a=>a[0]===key)[2](new Set(Object.keys(recovery.reads)));
for(const key of ['window',...rotation('a').slice(0,4)])operate(key);
assert.match(operate('check-web-a')[0],/incompatible/);
operate('restore-web-a');
operate('adapter');
for(const key of [...rotation('a'),...rotation('b')])operate(key);
assert.equal(recovery.verify(new Set(Object.keys(recovery.reads))),'');
const forward=['vlan','arp','route','dns','scope'];
assert.equal(exercise('network',forward).status.Checkout,'Unknown');
assert.equal(exercise('network',[...forward,'backup']).status.Checkout,'Asymmetric drop');
assert.ok(exercise('network',[...forward,'return','move']).error);
assert.ok(exercise('linux',['expand','restart']).error);
assert.ok(exercise('edge',['dns','acl','time','lease']).error);
assert.ok(exercise('oracle',['listen','capacity','identity']).error);
assert.ok(exercise('cluster',['probe','audit']).error);
const dr=['brief','reserve','fence','sync','promote','return','audit'];
const local=['brief','local','sync','audit'];
for(const actions of [dr,local]){
  const trial=exercise('continuity',actions);
  assert.equal(trial.error,'');
  assert.equal(trial.status.Writer,'A');
  assert.deepEqual(trial,exercise('continuity',actions));
}
assert.equal(exercise('continuity',['promote']).status.Writer,'A');
assert.equal(exercise('continuity',['reserve','fence','promote']).status.Writer,'None');
assert.notEqual(exercise('continuity',dr).status.Downtime,exercise('continuity',local).status.Downtime);
console.log('PASS · rollback, asymmetric routing, independent faults, fencing and failback');
const step=['prepare','install','activate','validate','rotate'];
const layers=Array(3).fill(step).flat();
const incompatible=['contain',...layers,...step.slice(0,-1)];
assert.ok(exercise('maintenance',[...incompatible,'rotate']).error);
assert.equal(exercise('maintenance',[...incompatible,'rollback','compat',...step,...step]).error,'');
const dual=['trunk','stp','bundle','neighbor','wifi','route6','nat','mtu','qos','policy'];
assert.equal(exercise('campus',dual).error,'');
assert.equal(exercise('campus',dual.filter(x=>x!=='nat')).status.IPv4,'Blocked');
assert.equal(exercise('campus',dual.filter(x=>x!=='nat')).status.IPv6,'Reachable');
const overrun=exercise('maintenance',[...Array(40).fill('contain'),'prepare']);
assert.match(overrun.error,/expired/);
assert.equal(overrun.status.Serving,'2/2');

const reroute=['grant','keys','azure','collect','test'];
assert.equal(exercise('hybrid',reroute).error,'');
assert.equal(exercise('hybrid',['grant','keys','gcp','collect','test']).error,'');
assert.equal(exercise('hybrid',['grant','keys','azure','test']).status.Delivery,'Unknown');
assert.equal(exercise('hybrid',['azure','collect','test']).status.Delivery,'60/100');
assert.equal(exercise('hybrid',['grant','keys','collect','test']).status['External check'],'Pending');
assert.match(exercise('hybrid',['test','test','test',...reroute]).error,/budget/);
