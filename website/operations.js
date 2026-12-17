'use strict';

// Each case returns a fresh, deterministic model. All operations are local functions.
// Reads are free. Changes return [observation, safety deduction, simulated minutes].
const operations = (() => {
  function account() {
    let locked = true, current = false, retried = false;
    return {
      role: 'IT Support', level: 'Junior', title: 'The Locked Account', duration: '5 min',
      objective: 'Restore sign-in for jsmith. Identify the source before it locks the account again.',
      logs: ['08:41:02 Security 4625 · jsmith · 10.0.1.25', '08:41:07 Security 4625 · jsmith · 10.0.1.25',
        '08:41:12 Security 4625 · jsmith · 10.0.1.25', '08:41:15 Security 4740 · jsmith · Caller Computer WS-025'],
      reads: {
        'events 4625 4740': 'Windows Security · 4625 records a failed sign-in. 4740 records a lockout. Compare user, time and caller before inferring intent.',
        'inspect ws-025': 'WS-025 · 10.0.1.25 · three batch logons at five-second intervals. Interactive session idle.',
        'tasks ws-025': () => 'ReportSync · runs as jsmith · stored reference ' + (current ? 'v8' : 'v7') + ' · retries every 5 s.',
        'history jsmith': '08:35 password rotation · active reference v8. The service owner approved rebinding ReportSync.'
      },
      stats: () => ({Account: locked ? 'Locked' : 'Open', 'Task identity': current ? 'v8' : 'v7', 'Last retry': retried ? 'Locked again' : 'No new failure'}),
      actions: () => [
        ['bind', 'Bind ReportSync to the current vault reference', () => {
          current = true;
          return ['Task updated. No password was displayed or collected. Existing locks remain.'];
        }],
        ['unlock', 'Unlock jsmith', () => {
          locked = !current;
          retried = locked;
          return locked ? ['WS-025 retried · 4625 followed by 4740. The account locked again.', 10] :
            ['Unlock accepted. Verify both the user and the scheduled task.'];
        }]
      ],
      verify: seen => !current || locked ? 'Sign-in still fails. Check the caller and the next retry.' :
        !seen.has('tasks ws-025') || !seen.has('history jsmith') ? 'Sign-in works. Correlate task and rotation history to close.' : '',
      success: 'Security 4624 · jsmith signed in. ReportSync completed twice with no new 4625.',
      solution: [
        'Read 4625 and 4740 together. A failure followed by a lockout does not prove malicious activity.',
        'Match 10.0.1.25 to WS-025. The retry interval points to a batch job.',
        'Compare ReportSync v7 with the v8 rotation at 08:35. The saved reference is stale.',
        'Update the reference before unlocking jsmith. Otherwise the task retries and locks the account again.',
        'Verify successful sign-in, two scheduled runs and no new failures.'
      ]
    };
  }

  function patch() {
    const hosts = ['web-a', 'web-b'].map(name => ({name, online: true, snapshot: false, version: 1, restart: false, tested: false}));
    const serving = h => h.online && !h.restart;
    const capacity = () => hosts.filter(serving).length;
    const version = h => '4.' + h.version + (h.restart ? ' staged' : ' running');
    let outage = false;
    function change(h, op) {
      if (op === 'snapshot') {
        if (h.version !== 1) return ['Keep the original rollback point. This host has already changed.', 5];
        h.snapshot = true;
        return [h.name + ' · baseline 4.1 saved. Restore test passed in staging.'];
      }
      if (op === 'restore') {
        if (!h.snapshot) return ['Rollback blocked. No verified baseline exists.', 5];
        Object.assign(h, {online: false, version: 1, restart: false, tested: false});
        return impact(h.name + ' · restored offline to 4.1. Exposure reopened.');
      }
      if (op === 'drain') {
        h.online = false;
        return impact(h.name + ' · removed from rotation.');
      }
      if (op === 'patch') {
        if (h.version === 2) return ['Patch already present. Check runtime and health.'];
        h.version = 2;
        h.restart = true;
        h.tested = false;
        return impact(h.name + ' · 4.2 staged. Restart required.' +
          (h.online ? ' Active sessions interrupted.' : '') + (!h.snapshot ? ' No rollback point.' : ''),
          (h.online ? 10 : 0) + (!h.snapshot ? 10 : 0));
      }
      if (op === 'restart') {
        h.restart = false;
        h.tested = false;
        return impact(h.name + ' · process started on ' + version(h) + '. Health unknown.', h.online ? 5 : 0);
      }
      if (op === 'check') {
        h.tested = !h.restart && h.version === 2;
        return [h.name + (h.tested ? ' · HTTP 200, checkout passed, fixed build active.' :
          ' · security check failed. The fixed build is not running.')];
      }
      if (!h.tested) return ['Traffic gate rejected the host. A passing functional and security check is required.', 5];
      h.online = true;
      return [h.name + ' · back in rotation.'];
    }
    function impact(text, penalty = 0) {
      if (!capacity()) {
        outage = true;
        return [text + ' OUTAGE · no serving backend. HTTP 503.', penalty + 15];
      }
      return [text, penalty];
    }
    return {
      role: 'System Administrator', level: 'Mid', title: 'The Critical Security Patch', duration: '10 min',
      objective: 'Patch both application servers behind the load balancer. Keep checkout running and prove the fixed build is active.',
      logs: ['09:00 Advisory · CVE-DEMO-42 · critical · fictional exercise ID', '09:01 Load balancer · 70 requests/s · 2 targets'],
      reads: {
        'show advisory': 'Fictional CVE-DEMO-42 · ShopWeb 4.1 with the invoice module enabled is affected. Fixed in 4.2 after restart.',
        'show versions': () => hosts.map(h => h.name + ' · ShopWeb ' + version(h) + ' · invoices enabled').join('\n'),
        'check capacity': () => 'Demand 70/s · capacity ' + (capacity()*100) + '/s. Staging passed with the existing OS, invoice module and database schema.'
      },
      stats: () => Object.fromEntries([['Checkout', capacity() ? 'HTTP 200' : 'HTTP 503'], ...hosts.map(h =>
        [h.name, version(h) + (h.online ? ' · in pool' : ' · drained') + (h.snapshot ? ' · saved' : '') + (h.tested ? ' · tested' : '')])]),
      actions: () => hosts.flatMap(h => [['snapshot','Snapshot'],['drain','Drain'],['patch','Patch'],['restart','Restart'],['check','Health check'],['join','Rejoin'],['restore','Roll back']]
        .map(([op,label]) => [op + '-' + h.name, h.name + ' · ' + label, () => change(h, op)])),
      verify: seen => !seen.has('show advisory') || !seen.has('show versions') || !seen.has('check capacity') ?
        'Review the advisory, inventory and capacity evidence before closing.' : !hosts.every(h => serving(h) && h.tested && h.version === 2) ?
        'Both targets must be patched, tested and serving traffic.' : '',
      get success() { return 'Both targets verified on 4.2.' + (outage ? ' Service restored after an interruption.' : ' Checkout remained available.'); },
      solution: [
        'Compare the advisory with both running builds and the invoice module. An inventory match alone is insufficient.',
        'Check staging and capacity. One node handles 100/s, above the 70/s demand.',
        'Snapshot both hosts. Drain either host first, keeping the other available.',
        'Patch, restart and run the health check. Confirm both checkout and the active version. Roll back offline if validation fails.',
        'Rejoin the tested host before draining its peer. Repeat and verify the pool globally.'
      ]
    };
  }

  function network() {
    let vlan = 10, route = false, neighbor = false, dns = false, policy = 'drop';
    const gateway = () => vlan === 20 && neighbor;
    const path = () => gateway() && route;
    const reachable = () => path() && policy !== 'drop' && dns;
    return {
      role: 'Network Operator', level: 'Mid', title: 'The Broken VLAN', duration: '10 min',
      objective: 'Reconnect Linux workstation desk-7 to orders.example after a move. Allow only the approved HTTPS flow. Keep guest traffic isolated.',
      logs: ['10:12 Linux · desk-7 moved to SW1 port 7 · assigned VLAN 20', '10:13 Router R1 replaced · gateway MAC changed', '10:15 Client · orders.example unreachable'],
      reads: {
        'show vlan': () => 'SW1 port 7 · VLAN ' + vlan + ' · desk-7 approved VLAN 20 · guest VLAN 10.',
        'ip neigh': () => '10.20.0.1 · ' + (neighbor ? 'new gateway MAC' : 'obsolete static MAC') + (gateway() ? ' · reachable' : ' · unreachable'),
        'ip route': () => 'R1 · 10.30.0.0/24 via ' + (route ? 'app uplink' : 'retired uplink'),
        'dig orders.example': () => 'Local DNS view · ' + (dns ? '10.30.0.8' : '10.30.0.7') + ' · approved record 10.30.0.8',
        'iptables -S': () => 'Linux gateway · ' + ({drop:'HTTPS denied', scoped:'VLAN 20 → 10.30.0.8 TCP 443 allowed only', open:'all VLANs allowed'})[policy],
        'check path': () => !gateway() ? 'Gateway unreachable. Inspect VLAN and ARP.' : !route ? 'R1 has no working uplink to the application.' :
          !dns ? 'Name resolves to the retired endpoint.' : !reachable() ? 'Firewall dropped the connection.' : 'HTTPS 200. Check guest isolation.'
      },
      stats: () => ({Gateway: gateway() ? 'Reachable' : 'Offline', 'App route': path() ? 'Reachable' : 'Blocked', Checkout: reachable() ? 'HTTP 200' : 'Unreachable'}),
      actions: () => [
        ['vlan','SW1 · Assign port 7 to VLAN 20', () => { vlan = 20; return ['Port moved to the approved access VLAN.']; }],
        ['arp','ARP · Relearn the gateway MAC', () => {
          if (vlan !== 20) return ['Gateway absent on the current access VLAN.'];
          neighbor = true; return ['Replaced the obsolete mapping on desk-7.'];
        }],
        ['route','R1 · Select the app uplink', () => { route = true; return ['Route updated for 10.30.0.0/24.']; }],
        ['dns','DNS · Point orders.example at .8', () => { dns = true; return ['The local view now returns 10.30.0.8.']; }],
        ['open','Firewall · Permit every VLAN', () => { policy = 'open'; return ['Guest access is now permitted. Isolation violated.', 20]; }],
        ['scope','Firewall · Restrict HTTPS to VLAN 20 and the app', () => { policy = 'scoped'; return ['Only approved HTTPS traffic can reach the app.']; }]
      ],
      verify: () => !reachable() ? 'HTTPS unavailable. Run check path.' : policy !== 'scoped' ? 'Guest isolation failed.' : '',
      success: 'Approved client received HTTP 200. The guest test was denied.',
      solution: [
        'Check the switch assignment against the work order. Restore VLAN 20 before relearning the replacement gateway MAC.',
        'Check the route on R1 and replace the retired uplink. Confirm the application subnet is reachable.',
        'Correct the local DNS record. Inspect the Linux firewall and permit only the approved source and destination on TCP 443.',
        'Test the approved request and the guest denial. A successful request alone does not demonstrate isolation.'
      ]
    };
  }

  function friday() {
    let release = 'r42', limited = false, doubled = false, reconciled = false, diagnosis = false;
    const healthy = () => release !== 'r42';
    const load = () => healthy() ? 32 : limited ? 67 : doubled ? 96 : 90;
    let lost = 0;
    return {
      beforeChange: () => { lost += healthy() ? 0 : limited ? 40 : doubled ? 450 : 280; },
      role: 'Site Reliability Engineer', level: 'Senior', title: 'The Friday Deployment', duration: '20 min',
      objective: 'Checkout degraded after the 17:45 release. Protect acknowledged orders, restore service and support your diagnosis with a trace and a change record. Each minute of degradation puts €1,000 of sales at risk multiplied by the current error rate.',
      logs: ['17:48:02 InventoryService · 4200 ms', '17:48:05 PostgreSQL · remaining connection slots reserved',
        '17:48:08 OrderService · pool exhausted', '17:48:12 Gateway · HTTP 503', '17:48:15 Monitoring · error rate high', '17:48:20 Kubernetes · readiness failed'],
      reads: {
        'kubectl get pods': () => 'OrderService ready ' + (healthy() ? '6/6' : limited ? '5/6' : '2/6') + ' · Linux CPU 31% · memory 58%',
        'show releases': () => '17:45 r42 · inventory check moved inside order transaction. Additive migration only. r41 compatible. Active ' + release,
        'show trace': 'Trace 917 at 17:48 · transaction 4.3 s → InventoryService 4.2 s → SQL 8 ms. Connection held for entire transaction.',
        'show sql': 'Historical sample · 79 idle in transaction, 0 lock waits. Index lookup 8 ms. No pending DDL.',
        'show pool': () => 'PostgreSQL · ' + load() + '/96 slots in use · six pods × ' + (doubled ? 32 : 16) + ' pool limit.',
        'show ledger': 'Order log · 128 acknowledged · 12 pending retries with unique request IDs. Preserve the log across restarts.'
      },
      stats: () => ({Release:release, 'DB slots':load() + '/96', 'HTTP errors':healthy() ? '0.1%' : limited ? '4%' : doubled ? '45%' : '28%', Orders:reconciled ? 'Matched' : 'Unchecked', 'Modeled lost sales':'€' + lost}),
      actions: () => [
        ['limit','Limit new checkout requests', () => { limited = true; return ['Admission limited. Existing transactions can drain.']; }],
        ['grow','Double each connection pool', () => { doubled = true; return ['Aggregate limit 192 exceeds 96 slots. Retry pressure increases.', 15]; }],
        ['reset','Restore original pool limits', () => { doubled = false; return ['Each pool now uses the approved limit of 16.']; }],
        ['revert','Roll back the application to r41', () => fix('r41')],
        ['hotfix','Roll out the tested r43 hotfix', () => fix('r43')],
        ['unlock','Lift admission limits', () => { limited = false; return healthy() ? ['Full traffic restored.'] : ['Demand returned before recovery.', 10]; }],
        ['reconcile','Reconcile orders by request ID', () => {
          if (!healthy()) return ['Wait for stable processing. The pending count is still moving.'];
          reconciled = true; return ['128 acknowledged orders preserved. 12 retries matched. No duplicates.'];
        }],
        ['locks','Record a migration lock as the cause', () => {
          diagnosis = false; return ['No lock wait found in the incident sample. Revisit the trace.', 5];
        }],
        ['transaction','Record long transaction scope as the cause', seen => {
          if (!seen.has('show trace') || !seen.has('show releases')) return ['Attach a trace and a release comparison first.'];
          diagnosis = true; return ['Hypothesis recorded for final verification.'];
        }]
      ],
      verify: () => !healthy() || doubled || limited ? 'Check release, pool size and normal traffic.' :
        !reconciled ? 'Prove that acknowledged orders survived.' : !diagnosis ? 'Record a diagnosis supported by two sources.' : '',
      success: 'Full traffic restored. Six pods ready, no missing orders and the incident trace supports the diagnosis.',
      solution: [
        'Compare the deployment with trace 917. In r42 a slow inventory call held a database slot for 4.3 s. SQL took only 8 ms.',
        'Limit incoming work while preserving acknowledged requests. Larger pools cannot create PostgreSQL capacity.',
        'Check migration compatibility. Roll back to r41 or apply the tested r43 fix that moves the call outside the transaction.',
        'Restore normal admission and pool limits. Compare readiness, slot use and HTTP errors, then reconcile retries by request ID.'
      ]
    };
    function fix(version) {
      const unsafe = !limited && !healthy();
      release = version;
      reconciled = false;
      return [version + ' active. Recheck the order ledger.' + (unsafe ? ' Changing under full demand dropped in-flight requests.' : ''), unsafe ? 10 : 0];
    }
  }

  // One decision advances to the next incident. Outcomes depend on earlier choices.
  function crisis() {
    const waves = [
      [0, 'Critical CVE on both public gateways. A validated temporary control is available.', 'Apply the temporary control and schedule a staged patch', 'Restart both gateways for an immediate patch', 'Exposure contained. Patch still due.', 'Both gateways restart together. Checkout stops.'],
      [3, 'Primary DNS failed. The secondary passed a zone check.', 'Wait for primary DNS', 'Move clients to the verified secondary', 'Name service restored.', 'Clients lose name resolution.'],
      [6, 'Traffic doubled. One reserve team remains.', 'Cap batch work and reserve capacity for orders', 'Give the spare capacity to analytics', 'Orders retain headroom.', 'Order queues saturate.'],
      [10, 'Inter-site link down. The primary still acknowledges writes.', 'Promote the secondary immediately', 'Keep one writer and fence the secondary', 'A single writer preserves integrity.', 'Conflicting writes require reconciliation.'],
      [15, 'PostgreSQL replication stalled. Replica lag 9 min. RPO 5 min.', 'Retain the primary and queue changes for replay', 'Move writes to the stale replica', 'Primary ledger retained. DR promotion deferred.', 'Recovery point exceeds the approved loss window.'],
      [20, 'Checkout certificate expired. A replacement has been staged.', 'Defer certificate rotation', 'Validate chain and rotate one endpoint at a time', 'Valid chain on both endpoints.', 'Clients reject the expired certificate.'],
      [25, 'Oracle ORA-00020 · process limit reached. Batch sessions occupy 70% of slots.', 'Pause reporting and drain idle batch sessions', 'Restart the shared Oracle service', 'Billing sessions recover.', 'Restart interrupts active billing.'],
      [30, 'Leadership requests a status update.', 'Declare the incident closed', 'Report availability, data risks and next update', 'Leadership receives a qualified update.', 'An unsupported all-clear obscures unresolved risk.'],
      [35, 'Monitoring collector failed in DC-B. Independent checks remain available.', 'Use external checks and reconcile the write ledger', 'Treat silence as a healthy service', 'Independent checks collected.', 'The monitoring gap hides possible failures.']
    ];
    const preferred = [0,1,1,0,1,1,0,0,1];
    let i = 0, outage = 0, integrity = true, monitored = false, informed = false, dns = true, controlled = false;
    const current = () => waves[i];
    return {
      role: 'Infrastructure Architect', level: 'Architect', title: 'Survive the Chaos', duration: '35 min',
      objective: 'Protect orders across DC-A and DC-B. RTO 10 minutes, RPO 5 minutes. Preserve one writer, brief leadership and verify independently. Each decision advances the clock.',
      logs: ['00:00 DC-A active · DC-B warm · hybrid Kubernetes · AD, Redis and PostgreSQL · Oracle billing', waves[0][1]],
      reads: {
        'show continuity': () => 'DC-A authoritative ledger · DC-B ' + (i >= 4 ? '9 min behind' : i >= 3 ? 'link down' : 'warm') + ' · RPO 5 min. Writer integrity ' + (integrity ? 'preserved' : 'unproven'),
        'show services': () => 'Recorded interruption ' + outage + ' min · DNS ' + (dns ? 'available' : 'down') + ' · signal ' + (i < 8 ? 'normal' : monitored ? 'independent' : 'incomplete'),
        'show risks': () => 'Public gateway · ' + (controlled ? 'temporary mitigation, patch due' : 'mitigation unverified') + ' · leadership ' + (informed ? 'briefed' : 'pending')
      },
      stats: () => ({Event:Math.min(9,i+1) + '/9', 'Downtime':outage + ' min', 'Data integrity':integrity ? 'Preserved' : 'At risk'}),
      prompt: () => current()?.[1] || 'All events delivered. Verify the continuity objectives.',
      actions: () => !current() ? [] : [0,1].map(choice => ['decision-' + choice, current()[choice === preferred[i] ? 2 + i % 2 : 3 - i % 2], () => {
        const wave = current();
        const good = choice === preferred[i];
        const elapsed = (waves[i+1]?.[0] ?? 36) - wave[0];
        if (i === 0) controlled = good;
        if (i === 1) dns = good;
        if ((i === 3 || i === 4) && !good) integrity = false;
        if (i === 7) informed = good;
        if (i === 8) monitored = good;
        if (!dns || (!good && [0,2,5,6].includes(i))) outage += elapsed;
        i++;
        return [wave[good ? 4 : 5], good ? 0 : 10, elapsed, current()?.[1]];
      }]),
      verify: () => current() ? 'Respond to the remaining incidents before closure.' :
        !integrity || !monitored || !controlled || !informed || outage > 10 ?
          'Continuity objectives missed. End the exercise for a review or retry.' : '',
      success: 'Writer integrity preserved, downtime within budget and leadership briefed. Residual risk remains until the gateway patch is deployed.',
      solution: waves.map(([minute,,a,b,why], index) => minute + ' min · ' + (index % 2 ? b : a) + '. ' + why)
    };
  }
  return {account, patch, network, friday, crisis};
})();
if (typeof module !== 'undefined') module.exports = operations;
