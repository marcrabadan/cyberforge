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

  function patch({incompatible = false} = {}) {
    const hosts = ['web-a', 'web-b'].map(name => ({name, online: true, snapshot: false, version: 1, restart: false, tested: false}));
    const serving = h => h.online && !h.restart && !(incompatible && h.version === 2);
    const capacity = () => hosts.filter(serving).length;
    const version = h => '4.' + h.version + (h.restart ? ' staged' : ' running');
    let outage = false, windowOpen = false, mitigated = false, reviewed = false;
    const exposed = h => h.version === 1 || h.restart;
    const risk = () => hosts.some(exposed) ? mitigated ? 'Mitigated · patch due' : 'Affected runtime' : 'Fixed runtime';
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
        if (!windowOpen) return ['Change frozen outside the approved window. Open the window after checking capacity.', 5];
        if (!h.snapshot) return ['No tested rollback point. Snapshot this host first.', 5];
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
        if (incompatible && h.version === 2 && !h.restart) return ['Pilot failed · invoice adapter incompatible. Roll back before upgrading the adapter.'];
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
        'show sbom': 'Fictional package pkg:generic/shopweb@4.1 · candidate only. Match runtime and invoice flag before triage. CVSS 9.1 · EPSS 0.34 · KEV no (exercise data).',
        'show exposure': () => (reviewed ? risk() : 'Candidate · verify module and runtime') + ' · public HTTPS · temporary filter expires at window close',
        'show advisory': 'Fictional CVE-DEMO-42 · ShopWeb 4.1 with the invoice module enabled is affected. Fixed in 4.2 after restart.',
        'show versions': () => hosts.map(h => h.name + ' · ShopWeb ' + version(h) + ' · invoices enabled').join('\n'),
        'check capacity': () => 'Demand 70/s · capacity ' + (capacity()*100) + '/s. ' + (incompatible?'Invoice adapter compatibility unknown.':'Staging checks passed.')
      },
      stats: () => Object.fromEntries([['Exposure',reviewed?risk():'Candidate'],['Window',windowOpen?'Open':'Closed'],['Checkout', capacity() ? 'HTTP 200' : 'HTTP 503'], ...hosts.map(h =>
        [h.name, version(h) + (h.online ? ' · in pool' : ' · drained') + (h.snapshot ? ' · saved' : '') + (h.tested ? ' · tested' : '')])]),
      actions: () => [
        ['window','Open approved maintenance window', seen => {
          if (!['show advisory','check capacity','show versions'].every(k => seen.has(k))) return ['Review advisory, running builds and capacity first.'];
          reviewed = windowOpen = true; return ['Maintenance authorized. Start with one pilot.'];
        }],
        ['mitigate','Enable temporary invoice filter', () => { mitigated = true; return ['Exposure reduced. The affected runtime still requires a patch.']; }],
        ...(incompatible ? [['adapter','Apply tested invoice adapter update', () => {
          if (hosts.some(h => h.version !== 1)) return ['Restore both baselines before changing the adapter.'];
          incompatible = false; return ['Adapter compatible with both builds. Repeat the pilot.'];
        }]] : []),
        ...hosts.flatMap(h => [['snapshot','Snapshot'],['drain','Drain'],['patch','Patch'],['restart','Restart'],['check','Health check'],['join','Rejoin'],['restore','Roll back']]
        .map(([op,label]) => [op + '-' + h.name, h.name + ' · ' + label, () => change(h, op)]))],
      verify: seen => !seen.has('show advisory') || !seen.has('show versions') || !seen.has('check capacity') ?
        'Review the advisory, inventory and capacity evidence before closing.' : !hosts.every(h => serving(h) && h.tested && h.version === 2) ?
        'Both targets must be patched, tested and serving traffic.' : '',
      get success() { return 'Both targets verified on 4.2.' + (outage ? ' Service restored after an interruption.' : ' Checkout remained available.'); },
      solution: [
        'Compare the advisory with both running builds and the invoice module. An inventory match alone is insufficient.',
        'Check staging and capacity. One node handles 100/s, above the 70/s demand.',
        'Open the approved window. Snapshot both hosts. Drain either host first, keeping the other available.',
        'Patch, restart and run the health check. Confirm both checkout and the active version. Roll back offline if validation fails.',
        'Rejoin the tested host before draining its peer. Repeat and verify the pool globally.'
      ]
    };
  }

  function network() {
    let vlan = 10, route = false, neighbor = false, dns = false, policy = 'drop', reverse = null;
    const result = () => !reachable() ? 'Blocked' : reverse === null ? 'Unknown' : reverse ? 'HTTP 200' : 'Asymmetric drop';
    const gateway = () => vlan === 20 && neighbor;
    const path = () => gateway() && route;
    const reachable = () => path() && policy !== 'drop' && dns;
    return {
      role: 'Network Operator', level: 'Mid', title: 'The Broken VLAN', duration: '10 min',
      objective: 'Reconnect Linux workstation desk-7 to orders.example after a move. Allow only the approved HTTPS flow. Keep guest traffic isolated.',
      logs: ['10:12 Linux · desk-7 moved to SW1 port 7 · assigned VLAN 20', '10:13 Router R1 replaced · gateway MAC changed', '10:15 Client · orders.example unreachable'],
      reads: {
        'show vlan': () => 'SW1 port 7 · VLAN ' + vlan + ' · desk-7 approved VLAN 20 · guest VLAN 10.',
        'show return route': () => reverse === null ? 'Return route configuration missing. No round-trip conclusion.' :
          reverse ? 'R2 → R1 → VLAN 20 · established replies permitted' : 'R2 → backup firewall · no matching connection state',
        'show interfaces': () => 'desk-7 → SW1/7 · VLAN ' + vlan + ' → ' + (gateway() ? 'R1 → ' : 'gateway unresolved · ') + result(),
        'ip neigh': () => '10.20.0.1 · ' + (neighbor ? 'new gateway MAC' : 'obsolete static MAC') + (gateway() ? ' · reachable' : ' · unreachable'),
        'ip route': () => 'R1 · 10.30.0.0/24 via ' + (route ? 'app uplink' : 'retired uplink'),
        'dig orders.example': () => 'Local DNS view · ' + (dns ? '10.30.0.8' : '10.30.0.7') + ' · approved record 10.30.0.8',
        'iptables -S': () => 'Linux gateway · ' + ({drop:'HTTPS denied', scoped:'VLAN 20 → 10.30.0.8 TCP 443 allowed only', open:'all VLANs allowed'})[policy],
        'check path': () => !gateway() ? 'Gateway unreachable. Inspect VLAN and ARP.' : !route ? 'R1 has no working uplink to the application.' :
          !dns ? 'Name resolves to the retired endpoint.' : !reachable() ? 'Firewall dropped the connection.' : result() + ' · guest ' + (policy === 'open' ? 'allowed' : 'denied')
      },
      stats: () => ({Gateway: gateway() ? 'Reachable' : 'Offline', 'App route': path() ? 'Reachable' : 'Blocked', Checkout: result()}),
      actions: () => [
        ['vlan','SW1 · Assign port 7 to VLAN 20', () => { vlan = 20; return ['Port moved to the approved access VLAN.']; }],
        ['arp','ARP · Relearn the gateway MAC', () => {
          if (vlan !== 20) return ['Gateway absent on the current access VLAN.'];
          neighbor = true; return ['Replaced the obsolete mapping on desk-7.'];
        }],
        ['route','R1 · Select the app uplink', () => { route = true; return ['Route updated for 10.30.0.0/24.']; }],
        ['return','R2 · Route replies through R1', () => {reverse = true; return ['Stateful return path installed for VLAN 20.'];}],
        ['backup','R2 · Move replies to the backup firewall', () => {reverse = false; return ['Outbound path unchanged. Replies lack matching state.',5];}],
        ['move','SW1 · Move port back to guest VLAN 10', () => {vlan = 10; neighbor = false; return ['Access VLAN changed. Cached neighbor invalidated.',5];}],
        ['dns','DNS · Point orders.example at .8', () => { dns = true; return ['The local view now returns 10.30.0.8.']; }],
        ['open','Firewall · Permit every VLAN', () => { policy = 'open'; return ['Guest access is now permitted. Isolation violated.', 20]; }],
        ['scope','Firewall · Restrict HTTPS to VLAN 20 and the app', () => { policy = 'scoped'; return ['Only approved HTTPS traffic can reach the app.']; }]
      ],
      verify: () => !reachable() ? 'HTTPS unavailable. Run check path.' : policy !== 'scoped' ? 'Guest isolation failed.' : reverse !== true ? 'Return path unverified. Inspect R2.' : '',
      success: 'Approved client received HTTP 200. The guest test was denied.',
      solution: [
        'Check the switch assignment against the work order. Restore VLAN 20 before relearning the replacement gateway MAC.',
        'Check the route on R1 and replace the retired uplink. Check R2 separately. Send replies through the same stateful firewall on R1.',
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
  function additionalCases() {
    // Faults are independent. Changing one setting never clears an unrelated failure.
    function exercise(meta, faults, extra = []) {
      const unresolved = new Set(faults.map(f => f[0]));
      const observation = key => faults.find(f => f[0] === key);
      const reads = Object.fromEntries(faults.map(([id, cmd, before, , after]) =>
        [cmd, () => unresolved.has(id) ? before : after]));
      const controls = faults.map(([id, command, , label, after, requires = []]) => [id, label, seen => {
        if (!seen.has(command)) return ['Inspect ' + command + ' before this change.'];
        const blocked = requires.find(dep => unresolved.has(dep));
        if (blocked) return ['Prerequisite unresolved · ' + observation(blocked)[1], 5];
        if (!unresolved.delete(id)) return ['Already applied. Recheck ' + command + '.', 2];
        return [after];
      }]);
      return {
        ...meta, reads, actions: () => [...controls, ...extra],
        stats: () => ({'Open conditions': unresolved.size, 'Service': unresolved.size ? 'Unverified' : 'Ready to test'}),
        verify: () => unresolved.size ? 'Check ' + observation([...unresolved][0])[1] + '. Conditions remain unresolved.' : '',
        solution: faults.map(([, cmd, before, label, after]) => cmd + ' · ' + before + '. ' + label + '. Confirm ' + after + '.')
      };
    }
    function linux() {
      return exercise({
        title:'Disk Full', role:'Linux Administrator', level:'Junior', duration:'6 min',
        objective:'Recover the order writer without deleting active journals or acknowledged orders.',
        logs:['08:13 systemd · writer exited 1','08:14 kernel · ENOSPC creating spool entry','08:16 filesystem · 49 GiB free'],
        success:'A new spool entry was persisted and acknowledged exactly once.'
      }, [
        ['retain','journalctl -u writer','Temp spool creates 800 empty files per minute','Pause spool producer','No new orphan files'],
        ['prune','df -i','Inodes 100% · blocks 51%','Archive expired empty files under retention policy','Inodes 62% · blocks 51%',['retain']],
        ['restart','systemctl status writer','Failed · ENOSPC','Restart writer and resume producer','Active · orphan generation disabled',['prune']],
        ['replay','show requests','12 pending IDs','Replay pending IDs once','12 unique receipts',['restart']]
      ], [['expand','Extend block storage only', () => ['Additional blocks on a fixed-inode filesystem leave the inode count unchanged.',5]]]);
    }
    function oracle() {
      return exercise({
        title:'The Oracle Listener', role:'Database Administrator', level:'Senior', duration:'15 min',
        objective:'Restore billing after a maintenance window. Separate transport, session capacity and authentication. Prove transaction integrity.',
        logs:['01:00 listener · ORA-12541','01:02 sessions · ORA-00020 on secondary service','01:03 audit · ORA-28000 BILLING','01:04 gateway · retries pending'],
        success:'Listener registered, batch load capped and billing reconciled against unique receipts.'
      }, [
        ['listen','lsnrctl status','ORA-12541 · endpoint offline','Restore approved listener endpoint','Service registered'],
        ['capacity','show processes','ORA-00020 · 300/300 · idle reports 120','Pause reporting and drain idle workers','180/300 slots'],
        ['identity','show account','ORA-28000 · locked after credential rotation','Rebind scheduled jobs then unlock BILLING','BILLING open · two successful jobs',['listen','capacity']],
        ['ledger','show ledger','104 receipts · 8 unverified retries','Reconcile by transaction ID','104 unique settlements · zero unmatched',['identity']]
      ], [['limit','Raise the process ceiling without checking memory', () => ['Memory approval missing. Listener and identity unchanged.',10]]]);
    }
    function edge() {
      return exercise({
        title:'Branch office isolation', role:'Network Engineer', level:'Mid', duration:'12 min',
        objective:'Restore signed DNS and HTTPS for staff. Check DHCP, access policy and certificate validity independently.',
        logs:['08:03 clients · lease timeout','08:05 resolver · signature rejected','08:08 gateway · ACL deny','08:10 TLS · certificate expired'],
        success:'Lease renewed, signed answer validated, staff HTTPS 200 and guest traffic denied.'
      }, [
        ['lease','show dhcp','Scope exhausted · stale reservations','Release verified stale leases','Two free leases'],
        ['time','show ntp','Clock ahead by 2 h','Sync to trusted time source','Offset under 1 s'],
        ['dns','dig +dnssec','Signature outside validity window','Refresh signed zone','Signature validated',['time']],
        ['tls','show certificate','Leaf expired yesterday','Rotate verified chain','SAN and expiry checks passed',['time']],
        ['acl','nft list ruleset','Guest and staff HTTPS denied','Permit staff HTTPS only','Staff TCP 443 allowed · guest denied']
      ]);
    }
    function cluster() {
      return exercise({
        title:'The Kubernetes Collapse', role:'Platform Engineer', level:'Senior', duration:'18 min',
        objective:'Halt an incompatible rollout. Preserve quorum, acknowledged writes and admission controls.',
        logs:['Trace 917 · gateway 503 → orders-1 → ledger','orders-2 · ImagePullBackOff','orders-1 · OOMKilled','ledger · volume full, 1/3 voters'],
        success:'Compatible revision ready, quorum restored, every acknowledged write present once.'
      }, [
        ['freeze','show rollout','Argo reconciliation still deploying a bad digest','Suspend rollout and pin previous signed release','Rollout frozen'],
        ['image','kubectl get pods','New digest unavailable','Restore previous compatible image','Image verified',['freeze']],
        ['memory','show limits','Peak 540 MiB · limit 512 MiB','Reserve approved 768 MiB within quota','Stable under load',['freeze']],
        ['volume','show pvc','Ledger volume 100%','Extend volume from verified snapshot baseline','Free space 32%'],
        ['quorum','show voters','One voter · writes paused','Rejoin the in-sync voter','Two of three voters',['volume']],
        ['audit','show receipts','Last write unverified','Reconcile by order ID then resume traffic','128 distinct receipts · zero duplicates',['quorum','memory','image']]
      ], [['probe','Relax readiness probe', () => ['Probe changed. It cannot establish ledger integrity or restore quorum.',10]]]);
    }
    function continuity() {
      let writer = 'A', connected = false, capacity = 40, independent = false, brief = false;
      let reconciled = false, verified = false, decision = '', elapsed = 0, outage = 0;
      const intervals=[];
      const ledger = [
        {id:'101',minute:-9,A:true,B:true}, {id:'102',minute:-6,A:true,B:false},
        {id:'103',minute:-1,A:true,B:false}, {id:'104',minute:0,A:false,B:false}
      ];
      const lag = () => ledger.filter(w=>w.A && !w.B).length ? 9 : 0;
      const serving = () => writer === 'A' ? connected : writer === 'B' && capacity >= 70 && independent;
      const state = () => ledger.map(w=>w.id + ' · A ' + (w.A?'saved':'pending') + ' · B ' + (w.B?'saved':'pending')).join('\n');
      function action(id, label, minutes, mutate) {
        return [id,label,() => {
          if (!serving()){
            if(intervals.at(-1)?.end===elapsed)intervals.at(-1).end+=minutes;
            else intervals.push({start:elapsed,end:elapsed+minutes});
            outage += minutes;
          }
          elapsed += minutes;
          const [message, penalty] = mutate();
          return [message, penalty || 0, minutes];
        }];
      }
      return {
        evidence:()=>({intervals,ledger,writer,decision,rtoMinutes:10,rpoMinutes:5,
          loss:reconciled?0:null,observedLagMinutes:lag(),modeledCost:outage*1000}),
        title:'The Datacenter Blackout', role:'Infrastructure Architect', level:'Architect', duration:'20 min',
        objective:'Restore 70 orders/s under a 10 min RTO and 5 min RPO. Choose DR or repair in place. End on A with one writer and every receipt reconciled.',
        logs:['T+0 · DC-A isolated from users. A still serves internal writes.','DC-B telemetry missing · replication last confirmed T−9','Leadership requests an update. One operator available.'],
        reads:{
          'show ledger':state,
          'show writers':()=> 'Writer ' + writer + ' · replica lag ' + lag() + ' min · inter-site link ' + (connected?'up':'down'),
          'show capacity':()=> 'B capacity ' + capacity + '/s · demand 70/s · external dependency ' + (independent?'verified':'unknown'),
          'show impact':()=> 'T+' + elapsed + ' min · downtime ' + outage + ' min · €' + 1000*outage + ' at risk · RTO 10 · RPO 5'
        },
        stats:()=>({Writer:writer, 'Replica lag':lag()+' min', Service:serving()?'Available':'Unavailable',
          'Downtime':outage+' min', 'Decision':decision||'Pending', Ledger:reconciled?'Matched':'Unverified'}),
        actions:()=>[
          action('brief','Brief leadership on lag and missing metrics',1,()=>{brief=true;return ['Reported uncertain replica state, downtime and next check.'];}),
          action('local','Choose local repair and restore connectivity',5,()=>{
            if(writer!=='A'||decision) return ['Recovery plan already selected.',5];
            decision='Local'; connected=true; return ['A accessible. Confirm the ledger before closure.'];
          }),
          action('reserve','Reserve capacity and check B dependencies externally',2,()=>{
            independent=true;capacity=90;return ['90/s available. Independent dependency check passed.'];
          }),
          action('fence','Choose DR and fence A through the control plane',1,()=>{
            if(writer!=='A'||decision) return ['A cannot be fenced again.',5];
            decision='DR';writer='None';return ['A fenced. Writes held in a durable queue.'];
          }),
          action('sync','Recover missing receipts from the independent write journal',2,()=>{
            if(!connected&&writer==='A')return ['The active journal is still changing. Fence A or restore connectivity first.',5];
            if(!lag())return ['Confirmed receipts are already synchronized.'];
            for(const w of ledger)if(w.A)w.B=true;
            return ['Replica current through 103. Request 104 remains queued.'];
          }),
          action('promote','Promote B',1,()=>{
            if(writer!=='None')return ['Promotion blocked. Another writer is active.',15];
            if(lag()>5||!independent||capacity<70)return ['Promotion blocked by lag, capacity or unknown dependencies.',5];
            writer='B';ledger[3].B=true;return ['B serving. Request 104 applied exactly once.'];
          }),
          action('return','Fence B, reconcile and fail back to A',2,()=>{
            if(writer!=='B')return ['B is not the active writer.',5];
            writer='None';connected=true;
            for(const w of ledger)w.A=w.B;
            writer='A';return ['Writes buffered during transfer. A is the sole writer again.'];
          }),
          action('audit','Reconcile all write IDs and verify service externally',1,()=>{
            if(writer!=='A'||!connected||lag())return ['Restore A and check missing receipts first.'];
            ledger[3].A=ledger[3].B=true;
            reconciled=ledger.every(w=>w.A&&w.B);verified=serving();
            return [state()];
          })
        ],
        verify:seen=>!seen.has('show ledger')||!seen.has('show writers')?'Inspect the ledger and writer roles.':
          !brief||!reconciled||!verified||writer!=='A'?'Verify the ledger, failback and leadership update.':
          outage>10?'RTO exceeded. Review the timeline.':'',
        success:'One writer, four consistent records and an independent service check within the recovery budget.',
        solution:['Check writer ownership and compare both ledgers. Missing telemetry leaves health unknown.',
          'Tell leadership about the partition, 9 min lag and next check.',
          'Repair A locally or reserve B capacity, fence A, recover the journal and promote only after the RPO check.',
          'For DR, fence B before returning to A. Reconcile all four IDs, including the queued request.']
      };
    }
    function campus() {
      const tasks = [
        ['trunk','show interfaces trunk','Staff VLAN 20 pruned from trunk','Allow VLAN 20 on the approved trunk','VLAN 20 tagged'],
        ['stp','show spanning-tree','Both staff paths discarded after priority drift','Restore approved root priority','One forwarding path · loop guard active',['trunk']],
        ['bundle','show lacp','One of two members suspended by key mismatch','Align approved aggregation keys','Two synchronized members',['stp']],
        ['neighbor','ip -6 neigh','Duplicate IPv6 address on the replacement workstation','Release conflicting lease and repeat address checks','Unique IPv6 address · neighbor reachable',['stp']],
        ['wifi','show aaa','Staff SSID assigned guest policy after directory group change','Restore approved staff group mapping','Staff SSID assigned VLAN 20 · guest unchanged'],
        ['route6','show ipv6 route','Dynamic prefix suppressed by stale policy','Restore approved IPv6 prefix filter','Office and application prefixes present',['neighbor']],
        ['nat','show translations','IPv4 translation pool exhausted','Reclaim expired IPv4 mappings','Translation headroom available'],
        ['mtu','show tunnel','VPN MTU 1500 · stable payload limit 1380','Align tunnel MTU with measured path','Large transfer passes',['route6']],
        ['qos','show queues','Batch traffic consumes reserved interactive class','Restore approved queue weights','Interactive traffic within latency target',['bundle']],
        ['policy','show proxy','TLS proxy and Windows Firewall disagree on approved destination','Align application proxy and destination policy','Approved endpoint only · guest denied',['wifi']]
      ];
      const lab = exercise({
        title:'The Broken VPN', role:'Network Engineer', level:'Senior', duration:'18 min',
        objective:'Restore a dual-stack office path after a switch and VPN migration. Preserve guest isolation under batch load.',
        logs:['09:10 switch · trunk changed','09:11 client · address collision','09:15 voice · packet loss reported','09:18 guest policy · staff traffic rejected'],
        success:'Both address families pass. Guest isolation and large-packet delivery are verified.'
      },tasks);
      const before = lab.stats;
      const outstanding = key => {
        const [,read,old] = tasks.find(t=>t[0]===key);
        return lab.reads[read]()===old;
      };
      const path = () => {
        const blocked=['trunk','stp','wifi','policy'].some(outstanding);
        const v4=!blocked&&!outstanding('nat');
        const v6=!blocked&&!outstanding('route6')&&!outstanding('neighbor');
        const loss=outstanding('mtu')?15:outstanding('bundle')?3:0;
        return {IPv4:v4?'Reachable':'Blocked',IPv6:v6?'Reachable':'Blocked',
          'Large packet loss':v4||v6?loss+'%':'No route',
          'Interactive RTT':v4||v6?(outstanding('qos')?240:30)+' ms':'Unknown'};
      };
      lab.stats=()=>({...before(),...path()});
      lab.reads['check dual stack']=()=>Object.values(path()).join(' · ');
      return lab;
    }

    function maintenance() {
      const layers = [
        ['storage','Storage controller firmware','Controller failover'],
        ['hypervisor','Hypervisor','Guest migration'],
        ['kernel','Operating system kernel','Reboot'],
        ['runtime','Application runtime and dependency','Process restart'],
        ['image','Kubernetes image','Rolling replacement']
      ];
      let remaining=40, i=0, baseline=false, phase='idle', mitigated=false, checked=false, fixed=false, failed=false;
      const layer=()=>layers[i]?.[1]||'All layers';
      const status=()=>i===layers.length?'Verified':phase==='active'?'Pilot active':phase==='staged'?'Installed · old version running':'Update pending';
      return {
        title:'The Broken Upgrade', role:'Platform Engineer', level:'Senior', duration:'30 min',
        objective:'Maintain the redundant stack from storage to image. Roll back any failed compatibility check. Keep one healthy replica serving throughout.',
        logs:['T+0 · 40-minute maintenance window approved','Two fault domains · 60 requests/s · capacity 80/s per domain','Vendor baseline · five fictional updates','SBOM match for an unused test fixture lacks runtime evidence'],
        reads:{
          'show manifest':()=>layers.map(([id,name],index)=>name+' · installed '+(index<i||index===i&&['staged','active'].includes(phase)?2:1)+' · running '+(index<i||index===i&&phase==='active'?2:1)).join('\n'),
          'show compatibility':()=> 'Dependency order · '+layers.map(x=>x[0]).join(' → ')+' · runtime adapter '+(fixed?'corrected':'pilot required'),
          'show inventory':()=> 'Runtime in service · test fixture absent from production SBOM and processes. Test-only match excluded. Residual runtime risk '+(i>=4?'closed':mitigated?'mitigated':'open'),
          'show availability':()=> 'One domain can serve 80/s. Demand 60/s. '+(phase==='idle'?'Both domains serving.':'Pilot isolated.')
        },
        stats:()=>({Window:remaining+' min left', Layer:layer(),Runtime:status(),Serving:phase==='idle'?'2/2':'1/2',Completed:i+'/5'}),
        actions:()=> i===layers.length?[]:[
          ['contain','Apply temporary runtime mitigation',()=>{mitigated=true;return ['Temporary control enabled. Runtime fix still required.'];}],
          ['prepare','Test restore and isolate pilot',seen=>{
            if(!['show manifest','show inventory','show compatibility','show availability'].every(k=>seen.has(k))||!mitigated)return ['Review evidence and contain the runtime exposure before maintenance.'];
            if(phase!=='idle')return ['Keep the verified baseline.',5];
            baseline=true;phase='saved';return [layer()+' baseline tested. Traffic on peer.'];
          }],
          ['install','Stage approved update',()=>{
            if(!baseline||phase!=='saved')return ['A fresh restore point is required.'];
            phase='staged';return ['Update staged. Running build unchanged.'];
          }],
          ['activate',layers[i][2]+' on pilot',()=>{
            if(phase!=='staged')return ['Stage the approved update first.'];
            phase='active';return ['Pilot now on build 2. Health unverified.'];
          }],
          ['validate','Check pilot compatibility and health',()=>{
            if(phase!=='active')return ['No active pilot.'];
            if(i===3&&!fixed){failed=true;return ['Invoice adapter rejected build 2. Keep the pilot offline and roll back.'];}
            checked=true;return ['Load and integrity checks passed.'];
          }],
          ['rollback','Restore verified pilot baseline',()=>{
            if(!baseline)return ['Restore blocked. No baseline.'];
            baseline=checked=false;phase='idle';return ['Build 1 restored and tested. Reassess exposure.'];
          }],
          ['compat','Correct and validate adapter on baseline',()=>{
            if(!failed||phase!=='idle')return ['Capture a failing pilot check and restore the baseline first.'];
            fixed=true;return ['Corrected adapter passed staging. Start a fresh pilot.'];
          }],
          ['rotate','Rejoin and roll the peer under monitoring',()=>{
            if(!checked)return ['Peer change refused until validation.',10];
            phase='idle';checked=baseline=false;i++;return ['Both domains healthy on the approved build. No interrupted requests.'];
          }]
        ].map(([key,label,apply])=>[key,label,seen=>{
          if (!remaining) return ['Window closed. Leave the peer serving and request a new window. Restart the exercise to retry.',0,0];
          remaining--;
          return apply(seen);
        }]),
        verify:()=>!remaining&&i<layers.length?'Window expired with incomplete maintenance. Restart the exercise.':i<layers.length?'Validate each layer in dependency order.':'',
        success:'All installed and active builds verified. Temporary mitigation can be removed.',
        solution:['Compare the production SBOM with running code. Exclude the absent test fixture and mitigate the active risk.',
          'Follow storage, hypervisor, kernel, runtime and image order. Test each backup and drain the pilot.',
          'Stage, activate and validate before touching the peer. On the failed runtime pilot, restore the baseline and correct the adapter.',
          'Restart that pilot from a fresh restore point. Rotate the peer after every successful check. Compare installed and running manifests.']
      };
    }

    function hybrid() {
      const demand=100, sample=[...Array(90).fill(60),...Array(5).fill(140),...Array(4).fill(320),450];
      const zones=[
        {site:'AWS A',capacity:60,online:false,weight:0},
        {site:'AWS B',capacity:60,online:true,weight:100},
        {site:'Azure standby',capacity:50,online:true,weight:0},
        {site:'GCP burst',capacity:70,online:true,weight:0}
      ];
      let identity=false, storage=false, telemetry=false, probe=false, cost=0, minutes=0, rejected=0;
      const ready=site=>site.online && (site===zones[1] || (identity&&storage));
      const served=()=>zones.reduce((sum,z)=>sum+(ready(z)?Math.min(z.weight,z.capacity):0),0);
      const capacity=()=>zones.filter(ready).reduce((sum,z)=>sum+z.capacity,0);
      const metrics=()=>{
        // One deterministic second of gateway samples, including timeouts.
        const responses=sample.map((latency,i)=>i<served()?latency:3000);
        const percentile=p=>responses[Math.ceil(p*responses.length/100)-1];
        return {p50:percentile(50),p95:percentile(95),p99:percentile(99),failures:demand-served()};
      };
      const history=[];
      function change(key,label,apply){
        return [key,label,()=>{
          const failed=(demand-served())*60;
          const units=(zones[2].weight?2:0)+(zones[3].weight?4:0);
          history.push({minute:minutes,failed,units,distribution:zones.map(z=>z.weight)});
          minutes++;
          rejected+=failed;
          cost+=units;
          probe=false;
          return apply();
        }];
      }
      function route(index){
        if(!ready(zones[index]))return ['Transfer blocked. Verify placement, scoped identity and regional encryption first.',5];
        zones[1].weight=55;
        zones[2].weight=index===2?45:0;
        zones[3].weight=index===3?45:0;
        return ['55 requests/s on AWS B and 45/s on '+zones[index].site+'. Check trace H17 again.'];
      }
      function trace(){
        if(!telemetry)return 'Unknown · shared collector offline. Check independently.';
        const m=metrics();
        return 'H17 · gateway → orders pod → encrypted ledger · '+served()+'/s committed · p50 '+m.p50+' ms · p95 '+m.p95+' ms · p99 '+m.p99+' ms';
      }
      return {
        title:'The Global Outage',role:'Cloud Architect',level:'Architect',duration:'15 min',
        objective:'Recover 100 requests/s after zone loss. Preserve regional key custody. Confirm p95 under 500 ms with an external probe. Limit rejected requests to 12,000.',
        logs:['T+0 · AWS A unavailable · AWS B saturated','H17 · standby pods cannot open the encrypted ledger','Collector shares the failed identity path. Independent probes are available.'],
        reads:{
          'show zones':()=>zones.map(z=>z.site+' · '+(z.online?'online':'offline')+' · capacity '+z.capacity+'/s · assigned '+z.weight+'/s').join('\n'),
          'show identity':()=>identity?'Approved workload grant restored':'Standby workloads use an expired trust binding',
          'show storage':()=>storage?'Regional key and snapshot hash verified':'Ledger replica present · key service depends on failed zone',
          'show trace H17':trace,
          'show budget':()=>rejected+' rejected · '+(12000-rejected)+' remaining · '+cost+' capacity units spent · active routing · Azure 2/min · GCP 4/min'
        },
        stats:()=>({'Usable capacity':capacity()+'/s',Delivery:telemetry?served()+'/'+demand:'Unknown',
          'Rejected requests':rejected, 'External check':probe?'Passed':'Pending'}),
        actions:()=>[
          change('grant','Restore scoped workload identity',()=>{identity=true;return ['Trust verified for orders only.'];}),
          change('keys','Verify replica and restore regional key access',()=>{
            if(!identity)return ['No authorized identity to verify the copy.'];
            storage=true;return ['Replica hash and regional key custody verified.'];
          }),
          change('azure','Route spare load to Azure',()=>route(2)),
          change('gcp','Route spare load to GCP',()=>route(3)),
          change('collect','Restore the independent collector',()=>{telemetry=true;return [trace()];}),
          change('test','Run external traffic and ledger check',()=>{
            probe=telemetry&&served()===demand&&metrics().p95<500;
            return [probe?'All receipts present. '+trace():'Delivery incomplete or trace missing. Recheck routing and collection.'];
          })
        ],
        verify:seen=>!probe?'Verify delivery with telemetry and an external probe.':
          !seen.has('show trace H17')||!seen.has('show zones')?'Attach the trace and zone inventory.':
          rejected>12000?'Error budget exhausted. Retry with a faster recovery.':'',
        evidence:()=>({zones,history,metrics:telemetry?metrics():null,rejected,capacityUnits:cost,verified:probe}),
        success:'Regional access verified, full demand served and p95 within target. The original zone remains down.',
        solution:['Compare zone capacity with demand. AWS B alone rejects 40 requests/s.',
          'Restore the scoped workload identity. Check the regional key and verify the replica hash.',
          'Move 45 requests/s to either healthy standby. Capacity without a traffic shift cannot restore delivery.',
          'Restore independent collection. Follow H17 and test delivery and the ledger externally.']
      };
    }

    return {linux, oracle, edge, cluster, continuity, campus, maintenance, hybrid};
  }
  return {account, patch, network, friday, crisis, ...additionalCases()};
})();
if (typeof module !== 'undefined') module.exports = operations;
