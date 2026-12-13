# Acceptance criteria

**Status:** Proposed. Revised in the corrective review: explicit tests for corrected decisions (aggregation: AC-1.14–1.17, AC-1.22, AC-2.9; revision identity: AC-1.1, AC-1.11–1.13; keyed redaction: AC-2.7, AC-2.11–2.15); ACs added for every FR the traceability matrix found uncovered (REQUIREMENTS_TRACEABILITY §5 T1); internal phases renumbered (now "Increments"); criteria for reassessed capabilities. IDs `AC-<phase>.<n>` are referenced by the roadmap and the traceability matrix. Every criterion is verified by an **automated** test unless marked *(manual)*. Tests run in CI against the real engine involved: PostgreSQL for queue, RLS, revisions and migration; Batfish in a service container from Increment 2; the FRR/namespace harness for calibration.

**Execution status.** AC-0.1 – AC-0.8 are automated and pass (2026-12-12; [Increment 0 results](../reviews/phase-5/INCREMENT_0_RESULTS.md); AC-0.8's 410 stage is tested and takes effect in release N+1). Project Phase 4 evidence for other criteria is in its [results record](../reviews/phase-4/PHASE_4_RESULTS.md). The other criteria are specifications for future tests. The only tests executed in this review are the existing suite (ARCHITECTURE_REVIEW_RESOLUTION §5).

## 1. Global definition of done

1. End to end through the product (API → engine → persisted run → UI/report). A UI without an engine-derived result is not done.
2. **Consequence test:** a change or inject flips a verdict or state, and the test asserts the witness.
3. **Honesty test:** unsupported input or a missing engine yields `UNKNOWN`/`NOT_EVALUATED`, and the aggregate is not `PASS`.
4. **Envelope test:** `revision_id`, `manifest_id`, engine versions, fidelity per check, assumptions, unknowns and not-evaluated items are present and rendered next to verdicts (Playwright).
5. **Determinism test:** identical inputs → identical result body (excluding run ID and timestamps).
6. Reference cases exist and pass for every new fidelity claim.
7. Security: authorization matrix covers new routes and jobs; new parsers have limit tests.
8. Specification documents updated in the same PR.
9. **No fabricated data:** CI check that UI code contains no hardcoded result values, sample metrics or unseeded randomness.
10. Marketing/demo artifacts are never acceptance evidence.
11. **No claim without an artifact:** any statement that a spike, calibration or approval occurred links to its recorded result.

## 2. Increment criteria

### Increment 0: Trust baseline

| ID | Criterion |
|---|---|
| AC-0.1 | Audit probe A: CSV retype of a host to `router` while a workload `runs_on` it is rejected atomically with an entity-level error. The project round-trips through the editor with 200. |
| AC-0.2 | Relationship CSV commit with a stale or missing revision → 409, unchanged. |
| AC-0.3 | Audit probe B: 501 findings ranked fully; `a500` first by blast radius; `total = 501`. |
| AC-0.4 | Unknown asset version plus exact package match → `candidate`, version `1.2`, both observations listed. Range `<2.0` rejected at import until Increment 3. |
| AC-0.5 | A historical simulation shows the snapshot's names, criticality and edges after edits, reload and a fresh session (Playwright). |
| AC-0.6 | No composite `score`; availability reported with numerator, denominator and unit. |
| AC-0.7 | A one-asset custom incident emits no "dependent degraded" event; a two-asset dependent case names the dependent. |
| AC-0.8 | Removed routes → 410 with an export link; F1 reference suite (3,024 cases) green. |

### Increment 1: Unified model, change core, simulation core

| ID | Criterion |
|---|---|
| AC-1.1 | **No-op rule:** saving an unchanged model, or moving a layout node, creates no revision and no manifest (`empty-change-set`). |
| AC-1.2 | 50 concurrent branch updates against one head: exactly one succeeds per head; others get 409; no lost update (PostgreSQL). |
| AC-1.3 | Every write entry point produces a change set; no model write occurs outside materialization (DB trigger audit in test). |
| AC-1.4 | Re-importing Compose without a `depends_on` yields `remove_requirement` with authority, or a warning without it. |
| AC-1.5 | Migration equivalence: 10 examples plus reference graphs, zero affected-set mismatches over all single failures. Legacy snapshots map to a linear revision chain sharing manifests where content is identical. |
| AC-1.6 | 2-of-3 requirement: up after one loss, down after two. |
| AC-1.7 | Removing the second member of a redundancy group: `service.impact` and `spof.delta` `FAIL` with witness; inverse change `PASS`. |
| AC-1.8 | Invariant `service_survives(payments, any_single)` fails with a single mandatory provider and passes with a redundant one. |
| AC-1.9 | Worker killed mid-job → retry after lease expiry; exactly one run persisted. An idle cycle performs zero writes. |
| AC-1.10 | Report page 1 shows aggregate verdict, approval/risk state, fidelity, assumptions, unknowns and not-evaluated items. The reproduction command reproduces an identical body. |
| AC-1.11 | **A → B → A:** applying change sets that return to content A yields three revisions (r1→r2→r3) and two manifests (`r3.manifest_id == r1.manifest_id`); r3's parent is r2; the ancestry graph is acyclic; r1 is unmodified (row-level checksum before and after). |
| AC-1.12 | **Immutability and integrity:** the runtime DB role cannot `UPDATE` or `DELETE` `revisions` (permission error). Directly tampering with a revision row as superuser in the test is detected by digest-chain verification (`verify_history` reports the first broken link). |
| AC-1.13 | **Content vs history in runs:** two revisions with the same manifest reuse the engine cache (cache hit recorded); each run's envelope carries its own `revision_id` and the shared `manifest_id`. |
| AC-1.14 | **Aggregation truth table:** a property test over all assignments of {PASS, FAIL, UNKNOWN, NOT_EVALUATED, NOT_APPLICABLE} to 1–6 gating checks and 0–3 non-gating checks asserts SIMULATION_FIDELITY §5.2 exactly. In particular, `PASS` occurs only when every gating check is PASS/NOT_APPLICABLE and at least one is PASS, and any gating `NOT_EVALUATED` without a gating `FAIL` gives `INCOMPLETE`. |
| AC-1.15 | **Engine missing:** on the developer profile (no Batfish), validating a change that edits a device config with `network-change@1` and `allow_incomplete=true` → aggregate `INCOMPLETE`, with `reachability.declared_flows` listed `NOT_EVALUATED (engine not available)`; the CLI exits `3`. |
| AC-1.16 | **Preflight:** the same request without `allow_incomplete` → `422 profile-not-runnable` listing the missing engine and capabilities; no job enqueued. A device on a generic profile in scope gives the same result. |
| AC-1.17 | **Risk acceptance:** requires `change:accept-risk` (403 otherwise). The verdict is unchanged in API, report, export, webhook and CLI output. Forbidden for `FAIL` on a `critical` invariant (422). Expiry enforced. Audited with request and run IDs. |
| AC-1.18 | Kernel determinism: same scenario and seed → byte-identical event log; a different seed changes only seeded elements. |
| AC-1.19 | Checkpoint at event N and resume equals an uninterrupted run; branch-from-checkpoint records the parent run. Bounds exceeded → `INCOMPLETE` with coverage. |
| AC-1.20 | **UC-06 (F3):** HA pair, firmware upgrade on member A with injected `boot_loop` → outage interval equals the declared failover timer, then degraded redundancy until rollback completes; every interval has a causal chain to the inject. |
| AC-1.21 | **Engine contract:** a fake engine registered for a new capability answers a check in a profile with no change to model schemas or API routes (diff check); conformance suite green; with the fake engine unregistered, preflight reports the capability as missing. |
| AC-1.22 | **Conservative scoping:** a change touching only a host's package makes network-scoped checks `NOT_APPLICABLE` (reason listed). A change modifying any `Interface`, `Vlan`, `Zone` or device config makes them applicable. A profile whose gating checks are all `NOT_APPLICABLE` aggregates to `INCOMPLETE`. |
| AC-1.23 | **Workbench (UC-S):** a custom scenario runs from the UI; timeline, service intervals and causal chains render from the run's revision; pause, step, checkpoint, branch and compare work (Playwright). |
| AC-1.24 | **Provenance:** attributes imported from two adapters and edited by a user keep per-attribute-group provenance through change sets, diffs and exports. |
| AC-1.25 | **Retention:** pruning removes only manifests and entity versions not referenced by any revision, run, change set or branch; a referenced manifest survives a prune. |
| AC-1.26 | **Webhooks:** validation completed, invariant violated and change-state transitions are delivered signed, with the envelope's run, revision and manifest IDs; retry and lease semantics verified with a test receiver. |
| AC-1.27 | **Audit:** each mutation, risk acceptance and denied action records request ID, actor, tenant, and entity, change-set, revision and run IDs where applicable; the runtime role cannot update or delete audit rows. |
| AC-1.28 | **Stale changes:** moving the base branch head after approval marks the change `stale`; recording is blocked until rebase and revalidation. |
| AC-1.29 | **Admission control:** inputs beyond the declared size envelope are rejected before commit with explicit limits; no accepted model becomes uneditable or unanalysable (closes audit D2). |
| AC-1.30 | **Accessibility:** automated axe-core checks report zero serious or critical violations on the Workbench, change editor and report views; a keyboard-only walkthrough is recorded *(manual)*. |
| AC-1.31 | **Tenant-scoped content addressing (F-01):** identical content imported into tenants A and B creates one row per tenant; under tenant A's RLS context, B's row is invisible; A's insert never raises or waits on a conflict caused by B (verified by concurrent inserts with identical content and a check that no cross-tenant lock or unique violation occurs). |
| AC-1.32 | **Cache correctness (F-02):** identical manifests in two tenants produce no cache hit across tenants; within a tenant, changing a vendor-profile version, an assumption override, the seed or the engine digest causes a miss; an unchanged input set produces a hit recorded in `envelope.cache_hits`. |
| AC-1.33 | **GC safety (F-04):** a stress test interleaving 200 materializations that deduplicate onto existing content with continuous GC sweeps ends with zero dangling references (every manifest entry, revision and run resolves) and collects only objects that are unreferenced and older than the grace period. |
| AC-1.34 | **Materialization atomicity and idempotency (F-05):** killing the worker at each step (after blob upload, mid-transaction, before settle) leaves either no revision or exactly one complete revision; retrying with the same idempotency key returns the same revision ID; the branch CAS happens in the same transaction as the revision insert. |
| AC-1.35 | **Partial coverage (F-07):** with a budget that lets an SPOF sweep cover 60 of 100 entities and no violation found, the gating check is `NOT_EVALUATED (partial 60/100)` and the aggregate `INCOMPLETE`; with a violation among the first 60, it is `FAIL` with a witness. |
| AC-1.36 | **Cancellation (F-08):** cancelling a running validation persists completed checks, marks the rest `NOT_EVALUATED (cancelled)`, sets the run state to `cancelled` and the aggregate to `INCOMPLETE` (or `FAIL` if a gating FAIL already exists); a cancelled scenario writes a final checkpoint. |
| AC-1.37 | **Run pinning (F-09):** upgrading an engine's registered version while a run is in progress does not change the versions used by that run; the envelope lists the pinned versions; no aggregate combines results from different manifests or engine versions. |
| AC-1.38 | **Engine failure mapping (F-10):** fault injection on the fake engine (crash, OOM simulation, timeout, unavailable) yields `NOT_EVALUATED (engine-failure: …)` for its checks and `INCOMPLETE` if gating, never `PASS` and never `UNKNOWN`. |
| AC-1.39 | **Manual creation (FR-117):** a user builds a 6-entity topology from scratch in the Workbench; each edit is a draft change-set op; invalid placements are rejected with entity-level messages before commit (Playwright). |
| AC-1.40 | **Replay (FR-119):** replaying a completed scenario with its pinned inputs yields a byte-identical event log; if a pinned engine version is not installed, replay is refused with that reason. |
| AC-1.41 | **Run comparison (FR-121):** comparing two runs of the same scenario on two revisions shows differing service intervals and verdicts with the causing entity changes; runs on non-comparable denominators show "not comparable". |
| AC-1.42 | **Troubleshooting (FR-122):** from any `DOWN` service in a run, the UI navigates the cause chain to the injecting event and the entity versions (with provenance) involved, in at most three interactions (Playwright). |
| AC-1.43 | **Identity dependencies (FR-126):** two domain controllers as a 1-of-2 requirement for authentication: losing one keeps dependents up; losing both takes down every application that requires the directory. |
| AC-1.44 | **Virtualization placement (FR-129):** VMs with declared anti-affinity across 3 hypervisors as `RunsOn(k=1)`: one host failure keeps the service up; a declared anti-affinity violation is reported by F0 lint. |
| AC-1.45 | **Single terminal state (Project Phase 3.1, ENG-01):** the verdict truth table in `tests/fixtures/phase3_1/verdict_truth_table.json` (T01 – T22: cancellation, missing, late, partial, conflicting, duplicate and witness-less results, empty and all-`NOT_APPLICABLE` plans, system error) holds for the product aggregator; 25 concurrent cancel/finalize races on PostgreSQL each leave exactly one terminal record; API, CLI exit code, report, export and webhook all equal the sealed record. *(Project Phase 3.2)* A malformed, unknown or missing verdict (e.g. `TYPO`, null, a lower-case or padded string) is rejected before storage, and a corrupted stored result can never produce `PASS` or exit code 0. An unproved exemption, malformed counts or a denominator that differs from the sealed plan cannot yield success on any projection. |
| AC-1.46 | **Generation fencing (Project Phase 3.1, DATA-02):** on PostgreSQL, a worker whose lease expired and whose job was re-claimed can publish no check result, run event, intermediate artifact, cache entry, outbox effect or seal; an identical replay is idempotent; a different payload under the same logical identity is recorded as a conflict and yields `NOT_EVALUATED (conflict)`; no write is accepted after the seal. *(Project Phase 3.2)* A worker of run A can publish no result, event or effect into run B and cannot seal run B; missing jobs, missing runs and unauthenticated requests change nothing. Publication racing cancellation and finalization under controlled interleavings on PostgreSQL ends without deadlock, lost committed result, stale publication or second terminal record. |
| AC-1.47 | **Conservative flow universe (Project Phase 3.1, NET-01):** for the transit-change cases in `tests/fixtures/phase3_1/flow_scope_cases.json` (N1 – N4), the evaluated universe contains every required and prohibited flow in baseline and candidate, so a flow broken by a transit firewall, router, interface, link or route change yields `FAIL`, never `NOT_APPLICABLE`; a pruning request without a superset proof is refused. |
| AC-1.48 | **Effective-state binding (Project Phase 3.1, SIM-01):** in the single-path link-cut timeline of `tests/fixtures/phase3_1/simulation_timelines.json`, the flow and service are `DOWN` for [10, 20) and `UP` elsewhere; with the answer for the failed state withheld they are `NOT_EVALUATED` for [10, 20), never `UP`; a result for another effective-state digest, or one arriving after its epoch is sealed, is rejected and logged; a write by a non-owner of a fact ends the run `ERROR`. Cold, warm and delayed runs distinguish UNKNOWN connectivity from a proven usable provider. Corrupt cached answers are rejected. A redundant service needs its declared quorum of proven providers. |
| AC-1.49 | **Causal replay equivalence (Project Phase 3.1, SIM-01):** the canonical log of a cold run, a warm-cache run, a checkpoint/resume run and a run with permuted same-instant inputs is byte-identical; resume with a different engine generation or manifest is refused. |
| AC-1.50 | **Asset identity (Project Phase 3.1, DOM-01):** records with identical display names from different sources or source instances remain distinct assets and are reported as name collisions; a record without a native ID is queued for review; re-importing the same records changes nothing; a hardware replacement with a complete port map keeps `asset_id`, links and evidence history, the state at any past instant is reconstructible, and a replacement with an unmapped linked interface is refused (`tests/fixtures/phase3_1/inventory_cases.json`). |
| AC-1.51 | **Partial imports never delete (Project Phase 3.1, DOM-02):** for import batches I1 – I6 in `tests/fixtures/phase3_1/inventory_cases.json`, a timed-out, paginated or otherwise `PARTIAL` collection proposes no deletion (absent entities become `unobserved`); repeated partial batches do not accumulate into a deletion; only a complete scoped collection by an authoritative source or an explicit tombstone proposes `delete_entity`, as a change-set operation that still needs approval. Overlapping page IDs, duplicate source records and mixed snapshots withhold absence-based proposals. A tombstone must match the source, ID and authorized scope. |
| AC-1.52 | **Running versus installed software (Project Phase 3.1, DOM-03):** for hosts H1 – H4 in `tests/fixtures/phase3_1/inventory_cases.json`, exposure is computed on the active (booted) kernel: fixed kernel installed but old kernel running is `VULNERABLE`; no observation after the latest reboot is `UNKNOWN`; a fallback to the previous image records `rollback` and the previous active version; quorum counts only `OK` health. |
| AC-1.53 | **Pinned storage (Project Phase 3.1, DATA-01):** content-addressed objects are keyed by workspace and cannot be bound from another workspace; with destructive GC disabled the collector only reports; with the gated sweep enabled in a test build, concurrent binders and the collector leave every pinned object readable, and deleting one workspace leaves another workspace's identical object readable. |
| AC-1.54 | **Approval binding (Project Phase 3.1, ENG-01):** an approval or risk acceptance is refused for a run that is not sealed, records the binding tuple of CHANGE_VALIDATION §1.2, and becomes `stale` when any element of the tuple changes. |

### Increment 2: Network configuration analysis

| ID | Criterion |
|---|---|
| AC-2.1 | **UC-04 regression:** on `ref-fw-replacement`, an over-broad candidate rule gives `policy.newly_permitted = FAIL` with witness `users → db tcp/5432` and the rule name; a faithful migration gives `PASS` (aggregate `PASS`). |
| AC-2.2 | A missing rule for a declared required flow gives `policy.newly_denied_required = FAIL` naming the flow. |
| AC-2.3 | App-ID rule on the path → affected flows `UNKNOWN`, aggregate `UNKNOWN` (never `PASS`). |
| AC-2.4 | **UC-02:** a missing BGP neighbour → `routing.sessions = FAIL` plus a critical-prefix diff; a correct config → `PASS`; an incomplete interface map → `interface_map.completeness = FAIL` before any Batfish call. |
| AC-2.5 | Invariant `deny internet → db` violated by a candidate NAT/policy change, with a witness. |
| AC-2.6 | An unparseable ACL line makes dependent checks `UNKNOWN`; a banner line does not. |
| AC-2.7 | **Canaries:** canary secrets in fixture configs for each profile never appear in PostgreSQL, blobs, logs, Batfish snapshot files or job payloads (automated scan); redacted configs parse with unchanged coverage. |
| AC-2.8 | Batfish unreachable from API pods and from outside (kind + NetworkPolicy test). |
| AC-2.9 | CLI exit codes: AC-2.1 failing case → 1; passing → 0; AC-2.3 → 2; a path through a generic-profile device with `--allow-incomplete` → 3; no flag maps a non-PASS to 0. |
| AC-2.10 | Post-change import equal to the candidate manifest → `verified`; a one-line difference → `diverged` with the diff. |
| AC-2.11 | **Dictionary resistance:** given a full DB dump and blob store **without** the redaction KEK, a test attacker with a dictionary containing the true SNMP community and PSK cannot match any token, using SHA-256, SHA-256-prefix, or HMAC with any value present in DB or blobs as the key. The same attacker with the unwrapped key *does* match (positive control proving the test's validity). |
| AC-2.12 | **Equality semantics:** the same secret in two configs of one workspace and epoch → identical tokens; the same secret in two workspaces → different tokens; different secrets → different tokens. |
| AC-2.13 | **Key separation:** the API process has no code path, environment variable, mount or DB grant that yields an unwrapped redaction key (static check plus runtime probe). The redaction KEK differs from the data KEK. Every unwrap emits an audit event with workspace, epoch and job. |
| AC-2.14 | **Rotation:** after rotation, new imports use epoch k+1 tokens; a secret-equality check spanning epochs returns `UNKNOWN` with reason `different redaction epochs`. |
| AC-2.15 | **Crypto-shredding:** after workspace deletion, its wrapped keys are destroyed; a retained redacted config can no longer be re-linked (no key exists for its epoch). |
| AC-2.16 | **L2 domains:** pruning VLAN 120 from one trunk → `l2.vlan_path_consistency = FAIL` and `l2.domain_split` witness (the trunk); native mismatch detected; STP listed `NOT_EVALUATED` (non-gating in `network-change@1`). |
| AC-2.17 | **Calibration:** F2 results on the FRR reference topologies match the harness observations (sessions, critical RIB entries, reachability probes); a deliberately mismatching reference blocks the profile's F2 claim in CI. |
| AC-2.18 | **Spike artifact:** ADR-0004 links recorded S1–S5 results (inputs, outputs, measurements, maintenance evidence) and the go/no-go decision *(manual review plus link check)*. |
| AC-2.19 | **NetBox import:** a NetBox export fixture yields devices, interfaces, VLANs, prefixes and cables with matching counts; re-import yields an empty change set. |
| AC-2.20 | **Topology scale:** a 2,000-node revision renders with filtering in the UI within the published budget (measured, recorded); overlays reference the run's revision. |
| AC-2.21 | **Air-gapped:** single-node install with all egress blocked completes config import (file-based KEK), validation and report. |
| AC-2.22 | **Batfish snapshot isolation (F-03):** identical configs uploaded by two tenants produce two distinct snapshots with unrelated random names; a worker job for tenant A cannot resolve tenant B's snapshot through the adapter; snapshots are deleted after the run unless retained in tenant A's cache. |
| AC-2.23 | **Leakage controls (F-12):** canary strings planted in configs, entity names and report bodies never appear in application logs, traces or metric labels during import, validation and export; export URLs expire within 15 minutes and are rejected for another tenant's principal; webhook bodies contain IDs and verdicts only. |
| AC-2.24 | **Untrusted upload limits (F-15):** a zip bomb, an archive with `..` or symlinks, an over-count file archive and an oversized config are each rejected with a specific error; a pathological config that exceeds the per-job Batfish time limit yields `NOT_EVALUATED (engine-failure)` without delaying another tenant's job beyond its own queue position. |
| AC-2.25 | **Interactive configuration (FR-118):** editing a device config in the Workbench creates an `edit_config` op; saving shows parse coverage and F2 feedback when Batfish is deployed, and `NOT_EVALUATED (engine not available)` when it is not. |
| AC-2.26 | **In-scenario change (FR-123):** an `apply_change_set` inject at t=10 min removing a firewall rule changes the affected flow's verdict from that time, visible as a new interval with the change set as cause. |
| AC-2.27 | **IPAM (FR-125):** overlapping prefixes in the same VRF, a duplicate IP address and a prefix above a declared utilization threshold are each reported with entity references. |
| AC-2.28 | **OT reachability invariant (FR-127):** invariant "no Modbus/TCP (502) from Purdue level ≥ 3 to level ≤ 1" fails on a candidate that opens that path, with a witness flow, and passes otherwise. |
| AC-2.29 | **Canonical redaction tokens (Project Phase 3.1, SEC-04):** the product redactor reproduces every vector in `tests/fixtures/phase3_1/redaction_vectors.json` (computed with OpenSSL and coreutils); the parser rejects every listed non-canonical token; token comparisons return `EQUAL`, `DIFFERENT` or `INCOMPARABLE` as listed; secrets are not normalized. |

### Increment 3: Service coupling, fleet and multi-change (MVP end)

| ID | Criterion |
|---|---|
| AC-3.1 | A firewall change denying a `FlowRequirement` makes the business service `DOWN` with the full cause chain. |
| AC-3.2 | F2 `UNKNOWN` on a mandatory flow → service `UNKNOWN`. |
| AC-3.3 | Network SPOF: dual path survives single deactivations; the shared aggregation switch is reported; coverage counts shown. |
| AC-3.4 | **UC-03:** a structured VLAN move rendered for EOS/IOS breaks one host's flow when a trunk misses the VLAN (`FAIL`), and passes when fixed. |
| AC-3.5 | **UC-10:** comparable branches show deltas; non-comparable branches show the reason and no delta. |
| AC-3.6 | Flow suggestions are queued for review and never auto-committed. |
| AC-3.7 | **UC-05:** fleet-12 waves never violate a requirement in any interval; an infeasible variant returns the minimal violating set. |
| AC-3.8 | deb, rpm, semver and pypi range fixtures classify correctly, including `<2.0`. |
| AC-3.9 | **UC-11:** two changes each removing one of two paths: individually `PASS`, combined `FAIL`, reported as an interaction; conflicting edits block composition. |
| AC-3.10 | A change opening internet access to a host with a KEV-listed affected package → `exposure.delta = FAIL`. |
| AC-3.11 | An ACL change blocking the DHCP relay path → `dns_dhcp.reachability = FAIL` for the VLAN's DHCP consumers. |
| AC-3.12 | Replacement hardware with too few 25G ports for mapped interfaces → `hardware.port_fit = FAIL`. |
| AC-3.13 | **Ansible facts:** a facts fixture populates OS, kernel and packages for hosts; re-import is idempotent; packages feed AC-3.7 waves. |
| AC-3.14 | **Cloud/hybrid import, F1 (FR-124):** a Terraform plan containing a VPC, subnets, security groups and a VPN gateway linked to an on-prem router yields cloud entities and a `HybridLink`; losing the VPN gateway takes down on-prem consumers of cloud-hosted services in F1. F2 cloud checks report `NOT_EVALUATED` until a cloud-capable engine is registered. |

### Increment 4: Resilience, capacity, cost, compatibility

| ID | Criterion |
|---|---|
| AC-4.1 | 60-min backups vs 15-min RPO → `dr.rpo_achievable = FAIL` with the computed worst case. |
| AC-4.2 | Critical path 5 h vs RTO 4 h → `FAIL` listing the path. |
| AC-4.3 | Backup server authenticating via the IdP in the failed site → `dr.circular_dependency = FAIL`. |
| AC-4.4 | All copies in the failed site → `dr.copy_colocation = FAIL`. |
| AC-4.5 | "Plan-consistent" unless fresh restore evidence exists; stale evidence shown as stale. |
| AC-4.6 | Declared demands: losing agg-1 drives core-1↔agg-2 to an analytically computed 132% → `capacity.link_utilization = FAIL` with the failure case; assumptions listed. |
| AC-4.7 | Host failure where survivors lack declared RAM → `capacity.compute_n_plus_k = FAIL`. |
| AC-4.8 | Cost comparison shows declared totals, labelled declared; different denominators → "not comparable". |
| AC-4.9 | A kernel update violating `kernel>=5.15` (or a declared library range) → `compatibility.declared_constraints = FAIL`. |
| AC-4.10 | A path latency sum exceeding the declared budget → `latency.path_budget = FAIL`, inputs listed as declared. |
| AC-4.11 | **F5 compatibility evidence:** an imported customer test result (pass/fail, date, artifact) attaches to `compatibility.declared_constraints` as `observed` evidence with freshness; stale evidence is shown as stale. |

### Increment 5: L2 control plane and service behaviour

| ID | Criterion |
|---|---|
| AC-5.1 | STP root and port roles for the 802.1D/RSTP/MSTP reference topologies match Linux bridge/mstpd observations in the harness. |
| AC-5.2 | A bridge-priority change moves the root; invariant `core-root-bridge` → `FAIL`. |
| AC-5.3 | A topology with STP disabled on one switch yields a loop witness; the "STP failure" variant is reported for an otherwise loop-free design. |
| AC-5.4 | A firewall change making a forwarder unreachable → `dns.resolution = FAIL` for clients in the affected zone; results match a real Unbound/BIND reference run. |
| AC-5.5 | An endpoint group of 600 in a /23 scope with 500 usable leases → `dhcp.scope_capacity = FAIL`. |
| AC-5.6 | A host listener reachable from an untrusted zone after a host-firewall change → `host.listener_reachability = FAIL` (supported host models only; otherwise `NOT_EVALUATED`). |
| AC-5.7 | **Cloud F2 (conditional on spike S5, FR-124):** for AWS VPC reference configurations, security-group and route-table reachability results match a hand-computed oracle. If S5 shows the capability is unavailable, this criterion is replaced by a recorded `NOT_EVALUATED` behaviour test and the capability is re-planned. |

### Increment 6: Cyber defence

| ID | Criterion |
|---|---|
| AC-6.1 | **UC-07:** lateral movement succeeds with TCP/445 reachable and credentials present, and fails after a blocking change; ground truth and events differ accordingly. |
| AC-6.2 | No EDR event from a host without EDR; no firewall log from a path without a logging firewall. |
| AC-6.3 | Events validate against the pinned OCSF version and carry simulation labels. |
| AC-6.4 | Analyst scoring is computed from run ground truth; topology changes change the expected answers. |
| AC-6.5 | A path not traversing any IDS sensor is reported by `ids.sensor_coverage`. |
| AC-6.6 | SIEM export requires confirmation and is audited. |
| AC-6.7 | A 10,000-seat endpoint group runs a scenario within bounds without per-seat entities. |
| AC-6.8 | **Sigma:** a rule for the executed technique matches synthetic events when the telemetry source exists, does not match when the EDR control is absent, and the coverage report lists both outcomes. |
| AC-6.9 | **Incident response actions (FR-128):** during a security scenario, applying "isolate host" and "disable account" as change-set ops at time t stops subsequent adversary steps that depend on them; the incident timeline shows the actions and their effects causally. |

### Increment 7: Professional training

| ID | Criterion |
|---|---|
| AC-7.1 | Exercise objectives are evaluated on simulation state; changing the template topology changes the outcome for the same trainee actions. |
| AC-7.2 | Trainee actions are audited change-set or investigation operations, replayable; the debrief shows causal chains. |
| AC-7.3 | Instructor-only controls (inject, pause, reveal) enforced by role. |
| AC-7.4 | Frozen teams, learning paths and competency records migrate with counts preserved. |
| AC-7.5 | **Critical-infrastructure exercise (FR-127, FR-104):** an OT template estate (Purdue levels 0–4) runs an exercise where IT-side compromise attempts to reach level 1; the trainee's segmentation change is scored against simulation state. |

### Increment 8: Emulation and isolated execution (advanced optional)

| ID | Criterion |
|---|---|
| AC-8.1 | F2 reference cases for FRR plus one free or licensed NOS profile agree with F4 observations; disagreements block the F2 claim. |
| AC-8.2 | Labs finish within the TTL; teardown verified (resource counts back to baseline). |
| AC-8.3 | Isolation probe: no reachability from labs to platform, customer or internet networks. |
| AC-8.4 | Lab results labelled F4 "observed in emulation/isolation" in envelope and report. |
| AC-8.5 | microVM canary: a customer image with an updated kernel boots and its supplied test suite result is recorded (pass and fail cases), labelled F4. |
| AC-8.6 | Suricata executes supplied rules on generated traffic inside the lab; alerts are recorded; no traffic leaves the lab. |

## 3. Reference case catalogue

| ID | Topology | Used by |
|---|---|---|
| `ref-f1-oracle` | Audit oracle (48 graphs × 63 failure sets) | AC-0.8, AC-1.5 |
| `ref-history-aba` | Three change sets returning to the original content | AC-1.11–1.13 |
| `ref-aggregation-matrix` | Generated profile/verdict combinations | AC-1.14 |
| `ref-ha-fw` | Active/passive firewall pair | AC-1.20, AC-2.x HA divergence |
| `ref-fw-replacement` | 3 zones, 1 firewall (two vendor variants), 4 flows | AC-2.1–2.3, 2.5, 3.1 |
| `ref-core-router` | 2 core, 2 edge (BGP), OSPF core; FRR/EOS | AC-2.4, 2.17, 8.1 |
| `ref-redaction-canaries` | Configs with canary secrets per profile | AC-2.7, 2.11–2.15 |
| `ref-vlan-migration` | 4 access, 2 distribution, VLAN 120 | AC-2.16, 3.4 |
| `ref-dual-path` | Dual-homed service; shared-switch variant | AC-3.3, 3.9 |
| `ref-fleet-12` | 12 hosts, 3 services | AC-3.7 |
| `ref-dr-payments` | 2 sites, IdP, backup, ledger | AC-4.1–4.5 |
| `ref-capacity` | Leaf-spine with declared demands | AC-4.6, 4.10 |
| `ref-stp` | Triangle/square switch topologies, priorities, MST regions | AC-5.1–5.3 |
| `ref-dns-dhcp` | Zones, forwarders, scopes | AC-5.4, 5.5 |
| `ref-sec-finance` | Workstations, finance server, DC, firewall, partial EDR, IDS sensor | AC-6.* |
| `ref-training-outage` | Template estate exercise | AC-7.* |

## 4. Security and operations gates (Track O)

| ID | Criterion |
|---|---|
| AC-O.1 | Cross-tenant matrix (2 tenants × {admin, editor, viewer, project-restricted, deprovisioned} × every v2 route and job type); runtime queries without a tenant setting return zero rows. |
| AC-O.2 | Redaction gate = AC-2.7 and AC-2.11–2.15 green for every enabled profile. |
| AC-O.3 | Audit reconstruction of an ACL change, a risk acceptance and a denied action from exported events *(manual + export check)*. |
| AC-O.4 | Deployed digest equals the signed, scanned and approved digest; SBOM attached. |
| AC-O.5 | Platform DB restored to an independent instance; counts and digests match; measured RPO/RTO recorded. |
| AC-O.6 | Published performance envelope matches measurement on declared hardware (mixed load including analysis and simulation jobs). |
| AC-O.7 | Alerts fire for DB unavailability, pool exhaustion, a stalled worker, Batfish down, a failed retention sweep and anomalous KEK unwrap rate. |
| AC-O.8 | Lab-tier isolation probe on the production lab host (= AC-8.3 in the target environment). |
| AC-O.9 | Licence review recorded *(manual)*: GPL tooling in the lab tier before customer release; Sigma rule content (DRL) and pySigma (LGPL) before Increment 6 release. |
| AC-O.10 | **Retention:** each data class's policy expires eligible records in a dated fixture; sweep status is visible; a failed or disabled sweep raises an alert. |
| AC-O.11 | **Job tenant binding (F-11):** a job row whose payload references an object of another tenant fails with "not found"; altering `jobs.tenant_id` after creation is rejected; maintenance jobs set the tenant per iteration (log assertion) and no runtime role has `BYPASSRLS`. |
| AC-O.12 | **Workspace deletion (F-13):** after deleting a workspace, a verification job finds zero rows for it in every tenant-scoped table (except identifier-only audit records), zero blobs, zero Batfish snapshots, zero cache entries and no unwrapped or wrapped keys; a restored pre-deletion backup cannot decrypt the workspace's blobs. |
| AC-O.13 | **Audit chain (F-14):** deleting or editing an audit row as a superuser is detected by chain verification, which reports the first broken link; an exported audit log verifies offline. |
| AC-O.14 | **Workspace authorization (Project Phase 3.1, SEC-01):** the 31 operations in `tests/fixtures/phase3_1/authorization_matrix.json` produce the listed outcomes across API, queue, worker claim, cache, publication, download and export links, for two restricted sibling workspaces in one tenant and a second tenant, including revocation before claim, during execution and before download; no forbidden effect is recorded. A job-ID collision preserves the original binding and state. An existing output independently matches workspace and job. Authorized retries produce one publication. |
| AC-O.15 | **Truthful deletion (Project Phase 3.1, SEC-02):** after workspace deletion the product reports `DELETED_FROM_LIVE_SYSTEM` with the backup expiry date and no stronger claim; restoring a backup taken before the deletion re-applies the deletion ledger before the API starts; `CRYPTOGRAPHICALLY_ERASED` is reported only in a KMS profile where the workspace KEK version was destroyed and a restored database cannot unwrap the workspace keys. |
| AC-O.16 | **Audit anchor (Project Phase 3.1, SEC-03):** restoring an earlier consistent backup or truncating the audit tail is reported `TRUNCATED` against the latest independent checkpoint; rewriting an anchored event is `FORKED`; a forged checkpoint is `INVALID_CHECKPOINT`; the runtime and backup roles cannot produce a valid checkpoint MAC. |
| AC-O.17 | **Migration and rollback (Project Phase 3.1, DATA-03):** each schema migration in the release runs expand → dual-write/backfill → verify → contract; during a rollback rehearsal on PostgreSQL every write acknowledged before, during and after the migration is readable after rollback and after roll-forward; the legacy-project migration gate (MIGRATION_STRATEGY) stays closed until its own criteria pass. |
