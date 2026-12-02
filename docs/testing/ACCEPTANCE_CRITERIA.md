# Acceptance criteria

**Status:** Approved (2026-12-02). IDs (`AC-<phase>.<n>`) are referenced by the [roadmap](../roadmap/IMPLEMENTATION_ROADMAP.md). Every criterion must be verified by an **automated** test unless marked *(manual)*, and the test must run in CI against the real engine involved: Batfish in a service container from Phase 2, and the real PostgreSQL for queue, RLS and migration tests.

## 1. Global definition of done (every phase)

1. **End-to-end through the product:** API → engine → persisted run → UI/report. A feature whose UI exists but whose result is not engine-derived is not done.
2. **Consequence test:** at least one test in which a model or config change *flips* a verdict, asserting the witness (flow, path, interval or event chain).
3. **Honesty test:** at least one test in which an unsupported construct or missing input yields `UNKNOWN` or `NOT_EVALUATED`, never `PASS`.
4. **Envelope test:** responses contain revision IDs, engine versions, fidelity per check, assumptions and unknowns. The UI renders them adjacent to verdicts (Playwright assertion).
5. **Determinism test:** rerunning with identical inputs produces an identical result body (excluding run ID and timestamps).
6. **Reference cases** for any new fidelity claim are added under `tests/reference/` and pass.
7. **Security:** new routes and jobs are covered by the authorization matrix; new parsers have size and time limit tests.
8. **Documentation:** the fidelity matrix and the relevant specification documents are updated in the same PR.
9. **No fabricated data:** grep-based CI check that UI code has no hardcoded result values, sample metrics or random number generators outside test fixtures and seeded engines.
10. Marketing/demo artifacts (`website/`) are never accepted as evidence.

## 2. Phase criteria

### Phase 0: Trust baseline

| ID | Criterion |
|---|---|
| AC-0.1 | Audit probe A: a CSV retype of a host to `router` while a workload `runs_on` it is rejected atomically with an entity-level error. The project still round-trips through the design editor with HTTP 200. |
| AC-0.2 | A relationship CSV commit with a stale or missing revision returns 409 and leaves relationships unchanged. |
| AC-0.3 | Audit probe B: with 501 findings, the patch plan ranks all 501 and returns `a500` first by blast radius; `total = 501`. |
| AC-0.4 | Evidence precedence probe: an unknown asset version plus an exact package match yields status `candidate`, version `1.2`, with both observations listed. An advisory range `<2.0` is rejected at import with a clear message (until Phase 4 range support). |
| AC-0.5 | Historical overlay: after editing names, criticality and edges, a re-opened historical simulation shows the snapshot's names, criticality and edges in table and graph, after reload and in a fresh session (Playwright). |
| AC-0.6 | No response or UI contains the composite resilience `score`. Availability is reported with numerator, denominator and unit. |
| AC-0.7 | A one-asset custom incident emits no "dependent service degraded" event. A two-asset dependent case emits it naming the dependent. |
| AC-0.8 | Removed routes return 410 with an export link. F1 reference suite (3,024-case oracle) passes in CI. |

### Phase 1: Versioned model and change core

| ID | Criterion |
|---|---|
| AC-1.1 | Saving an unchanged model creates no new revision (same hash). Moving a node in the layout creates no new revision. |
| AC-1.2 | Concurrent branch updates: one succeeds, the other gets 409. No lost update across 50 concurrent attempts (PostgreSQL). |
| AC-1.3 | Every write entry point (UI, CSV, IaC, API, CLI) produces a change set. A direct DB inspection shows no model write outside change-set materialization. |
| AC-1.4 | Re-importing a Compose file with a removed `depends_on` (audit probe C) produces a change set with a `remove_requirement` op when the adapter is authoritative, and a warning otherwise. |
| AC-1.5 | Migration equivalence: all 10 example environments and the reference graphs migrate with zero affected-set mismatches over all single failures. |
| AC-1.6 | k-of-n: a 2-of-3 requirement stays up after one provider loss and goes down after two (audit P1 criterion). |
| AC-1.7 | Validation of a change that removes the second member of a redundancy group returns `FAIL` on `service.impact` and `spof.delta`, with the new SPOF as witness. The inverse change returns `PASS`. |
| AC-1.8 | An invariant `service_survives(payments, any_single)` fails on a revision with a mandatory single provider and passes after adding a redundant one. |
| AC-1.9 | A worker killed mid-job: the job is retried after lease expiry and completes exactly once (one run persisted). An idle worker cycle performs zero writes. |
| AC-1.10 | The validation report (JSON and HTML) shows verdict, fidelity, assumptions and unknowns on page 1, and the reproduction command reproduces an identical result body. |

