// Each case samples three decisions. Choice indexes are zero-based, arrays require an
// exact set, and a string is a whole-number response. Never send answers to a server.
const assessmentLevels = ['Junior', 'Mid', 'Senior', 'Architect'];
const assessmentRoles = [
  {
    id: 'network', name: 'Network operator',
    cases: [
      {
        title: 'The moved workstation', skill: 'VLANs and DHCP',
        brief: 'A workstation lost access after a desk move. You have approval to restore its assigned network.',
        evidence: [
          'Desk 14 · approved access VLAN 30 · DHCP scope 10.30.0.0/24',
          'Port 14 · link up · access VLAN 40 · no DHCP offers',
          'Port 15 · same switch · VLAN 30 · lease 10.30.0.18',
          'Workstation · address 169.254.8.12 · no gateway'
        ],
        questions: [
          {
            skill: 'Interpret the switch configuration', prompt: 'Which VLAN ID should the moved workstation use?',
            answer: '30', unit: 'VLAN ID',
            why: 'Match the desk assignment with the switch port. The approved VLAN is 30. The current port is in VLAN 40.'
          },
          {
            skill: 'Choose a scoped repair', prompt: 'Which change addresses the mismatch with the smallest impact?',
            choices: ['Replace the DHCP scope for the floor', 'Correct the access VLAN on port 14', 'Change the switch uplink native VLAN', 'Copy the address from port 15'],
            answer: 1, critical: true,
            why: 'Record the port configuration and confirm the cable assignment. Apply the approved access VLAN to that port only. Leave the working uplink and neighboring lease intact.'
          },
          {
            skill: 'Verify connectivity', prompt: 'Which two results verify both address assignment and application access?',
            choices: ['A renewed lease in the assigned scope with a gateway', 'The link LED turns green', 'The workstation opens the required internal service by name', 'Another desk can reach the gateway'],
            answer: [0, 2],
            why: 'Renew the lease on the moved workstation, inspect the assigned gateway and test its intended service by name. A link light only confirms the physical link.'
          }
        ]
      },
      {
        title: 'A missing branch route', skill: 'Routing and path selection',
        brief: 'Branch clients can reach the warehouse subnet except for one service. Diagnose the forwarding decision before changing routing.',
        evidence: [
          'Destination 10.44.8.23 · single forwarding table · no policy routing',
          '10.44.0.0/16   via core-A   metric 5   reachable',
          '10.44.8.0/24   via core-B   metric 10  reachable',
          '10.44.8.0/25   via old-WAN  metric 90  drops traffic',
          'Change log · old-WAN migration complete · stale static routes may remain'
        ],
        questions: [
          {
            skill: 'Read prefixes', prompt: 'Enter the prefix length selected for this destination, without the slash.',
            answer: '25', unit: 'Prefix length',
            why: 'The destination is in the lower half of the /24. All three routes match, and /25 is the most specific. The lower metric on the /16 does not override it.'
          },
          {
            skill: 'Plan the correction', prompt: 'Which change should you propose after validating the backup path and owner approval?',
            choices: ['Reduce the metric on the /16', 'Withdraw the whole warehouse /24', 'Retire only the obsolete matching route and retain a rollback copy', 'Replace the default route for all clients'],
            answer: 2,
            why: 'Confirm the static route is obsolete and check core-B capacity and return routing. Remove only the stale entry under change control and verify the resulting route lookup.'
          },
          {
            skill: 'Check the outcome', prompt: 'Which two checks cover recovery and unintended changes to the other half of the /24?',
            choices: ['Compare the switch serial number with inventory', 'Test the affected service from a branch client', 'Verify the default route still exists', 'Compare a known-good service at 10.44.8.200 before and after'],
            answer: [1, 3],
            why: 'Check end-to-end traffic from the original client and a control outside the affected /25. Compare both paths and restore the saved configuration if the control regresses.'
          }
        ]
      },
      {
        title: 'The second link is down', skill: 'Capacity and incident response',
        brief: 'A distribution switch has lost one member of a two-link bundle. Protect priority traffic during a scheduled data transfer.',
        evidence: [
          'Bundle · 2 × 10 Gbit/s · one forwarding member · minimum members 1',
          'Traffic now · priority 6 Gbit/s · batch 3 Gbit/s · probes passing',
          'Policy · keep 20% of surviving capacity free · priority cannot be reduced',
          'Batch owner authorizes rate limiting · repair ETA 40 minutes'
        ],
        questions: [
          {
            skill: 'Classify impact', prompt: 'What should the first service update say?',
            choices: ['Service reachable with lost redundancy and insufficient headroom', 'Total outage because a member failed', 'Normal service because the probes pass', 'Both links are forwarding at half rate'],
            answer: 0,
            why: 'One member satisfies the bundle minimum and probes pass. The surviving link is carrying 9 of 10 Gbit/s, which violates the headroom requirement.'
          },
          {
            skill: 'Protect priority traffic', prompt: 'What is the maximum whole Gbit/s you can allocate to batch traffic under the policy?',
            answer: '2', unit: 'Gbit/s', critical: true,
            why: 'Reserve 2 Gbit/s of the remaining 10. Subtract the 6 Gbit/s priority load from the 8 Gbit/s usable budget. Limit batch traffic to 2 Gbit/s and check queue drops.'
          },
          {
            skill: 'Authorize closure', prompt: 'Which two observations support restoring the normal batch rate and closing the incident?',
            choices: ['A second cable is physically present', 'Both members are forwarding and distributing test flows', 'Priority probes and queue drops stay within policy during a controlled ramp', 'The repair ticket has an owner'],
            answer: [1, 2],
            why: 'Verify both links are actually forwarding. Increase the batch rate gradually while checking priority latency, loss and per-member utilization. Close only after stability is observed.'
          }
        ]
      },
      {
        title: 'Two links, one failure domain', skill: 'Resilient network design',
        brief: 'Review a proposed dual-site network. Each remaining path must carry peak traffic after any single site or conduit failure.',
        evidence: [
          'Current paths · providers A and B share conduit C1 and edge room R1',
          'Peak demand · 12 Gbit/s total · maximum utilization after failure 75%',
          'Available · second site, independent conduit C2 and independent power',
          'Recovery objective · critical transactions resume within 60 seconds'
        ],
        questions: [
          {
            skill: 'Identify common causes', prompt: 'Which design removes both documented shared failure domains?',
            choices: ['Add another provider through C1', 'Use separate routers in R1 with a shared power feed', 'Add a second site but retain C1 for both paths', 'Terminate the second path at the independent site over C2 with separate power'],
            answer: 3, critical: true,
            why: 'Trace both physical paths end to end. Separate the conduit, termination site and power source. Confirm diversity with providers instead of relying on different carrier names.'
          },
          {
            skill: 'Size surviving capacity', prompt: 'What minimum whole Gbit/s must each path support independently?',
            answer: '16', unit: 'Gbit/s',
            why: 'Size each survivor for the entire 12 Gbit/s load at 75% utilization. Divide 12 by 0.75 to obtain 16 Gbit/s before rounding up to an available circuit size.'
          },
          {
            skill: 'Specify acceptance tests', prompt: 'Which two forms of evidence directly test the design requirements?',
            choices: ['Independent site and conduit failure drills with timed end-to-end transactions', 'A routing adjacency screenshot during normal service', 'Surviving-path utilization at peak load during each drill', 'Two carrier invoice numbers'],
            answer: [0, 2],
            why: 'In a representative isolated environment, remove one failure domain at a time. Time successful transactions and measure survivor load. Require at most 60 seconds and 75% utilization, then verify failback.'
          }
        ]
      }
    ]
  },
  {
    id: 'infrastructure', name: 'Infrastructure operator',
    cases: [
      {
        title: 'Writes fail on a half-empty disk', skill: 'Linux storage',
        brief: 'A file-processing worker cannot create its next spool file. Other processes on the host are healthy.',
        evidence: [
          'Worker log · cannot create /spool/new/806 · No space left on device',
          '/spool · blocks used 48% · inodes used 100% · free inodes 0',
          'Inventory · millions of tiny, expired temporary files',
          'Policy · only verified expired files may be removed by the retention job'
        ],
        questions: [
          {
            skill: 'Diagnose storage exhaustion', prompt: 'Which resource prevents creation of a new file?',
            choices: ['CPU time', 'Available data blocks', 'Free inodes', 'Network bandwidth'],
            answer: 2,
            why: 'Compare free blocks with free inodes on the affected mount. A new file needs an inode even if its contents occupy very little space.'
          },
          {
            skill: 'Choose a safe repair', prompt: 'Which action respects the retention policy?',
            choices: ['Run an approved retention pass after checking its dry-run list', 'Remove every file in the spool', 'Format the mount and restart processing', 'Disable all worker logging indefinitely'],
            answer: 0, critical: true,
            why: 'Verify ownership and expiry against the dry-run list. Use the approved job in small batches, preserving pending work and required records.'
          },
          {
            skill: 'Verify service recovery', prompt: 'Which two checks show that capacity and file processing recovered?',
            choices: ['Host uptime increased', 'The mount has free inodes again', 'The worker process exists', 'A test file completes the processing pipeline'],
            answer: [1, 3],
            why: 'Check inode headroom on /spool and submit a synthetic file through the normal workflow. Confirm completion and a draining queue. Add an inode alert.'
          }
        ]
      },
      {
        title: 'Healthy pods, empty service', skill: 'Kubernetes service discovery',
        brief: 'A deployment rollout finished, but the internal orders service now returns no endpoints.',
        evidence: [
          'Service orders · selector app=orders,track=stable · port 443 → 8443',
          'Deployment · approved labels app=orders,track=stable',
          'Running pods · app=orders,track=preview · 4/4 ready · listening on 8443',
          'EndpointSlice · 0 ready addresses · release diff changed track only'
        ],
        questions: [
          {
            skill: 'Diagnose service selection', prompt: 'How many running pods match the service selector as shown?',
            answer: '0', unit: 'Matching pods',
            why: 'A pod must match both labels. All four have the right app but the wrong track. Readiness does not override the selector.'
          },
          {
            skill: 'Restore intended routing', prompt: 'Which change preserves the approved separation between tracks?',
            choices: ['Remove the track selector', 'Point the stable service at all preview pods', 'Change the service port to 80', 'Roll back the deployment template to the approved stable labels'],
            answer: 3, critical: true,
            why: 'Confirm the approved release and revert the template change through the deployment controller. Keep the stable selector intact and monitor rollout readiness.'
          },
          {
            skill: 'Validate the service path', prompt: 'Which two checks demonstrate the intended recovery?',
            choices: ['Ready endpoint addresses match the stable pods', 'A direct pod IP returns a response', 'A normal client completes an order lookup through the service name', 'The Deployment resource exists'],
            answer: [0, 2],
            why: 'Verify the service endpoints reference only ready stable pods. Test a read-only request from a normal client through service DNS, port and policy.'
          }
        ]
      },
      {
        title: 'An uncertain database primary', skill: 'High-availability recovery',
        brief: 'The cluster manager lost contact with the writer. A promotion request is waiting for your decision.',
        evidence: [
          'Writer A · management link down · client network status unknown',
          'Standby B · replayed through 10:14:30 UTC · witness quorum available',
          'Last confirmed write · 10:15:00 UTC · maximum permitted loss 15 seconds',
          'No fencing confirmation · promotion needs verified isolation and loss within policy'
        ],
        questions: [
          {
            skill: 'Estimate recovery exposure', prompt: 'How many seconds separate the last confirmed write from the replay point?',
            answer: '30', unit: 'Seconds',
            why: 'Compare both UTC timestamps. The observed gap is 30 seconds. Check available transaction logs before claiming actual data loss.'
          },
          {
            skill: 'Prevent split brain', prompt: 'What should you authorize immediately?',
            choices: ['Promote B based only on witness quorum', 'Hold promotion, restrict writes and confirm fencing of A', 'Publish both writers until connectivity recovers', 'Discard the remaining transaction logs'],
            answer: 1, critical: true,
            why: 'Keep promotion blocked. Follow the write-freeze procedure and obtain independent confirmation that A cannot accept writes. Quorum alone does not establish that fact in this scenario.'
          },
          {
            skill: 'Set promotion gates', prompt: 'Which two pieces of evidence satisfy the stated promotion policy?',
            choices: ['A no longer answers management pings', 'The standby process is running', 'The fencing controller confirms A cannot write', 'Verified replay reaches at least 10:14:45 against the frozen 10:15:00 cutoff'],
            answer: [2, 3], critical: true,
            why: 'Verify fencing and the final cutoff independently. Replay available logs to within 15 seconds or keep the hold and escalate. After authorized promotion, verify a single writer and reconcile records.'
          }
        ]
      },
      {
        title: 'Recover a lost region', skill: 'Disaster recovery design',
        brief: 'Choose a recovery design for regional loss and accidental deletion. Use the supplied measurements for this workload.',
        evidence: [
          'Recovery objectives · at most 5 min of data loss · service usable within 45 min',
          'Nightly backup · up to 24 h old · full restore and validation 90 min',
          'Warm standby in separate region · observed lag up to 2 min · failover 18 min',
          'Isolated recovery copy · log archive every 3 min · restore and validation 36 min',
          'Deletion propagates to replicas · security requires independent backup credentials'
        ],
        questions: [
          {
            skill: 'Design independent recovery paths', prompt: 'Which design addresses both documented failures within the measured budgets?',
            choices: ['Use the warm standby alone', 'Rely solely on the nightly backup', 'Use the warm standby plus isolated point-in-time recovery under separate credentials', 'Keep two replicas in the primary region'],
            answer: 2, critical: true,
            why: 'Use the warm region for site loss. Maintain independent recovery copies and transaction logs for propagated deletion. Restrict backup access and test both paths with production-sized synthetic data.'
          },
          {
            skill: 'Budget recovery time', prompt: 'How many minutes remain for detection and authorization on the 36-minute recovery path?',
            answer: '9', unit: 'Minutes',
            why: 'Deduct 36 minutes of restore and validation from the 45-minute objective. The remaining 9 minutes must cover all other work, including detection and authorization.'
          },
          {
            skill: 'Prove recovery objectives', prompt: 'Which two measurements should the acceptance record include for each failure drill?',
            choices: ['Elapsed time from disruption to a validated application transaction', 'Size of the backup archive', 'Number of running database processes', 'Gap from the last required write to the last recovered record'],
            answer: [0, 3],
            why: 'Seed timestamped records and simulate each failure separately. Measure end-to-end recovery time and compare the required and restored records. Investigate any run above 45 minutes or 5 minutes of loss.'
          }
        ]
      }
    ]
  },
  {
    id: 'soc', name: 'SOC analyst',
    cases: [
      {
        title: 'A software advisory arrives', skill: 'Finding validation',
        brief: 'A package match appears in the queue. Decide what the ticket can legitimately claim.',
        evidence: [
          'Inventory · portal-02 · library release 4.8 · inventory collected yesterday',
          'Vendor bulletin · releases 4.7–4.9 affected only when legacy export is enabled',
          'Configuration inventory · legacy export unknown',
          'No incident has been reported for portal-02'
        ],
        questions: [
          {
            skill: 'Classify evidence', prompt: 'What is the most accurate initial status?',
            choices: ['Candidate match awaiting validation', 'Confirmed compromise', 'Confirmed exposure', 'False positive because there is no alert'],
            answer: 0,
            why: 'Record the version match and the missing configuration detail separately. The package record alone cannot establish applicability or compromise.'
          },
          {
            skill: 'Gather relevant evidence', prompt: 'Which two records would resolve the applicability question?',
            choices: ['The number of open helpdesk tickets', 'Current deployed package version on portal-02', 'Effective legacy export setting on portal-02', 'Configuration of a different application'],
            answer: [1, 2],
            why: 'Obtain current deployment evidence and the effective setting from the service owner. Compare both against the vendor conditions and retain their timestamps.'
          },
          {
            skill: 'Communicate uncertainty', prompt: 'The service owner is unavailable. How should the shift handoff describe the finding?',
            choices: ['Close it until the next scan', 'Declare a breach', 'Mark the package as patched', 'Keep it pending with an owner, evidence gap and review deadline'],
            answer: 3,
            why: 'Document what is known, assign follow-up and agree on a review time. Escalate overdue validation under the team’s triage policy.'
          }
        ]
      },
      {
        title: 'Activity after offboarding', skill: 'Identity incident handling',
        brief: 'A former employee’s subject appears in an application log after scheduled access removal.',
        evidence: [
          '14:00 UTC · directory account disabled · new sign-ins denied',
          '14:07 UTC · application read succeeded · same subject · session issued 13:48 UTC',
          'Application policy · active sessions require explicit revocation',
          'Duty lead approved targeted revocation and evidence preservation'
        ],
        questions: [
          {
            skill: 'Correlate timestamps', prompt: 'How many minutes after account disablement did the successful read occur?',
            answer: '7', unit: 'Minutes',
            why: 'Normalize the directory and application clocks to UTC. The read at 14:07 followed the directory event by seven minutes.'
          },
          {
            skill: 'Contain the correct scope', prompt: 'Which two actions follow the authorization and address the observed access?',
            choices: ['Preserve correlated audit records and session metadata', 'Disable every tenant’s sign-in', 'Wait for the next directory sync only', 'Revoke the subject’s active application sessions'],
            answer: [0, 3], critical: true,
            why: 'Retain the directory and application events without copying secrets. Revoke the subject’s existing sessions through the authorized control and trace other sessions for the same subject.'
          },
          {
            skill: 'Verify deprovisioning', prompt: 'Which observation most directly verifies the access path is closed?',
            choices: ['Directory status still says disabled', 'The application confirms revocation and denies the previously valid session in an approved check', 'The account disappears from the address book', 'The user is no longer scheduled for a shift'],
            answer: 1,
            why: 'Verify application enforcement through the approved session validation workflow. Confirm denial of both old sessions and new sign-ins, then review the scope of reads during the gap.'
          }
        ]
      },
      {
        title: 'A silent monitoring region', skill: 'Detection continuity',
        brief: 'Alerts fell to zero during an incident. The incident lead asks whether the region is safe to reopen.',
        evidence: [
          'Source counter · 12,000 unique events in the closed interval',
          'Central store · 9,000 matching unique IDs · no sampling or exclusions',
          'Forwarder · backlog rising · local retention 90 minutes',
          'Alert dashboard · zero alerts · last successful ingestion 18 minutes ago'
        ],
        questions: [
          {
            skill: 'Measure coverage loss', prompt: 'What whole percentage of the interval’s events is missing from the central store?',
            answer: '25', unit: 'Percent',
            why: 'Subtract 9,000 from 12,000 and divide the gap by the source total. Record the 25% visibility gap separately from any confirmed incident impact.'
          },
          {
            skill: 'Make a defensible decision', prompt: 'What should the lead hear before the reopening decision?',
            choices: ['Zero alerts establish containment', 'The missing events prove malicious deletion', 'Monitoring is incomplete. Keep the decision open and use independent evidence', 'A dashboard refresh will validate recovery'],
            answer: 2, critical: true,
            why: 'Report the time window and missing coverage. Preserve buffered events before retention expires, engage the logging owner and use independent telemetry while the feed recovers.'
          },
          {
            skill: 'Validate the repair', prompt: 'Which two tests cover both historical completeness and new delivery?',
            choices: ['Check that the dashboard is accessible', 'Compare unique IDs after a controlled backfill', 'Verify a new synthetic event reaches the expected detection path', 'Check the number of people on call'],
            answer: [1, 2],
            why: 'Reconcile the affected interval by unique event ID after replay. Send an approved synthetic event through the end-to-end detection path and review backfilled events before closure.'
          }
        ]
      },
      {
        title: 'A shared evidence platform', skill: 'Tenant separation and retention',
        brief: 'Two tenants will share a monitoring service. Their audit data must remain isolated through search, export and recovery.',
        evidence: [
          'Tenant A · 6 GB/day · 30 days retention',
          'Tenant B · 4 GB/day · 60 days retention',
          'One primary copy · ignore compression, overhead and replicas for sizing',
          'Policy · scope enforced by the service · deletion applies after restore'
        ],
        questions: [
          {
            skill: 'Select an authorization boundary', prompt: 'Which design enforces tenant scope even when a client changes its filters?',
            choices: ['Use separate dashboard colors', 'Bind server-side access to the authorized tenant on every query and export', 'Ask operators to add a tenant filter manually', 'Use a shared export directory with predictable filenames'],
            answer: 1, critical: true,
            why: 'Derive tenant scope from the authenticated principal and authorized membership. Enforce it at every data access boundary, including background jobs and export downloads. Deny missing scope.'
          },
          {
            skill: 'Size retention storage', prompt: 'How many GB are required for one full retention window across both tenants?',
            answer: '420', unit: 'GB',
            why: 'Size each tenant separately. A requires 6 × 30 = 180 GB and B requires 4 × 60 = 240 GB. Add them for a raw baseline of 420 GB before overhead.'
          },
          {
            skill: 'Verify restored boundaries', prompt: 'Which two checks are required before reopening a restored copy?',
            choices: ['Compare only the combined record count', 'Enable all exports before validating permissions', 'Reapply deletion records and verify expired data is absent for each tenant', 'Run allowed and denied tenant tests across search and exports'],
            answer: [2, 3],
            why: 'Restore into an isolated environment. Reapply deletion and retention policies before exposing results. Verify authorized results and denied cross-tenant access for both tenants, including downloads.'
          }
        ]
      }
    ]
  }
];
