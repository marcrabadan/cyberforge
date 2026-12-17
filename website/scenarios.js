// Fixed, fictional training records. All decisions stay in the browser.
const scenarios = [
  {
    id: 'incident', name: 'Black Horizon', level: 'Guided', target: 15,
    role: 'SOC analyst', objective: 'Protect checkout while investigating an endpoint alert.',
    result: 'Checkout is stable. The original host stays isolated for investigation.',
    steps: [
      {
        phase: 'Triage', signal: 'Endpoint alert',
        evidence: [
          '08:41  api-01   Approved worker started · change C-21',
          '08:42  api-02   Unknown process · no change record',
          '08:43  api-03   Healthy spare · test request OK'
        ],
        prompt: 'Which host needs investigation?',
        choices: ['api-01', 'api-02', 'api-03'], answer: 1,
        hint: 'Compare the process alert with the change record.',
        reject: 'The other hosts have an approved change or a healthy check. Look for an unexplained event.',
        guide: 'Match the alert time and host to the change log. Open a case for api-02 and notify the on-call lead. An alert alone cannot confirm a compromise.',
        effect: 'Case IR-17 opened for api-02. The lead requests an evidence capture.'
      },
      {
        phase: 'Preserve', signal: 'Case IR-17',
        evidence: [
          'Endpoint snapshot ready · volatile data included',
          'Gateway traffic from api-02 already blocked',
          'Case archive available · analyst access logged'
        ],
        prompt: 'How do you keep a reliable record before replacing the host?',
        choices: ['Restart api-02 to clear the alert', 'Save the dashboard total only', 'Archive the snapshot and matching logs'], answer: 2,
        hint: 'Preserve volatile material while the traffic block is in place.',
        reject: 'A restart can discard volatile data. A count cannot explain which process ran. The change is held for review.',
        guide: 'Capture the approved snapshot and matching endpoint and gateway logs. Record UTC times, source, collector and checksums in the restricted case archive.',
        effect: 'Archive hashes match. The collection time and owner are recorded.'
      },
      {
        phase: 'Contain', signal: 'Traffic controls',
        evidence: [
          'api-02   Gateway blocked · internal access still enabled',
          'api-03   Spare capacity sufficient for checkout',
          'IR lead  Approved isolation of the affected host'
        ],
        prompt: 'Select both controls needed to isolate the host and keep checkout available.',
        choices: ['Drain api-02 and isolate its service traffic', 'Take all checkout hosts offline', 'Move requests to the healthy spare'],
        answer: [0, 2],
        hint: 'Reduce the scope of isolation and keep a healthy path available.',
        reject: 'Isolating the entire pool interrupts checkout. Redirecting traffic alone leaves internal access open.',
        guide: 'Use the approved drain and isolation controls for api-02. Route checkout through api-03, verify that api-02 receives no service traffic and retain the evidence channel.',
        effect: 'No service traffic reaches api-02. Checkout runs on the spare.'
      },
      {
        phase: 'Recover', signal: 'Replacement checks',
        evidence: [
          'Clean replacement api-04 · approved image digest matches',
          'Test checkout passed · no new endpoint alerts',
          'Service owner authorizes a staged return'
        ],
        prompt: 'How should the replacement return to service?',
        choices: ['Send a small share to api-04 and watch errors', 'Reconnect api-02 because the alerts stopped', 'Move all traffic before checking the error rate'], answer: 0,
        hint: 'Keep a path back to the spare while you verify real requests in the simulation.',
        reject: 'Silence on an isolated host is expected. Keep it isolated and limit the first traffic shift to the clean replacement.',
        guide: 'Route a small share to api-04. Compare checkout success and alerts with the spare. Stop on regression, otherwise ramp up gradually and record the handoff.',
        effect: 'Canary and full traffic checks passed. The lead receives the timeline.'
      }
    ]
  },
  {
    id: 'broken-update', name: 'Broken Update', level: 'Intermediate', target: 17,
    role: 'Platform engineer', objective: 'Restore order processing without losing queued orders or rolling back healthy dependencies.',
    result: 'The stable release is serving orders. The queue is drained and the change is documented.',
    steps: [
      {
        phase: 'Scope', signal: 'Release dashboard',
        evidence: [
          '13:00  r41 · 100% traffic · HTTP 5xx 0.1%',
          '13:05  r42 · 20% canary · HTTP 5xx 31%',
          '13:06  r41 · 80% traffic · HTTP 5xx 0.1%',
          '13:06  Database latency 12 ms · baseline 12 ms'
        ],
        prompt: 'Enter the revision ID most strongly associated with the error spike.',
        answer: 'r42', placeholder: 'Revision ID',
        hint: 'Compare revisions at the same time. Which one returns server errors?',
        reject: 'Check the release labels beside the high 5xx rate. Database latency is unchanged.',
        guide: 'Group failures by revision and compare the canary with the stable pool. Record the deployment time and error sample for r42.',
        effect: 'Failures are isolated to the r42 canary. The next rollout wave is scheduled.'
      },
      {
        phase: 'Stabilize', signal: 'Rollout controller',
        evidence: [
          'Next wave increases r42 traffic to 50%',
          'r41 capacity covers current demand',
          'Change policy permits pausing a failed canary'
        ],
        prompt: 'Choose two actions to protect customers and retain diagnostic evidence.',
        choices: ['Pause the rollout and notify the change owner', 'Capture r42 errors and the configuration diff', 'Restart the database', 'Advance to the next wave'],
        answer: [0, 1],
        hint: 'Stop the scheduled change before it affects more customers.',
        reject: 'The database is healthy. Advancing expands impact and restarting destroys useful context. Choose the rollout and evidence controls.',
        guide: 'Pause automatic promotion, page the owner and attach the error trace, release manifest and configuration diff to the incident.',
        effect: 'Promotion paused. The diff shows a missing environment setting in r42.'
      },
      {
        phase: 'Rollback', signal: 'Change approval',
        evidence: [
          'Schema unchanged · r41 is compatible',
          'Owner approved traffic rollback to signed r41',
          'Queue has 128 pending orders · retries enabled'
        ],
        prompt: 'Which recovery plan minimizes risk to pending orders?',
        choices: ['Purge the queue and restart r42', 'Route traffic back to r41 and preserve the queue', 'Restore the database from last night'], answer: 1,
        hint: 'Choose the reversible change at the failing layer.',
        reject: 'The queued orders are valid. Purging them or restoring an older database risks losing accepted work.',
        guide: 'Confirm the signed stable revision and schema compatibility. Shift traffic to r41, drain the canary and preserve the pending queue and retry identifiers.',
        effect: 'All requests now use r41. Server errors fall to baseline.'
      },
      {
        phase: 'Validate', signal: 'Order processing',
        evidence: [
          'HTTP 5xx 0.1% · synthetic checkout passed',
          'Queue depth 128 → 42 · oldest age 6 min',
          'Exit criteria · queue empty and zero duplicate orders'
        ],
        prompt: 'Is the incident ready to close?',
        choices: ['Close because the API is healthy', 'Replay all 128 orders now', 'Keep monitoring and reconcile accepted order IDs'], answer: 2,
        hint: 'Compare the queue depth with the exit criteria.',
        reject: 'Forty-two orders are still pending. Replaying everything may create duplicate orders.',
        guide: 'Keep the incident open. Watch queue depth and oldest age, compare accepted IDs against completed orders and investigate any duplicates before closing.',
        effect: 'The backlog drains. All 128 order IDs reconcile exactly once.'
      },
      {
        phase: 'Handoff', signal: 'Closure review',
        evidence: [
          'Two observation windows stable · queue 0 · duplicates 0',
          'r42 still lacks the required setting',
          'Change owner requests a release recommendation'
        ],
        prompt: 'What should the handoff include?',
        choices: ['Record recovery evidence and block r42 until retested', 'Resume r42 because the queue is empty', 'Mark the original release successful'], answer: 0,
        hint: 'The stable version recovered. The failed revision has not been repaired.',
        reject: 'Reintroducing the unchanged canary would repeat the failure. Keep the failed release blocked.',
        guide: 'Attach rollback time, revision IDs, queue reconciliation and customer impact. Assign the configuration fix and require a passing canary before promotion.',
        effect: 'Recovery acknowledged. The defective release remains blocked.'
      }
    ]
  },
  {
    id: 'broken-settlement', name: 'Broken Settlement', level: 'Advanced', target: 20,
    role: 'Incident commander', objective: 'Reconcile an interrupted settlement batch and prevent duplicate transfers before resuming payouts.',
    result: 'Four unique settlements reconcile to €1,000. Both owners have signed off and processing has resumed.',
    steps: [
      {
        phase: 'Stop propagation', signal: 'Payments alert',
        evidence: [
          'Batch B17 · four transfers accepted · acknowledgements lost',
          'Retry worker scheduled · delivery state unknown',
          'Runbook permits a batch hold and read-only reconciliation'
        ],
        prompt: 'Select the two immediate controls for B17.',
        choices: ['Replay the full batch', 'Hold B17 and pause its retry worker', 'Delete the incomplete journal', 'Preserve the journal and request the bank statement'],
        answer: [1, 3],
        hint: 'An acknowledgement can be lost even after the bank posts a transfer.',
        reject: 'Replaying unknown deliveries risks double payment. Removing the journal prevents reconciliation.',
        guide: 'Place B17 on hold, suspend retries, notify finance and preserve the signed journal and external statement with collection timestamps.',
        effect: 'The worker confirms zero in-flight sends. Finance provides a signed statement.'
      },
      {
        phase: 'Reconcile', signal: 'Signed records · EUR',
        evidence: [
          'Journal     T81 100  |  T82 250  |  T83 350  |  T84 300',
          'Bank posted T84 300  |  T81 100  |  T83 350',
          'Cutoff and currency match · no fees'
        ],
        prompt: 'Enter the transaction ID absent from the bank statement.',
        answer: 'T82', placeholder: 'Transaction ID',
        hint: 'Compare unique IDs independent of row order.',
        reject: 'Check each journal ID against the posted set. An amount alone cannot identify the missing transfer.',
        guide: 'Match by immutable transaction ID and currency. T81, T83 and T84 are present. Flag T82 as an exception pending a bank-side status check.',
        effect: 'T82 is on the exception list. No transfer has been resubmitted.'
      },
      {
        phase: 'Quantify', signal: 'Reconciliation worksheet',
        evidence: [
          'Expected amount  €1,000',
          'Posted amounts   €300 + €100 + €350',
          'Control          Independent total required before repair'
        ],
        prompt: 'Calculate the outstanding amount in whole euros.',
        answer: '250', placeholder: 'Whole euros',
        hint: 'Subtract the sum of posted amounts from the expected total.',
        reject: 'The posted subtotal is €750. Report the difference from the expected total.',
        guide: 'Calculate €1,000 − €750 = €250. Verify that the discrepancy matches the amount on T82 and record it with the exception.',
        effect: 'Finance confirms a €250 difference. A delayed bank message arrives.'
      },
      {
        phase: 'Handle new evidence', signal: 'Bank status update',
        evidence: [
          'T82 · pending at the bank · settlement receipt not yet issued',
          'B17 retries paused · duplicate protection window expired',
          'Finance requests the fastest safe recovery'
        ],
        prompt: 'How do you respond to the delayed message?',
        choices: ['Keep the hold and obtain final bank status for T82', 'Send T82 again under a fresh ID', 'Mark T82 settled from the pending message'], answer: 0,
        hint: 'Pending is neither rejection nor confirmation.',
        reject: 'A second transfer could settle twice. A pending status cannot support a final ledger entry.',
        guide: 'Keep automated retries paused. Ask the bank liaison to verify T82 against the authoritative settlement record and retain the final receipt.',
        effect: 'The bank confirms T82 posted for €250. Its original receipt is now available.'
      },
      {
        phase: 'Repair', signal: 'Exception approval',
        evidence: [
          'Signed final receipt T82 · €250 · matched original reference',
          'Local ledger · T82 pending · three other entries settled',
          'Finance approved a status-only correction with audit history'
        ],
        prompt: 'Choose the two actions that reconcile the records without moving money.',
        choices: ['Issue a compensating transfer', 'Record the receipt against the original T82', 'Verify four unique IDs and both totals', 'Reset the entire batch to pending'],
        answer: [1, 2],
        hint: 'The bank already moved the money. Only the local acknowledgement is missing.',
        reject: 'Avoid any new transfer or full reset. Repair only the missing receipt and independently check the final batch.',
        guide: 'Attach the receipt using the original reference. Record the approved status change with an audit trail. Reconcile four unique IDs, €1,000 on each side and zero pending entries.',
        effect: 'All records match. A stale retry for T82 remains in the paused queue.'
      },
      {
        phase: 'Resume', signal: 'Return to service',
        evidence: [
          'T82 retry queued · already settled',
          'Policy requires finance and operations approval before restart',
          'Finance signed · operations ready to review the queue'
        ],
        prompt: 'How should the team release the hold?',
        choices: ['Start the worker now that totals match', 'Quarantine the stale retry, secure both approvals and observe the next batch', 'Delete the audit evidence and close'], answer: 1,
        hint: 'Check what the worker will send when it wakes up.',
        reject: 'The queued retry can duplicate a posted transfer. The required operations approval is still missing.',
        guide: 'Quarantine the stale retry with its audit reference. Confirm an empty B17 retry queue, obtain both approvals, resume under observation and verify the next batch for duplicate IDs.',
        effect: 'Operations signs off. The observed batch reconciles without duplicates.'
      }
    ]
  }
];