### Phase 2: Network configuration analysis

| ID | Criterion |
|---|---|
| AC-2.1 | **UC-04 regression:** on reference topology `ref-fw-replacement`, a candidate rulebase containing an over-broad rule yields `policy.newly_permitted = FAIL` with witness `users → db tcp/5432` and the responsible rule name. A faithful migration yields `PASS`. |
| AC-2.2 | **UC-04 availability:** a candidate missing a rule for a declared required flow yields `policy.newly_denied_required = FAIL`, naming the flow. |
| AC-2.3 | **Honesty:** a rule using App-ID on a flow path yields `UNKNOWN` for affected flows, and the aggregate verdict is `UNKNOWN` (not `PASS`) without a waiver. |
| AC-2.4 | **UC-02:** on `ref-core-router`, replacing the router with a config missing one BGP neighbor yields `routing.sessions = FAIL` and a critical-prefix route diff. A correct config yields `PASS`. An incomplete interface map yields `interface_map.completeness = FAIL` before any Batfish call. |
| AC-2.5 | Invariant `deny internet → db` is violated by a candidate NAT/policy change, with a witness flow. |
| AC-2.6 | Parse coverage: injecting an unparseable line into an ACL stanza makes dependent checks `UNKNOWN`; injecting it into a banner stanza does not. |
| AC-2.7 | Redaction: canary secrets in fixture configs (each supported vendor) never appear in PostgreSQL, blobs, logs or Batfish snapshot files (automated scan). Redacted configs still parse with coverage unchanged. |
| AC-2.8 | Batfish is unreachable from API pods and from outside the deployment (Helm NetworkPolicy test in kind). |
| AC-2.9 | CLI: `cyberforge validate` exits 1 on AC-2.1's failing case, 0 on the passing case and 2 on AC-2.3's case. |
| AC-2.10 | Post-change verification: importing configs equal to the approved candidate marks the change `verified`. A one-line difference marks it `diverged` with the diff. |

### Phase 3: Service-flow coupling and resilience

| ID | Criterion |
|---|---|
| AC-3.1 | A firewall change denying a `FlowRequirement` makes the consuming business service `DOWN` in F1 with the cause chain `service ← app ← flow(app→db tcp/5432) denied by fw-1 rule X`. |
| AC-3.2 | An F2 `UNKNOWN` on a mandatory flow propagates `UNKNOWN` to the business service (three-valued). |
| AC-3.3 | **UC-09 network:** in a dual-path topology, single deactivation of each path device keeps the flow up. In a topology with a shared aggregation switch, that switch is reported as a network SPOF. Coverage counts are reported. |
| AC-3.4 | **UC-03:** removing VLAN 120 from one trunk yields `l2.vlan_path_consistency = FAIL` and a flow failure for hosts in VLAN 120. Spanning tree is listed as `NOT_EVALUATED`. |
| AC-3.5 | **UC-10:** two branches with identical business services produce a comparison with deltas. Branches with different services show "not comparable" with the reason and no delta. |
| AC-3.6 | Flow suggestions from observed evidence appear in a review queue and are never committed without approval. |

### Phase 4: Temporal engine

| ID | Criterion |
|---|---|
| AC-4.1 | Determinism: the same scenario and seed produce a byte-identical event log. A different seed changes only seeded elements. |
| AC-4.2 | Checkpoint at event N and resume equals an uninterrupted run. Branching from a checkpoint records the parent run. |
| AC-4.3 | **UC-05:** a 12-host fleet with 3 services (2-of-3, 1-of-2, mandatory) yields waves that never violate a requirement (checked per interval). Making it infeasible returns the minimal violating set. |
| AC-4.4 | **UC-05 versions:** deb, rpm, semver and pypi range fixtures classify affected/fixed correctly, including the audit's `<2.0` case. |
| AC-4.5 | **UC-06:** a firmware upgrade with injected `boot_loop` on an HA member yields an outage interval equal to the declared failover timer, then degraded redundancy until rollback completes. Every interval has a causal chain to the inject. |
| AC-4.6 | **UC-11:** two change sets each removing one of two paths are individually `PASS` and combined `FAIL`, reported as an interaction. Conflicting edits on the same attribute block composition. |
| AC-4.7 | Bounds: a scenario exceeding max events ends `INCOMPLETE` with coverage, not a crash. |

### Phase 5: DR validation

| ID | Criterion |
|---|---|
| AC-5.1 | A 60-min backup interval vs a 15-min RPO target yields `dr.rpo_achievable = FAIL` with the computed worst case. |
| AC-5.2 | A procedure critical path of 5 h vs a 4 h RTO yields `FAIL` with the critical path listed. |
| AC-5.3 | A backup server requiring the IdP located in the failed site yields `dr.circular_dependency = FAIL`. |
| AC-5.4 | All copies in the failed site yield `dr.copy_colocation = FAIL`. |
| AC-5.5 | The report says "plan-consistent" unless restore evidence newer than the freshness policy exists. Then it says "verified by evidence <id>, <date>". Stale evidence is shown as stale. |

### Phase 6: Security scenarios

| ID | Criterion |
|---|---|
| AC-6.1 | **UC-07:** lateral movement from `ws-042` to `srv-fin` succeeds when TCP/445 is reachable and credentials exist, and fails when a change set adds a blocking rule. Ground truth and events differ accordingly. |
| AC-6.2 | No EDR event is emitted from a host without an EDR control. No firewall log is emitted from a path without a logging firewall. |
| AC-6.3 | All events validate against the pinned OCSF schema version and carry simulation labels. |
| AC-6.4 | Analyst scoring is computed from run ground truth. Changing the topology changes the expected answers. |
| AC-6.5 | Exposure delta: a change opening internet access to a host with a KEV-listed affected package yields `exposure.delta = FAIL`. |
| AC-6.6 | SIEM export requires explicit confirmation and is audited. |

### Phase 7: Emulation

| ID | Criterion |
|---|---|
| AC-7.1 | F2 reference cases for FRR and one commercial or free NOS profile agree with F4 observations (sessions, RIB for critical prefixes, reachability probes). Disagreements block the profile's F2 claim. |
| AC-7.2 | Subgraph emulation completes within the TTL and is destroyed. Resource counts return to baseline. |
| AC-7.3 | The isolation probe shows no reachability from lab namespaces to platform networks or the internet. |
| AC-7.4 | Emulation results are labeled F4 "observed in emulation" in envelope and report. |

## 3. Reference case catalogue (created incrementally)

| ID | Topology | Used by |
|---|---|---|
| `ref-f1-oracle` | 48 random six-node graphs × 63 failure sets (from audit) | AC-0.8, AC-1.5 |
| `ref-fw-replacement` | 3 zones, 1 firewall (two vendor variants), 4 declared flows | AC-2.1–2.3, 2.5, 3.1 |
| `ref-core-router` | 2 core, 2 edge (BGP), OSPF core, FRR/EOS | AC-2.4, 7.1 |
| `ref-dual-path` | Dual-homed service via two aggregation paths, plus a shared-switch variant | AC-3.3, 4.6 |
| `ref-vlan-migration` | 4 access, 2 distribution, VLAN 120 | AC-3.4 |
| `ref-fleet-12` | 12 hosts, 3 services | AC-4.3 |
| `ref-ha-fw` | Active/passive firewall pair | AC-4.5 |
| `ref-dr-payments` | 2 sites, IdP, backup, ledger DB | AC-5.* |
| `ref-sec-finance` | Workstations, finance server, DC, firewall, EDR on a subset | AC-6.* |

## 4. Security and operations gates (Track O)

| ID | Criterion |
|---|---|
| AC-O.1 | Cross-tenant matrix: 2 tenants × {admin, editor, viewer, project-restricted, deprovisioned} × every v2 route and job type. All negative cases are denied, all positive cases allowed. A runtime role query without a tenant setting returns zero rows. |
| AC-O.2 | Redaction canaries (AC-2.7) per profile. |
| AC-O.3 | Audit reconstruction *(manual + automated export check)*: a second reader reconstructs an ACL change, a waiver and a denied action from exported events with request IDs. |
| AC-O.4 | Release: deployed digest equals the signed, scanned and approved digest. The SBOM is attached. |
| AC-O.5 | Platform DB backup restored to an independent instance. Counts and digests match. Measured RPO/RTO recorded against agreed targets. |
| AC-O.6 | Performance envelope report published on declared hardware (mixed load including analysis jobs). Claims in docs match the report. |
| AC-O.7 | Alerts fire in test for DB unavailability, pool exhaustion, a stalled worker, Batfish down and a failed retention sweep. |
