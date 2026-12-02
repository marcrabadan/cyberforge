# Implementation roadmap

**Status:** Approved (2026-12-02). **Supersedes:** `docs/roadmap.md`. Durations are planning estimates for a team of 3–4 engineers. They are not commitments and must be re-estimated after each phase.

## Principles

1. **Vertical slices.** Each phase ends with at least one use case working end to end: import → model → change → engine → verdict → report, with reference cases. A UI without an engine result behind it is not done.
2. **Every configuration change must produce verifiable consequences.** Each phase's acceptance criteria include at least one case where a change flips a verdict, and one where an unsupported input yields `UNKNOWN` rather than `PASS`.
3. **Fidelity before breadth.** A capability is not expanded to new vendors or use cases until its reference cases pass.
4. **Strangler migration.** Legacy routes keep working (frozen) until their replacement passes acceptance ([MIGRATION_STRATEGY](MIGRATION_STRATEGY.md)).
5. **Track O (operations and security gates) runs in parallel.** Customer configuration data may not be ingested in any deployment until the Track O gates marked "before customer data" pass.

## Overview

```mermaid
gantt
  dateFormat  YYYY-MM-DD
  axisFormat  %b
  section Product
  Phase 0 Trust baseline                 :p0, 2027-01-04, 5w
  Phase 1 Versioned model & change core  :p1, after p0, 10w
  Phase 2 Network config analysis (F2)   :p2, after p1, 12w
  Phase 3 Service-flow coupling & SPOF   :p3, after p2, 8w
  Phase 4 Temporal engine & plans (F3)   :p4, after p3, 10w
  Phase 5 DR validation                  :p5, after p4, 6w
  Phase 6 Security scenarios & telemetry :p6, after p5, 10w
  Phase 7 Emulation tier (F4), optional  :p7, after p6, 10w
  section Operations
  Track O gates                          :o1, 2027-01-04, 60w
```

| Phase | Use cases enabled | Key ADRs |
|---|---|---|
| 0 | (trust in existing UC-09 F1) | 0003, 0013 |
| 1 | UC-01 (CSV/IaC/SBOM), UC-09 (F1), change validation at F1 | 0001, 0002, 0006, 0008, 0012 |
| 2 | **UC-04**, UC-02 (F2), UC-01 (configs) | 0004, 0011 |
| 3 | UC-03, UC-09 (F2), UC-10 | 0008 |
| 4 | UC-05, UC-06, UC-11, UC-02 cutover window | 0005, 0010 |
| 5 | UC-08 | 0005 |
| 6 | UC-07, exposure deltas | 0009 |
| 7 | F4 for UC-02/03, reference calibration | 0007 |

---

## Phase 0: Trust baseline (≈ 5 weeks)

**Business objective.** Make every result the product already produces trustworthy and honestly labeled, and remove scope that dilutes the product, before building on it.

**Functional scope.**
- Fix audit defects D1 (single prospective validator for all legacy writers), D4 (rank before truncate, totals), evidence precedence (A8), and the stale relationship-import write (require revision).
- Historical results render only from the referenced snapshot (A12). Persist the model digest with each snapshot and simulation.
- Result envelope (subset: snapshot ID and digest, engine version, assumptions, coverage) on all legacy analytical responses.
- Remove the composite resilience score. Report availability (with denominator and unit) and control coverage separately.
- Suppress authored "dependent degraded" events unless the run state supports them (A14).
- Remove: quick drills and Job, synthetic recovery runtime, service_lab, controller, AI mentor, email/file/behavior triage, framework views ([FEATURE_DECISIONS](../product/FEATURE_DECISIONS.md)).
- Create the `tests/reference/` structure and port the audit's 3,024-case oracle as a reference suite.

**Technical requirements.** No schema change beyond adding a digest to snapshots and simulations (JSON fields). Deprecation headers on removed routes for one release, then 410.
**Affected components.** `core.py`, `designer.py`, `api.py`, `training.py`, `correlation.py`, `resilience.py`, `incidents.py`, `static/app.js`, `static/console.js`, Helm (controller removed), tests.
**Dependencies.** None (removals approved under D-02).
**Architectural decisions.** [ADR-0003](../architecture/adr/0003-multi-fidelity-engines-and-result-envelope.md) (envelope), [ADR-0013](../architecture/adr/0013-scope-reduction.md) (scope).
**Implementation tasks.**
1. Extract `model_validation.validate_project(prospective)` from `designer.save` + `core.normalize_relations`; call it from CSV asset import, relationship import, IaC apply, design save and advisory put.
2. Relationship CSV import requires `revision`; 409 on mismatch.
3. `training.patch_plan`: compute all findings, rank, then page; add `total`.
4. `correlation.findings` precedence: exact package evidence over unknown asset version; keep both observations.
5. Snapshot/simulation digest; UI fetches the snapshot by ID for tables and graph.
6. Envelope helper and wrapping of `/simulations`, `/resilience`, `/architecture-compare`, `/patch-plan`, `/architecture-review`.
7. Removals with migration notes. Export endpoint for removed data before deletion.
8. Docs lint for forbidden claims ([SIMULATION_FIDELITY §8](../architecture/SIMULATION_FIDELITY.md)).

**Acceptance criteria.** AC-0.1 … AC-0.8 ([ACCEPTANCE_CRITERIA](../testing/ACCEPTANCE_CRITERIA.md)).
**Automated testing.** Audit probes A, B and C converted into regression tests; browser test for historical-overlay fidelity after a model edit; F1 reference suite in CI.
**Security requirements.** Removing routes reduces attack surface; verify no orphaned RBAC paths. Dependency removal (kubernetes client no longer needed by the API image).
**Migration strategy.** Legacy data stays. Removed features' data is exportable for one release ([MIGRATION_STRATEGY §5](MIGRATION_STRATEGY.md)).
**Risks and limitations.** Removing features visible in marketing (website) needs coordinated copy changes. The legacy console remains limited.
**Definition of done.** All AC-0.* pass in CI; removed routes return 410 with a pointer to the export; audit findings D1, D4, A8, A12, A13, A14 marked resolved with test references.

---

## Phase 1: Versioned model and change-validation core (≈ 10 weeks)

**Business objective.** Deliver the change-validation workflow at F1: a user proposes a change (dependency, redundancy or asset edit, or an import) and gets a verdict with impact, SPOF delta and invariant results before approving.

**Functional scope.** FR-001…008, FR-010…012, FR-019, FR-021, FR-030, FR-031, FR-060…065, FR-070, FR-072, FR-073, FR-082, FR-083. UC-01 (non-config sources), UC-09 (F1).

**Technical requirements.**
- PostgreSQL schema for workspaces, branches, revisions, entity versions, change sets, runs, jobs, extended audit ([TARGET_ARCHITECTURE §5](../architecture/TARGET_ARCHITECTURE.md)). SQLite parity for developer mode.
- Postgres job queue and worker role ([ADR-0006](../architecture/adr/0006-postgres-job-queue.md)); scheduler replaced.
- `/api/v2` routers, OpenAPI contract file, generated TypeScript client.
- Logical engine extended with k-of-n, three-valued states, incremental SPOF sweep.
- Invariants (F1/F0 forms). Check plugin registry with the existing architecture-review rules ported.
- New UI shell (TypeScript SPA) with change-set editor, diff view, validation report view (D-04 approved: TypeScript SPA).

**Affected components.** New: `model/`, `changes/`, `validation/`, `jobs/`, `api/v2/`, `engines/logical/`, `reports/`, `ui/`. Refactored: `core.py` (moves), `designer.py`, `iac.py`, `sbom.py`, `store.py`, `migrations.py`, `webhooks.py`.
**Dependencies.** Phase 0; Track O: RLS design decided (implementation can trail, but no customer data yet).
**Architectural decisions.** ADR-0001, 0002, 0006, 0008, 0012.
**Implementation tasks.**
1. Domain schemas (JSON Schema) for Phase 1 entities; canonical serialization; content hashing.
2. Revision store with CAS branches; whole-revision validator (reusing placement and cycle rules).
3. Change-set ops (generic CRUD, requirement ops, import, revert) and materialization job.
4. Legacy project → workspace migration tool (MIGRATION_STRATEGY §3) with semantic-equivalence verification.
5. Logical engine v2; SPOF sweep; envelope; check registry; profiles; aggregation; waivers.
6. Invariant DSL parser and F1 compilation.
7. Report generator (HTML/JSON; PDF via headless Chromium print already available in CI).
8. API v2 and OpenAPI diff gate; SSE progress.
9. UI: workspace, branch and revision browser; change-set editor; diff; report.

**Acceptance criteria.** AC-1.1 … AC-1.10.
**Automated testing.** Property-based tests (Hypothesis) for revision hashing and diff/apply/revert round trips; migration equivalence over all 10 example environments and the reference suite; job-queue crash/retry tests; contract tests against OpenAPI; Playwright E2E for propose → validate → report.
**Security requirements.** Audit extension; change approval authorization (approver ≠ author configurable); waiver audit; input limits on change-set size.
**Migration strategy.** Dual-run: legacy projects migrated into workspaces on demand (admin-triggered), with the legacy project kept read-only. Legacy v1 model-editing routes become read-only after workspace migration.
**Risks and limitations.** Schema churn in the first entities. Mitigation: versioned schemas with upcasters from day one. Only F1 fidelity, so network-layer changes cannot yet be validated; the report says `NOT_EVALUATED` for network checks.
**Definition of done.** UC-09 (F1) and a dependency-change validation pass end to end through API, CLI and UI on migrated example environments, with reproducible run IDs; v1 editing routes for migrated workspaces disabled.

---

## Phase 2: Network configuration analysis, F2 (≈ 12 weeks)

**Business objective.** First commercially differentiating slice: **replace a firewall without regressions (UC-04)**, then router replacement (UC-02) at F2. Network teams can submit a change from CI and get newly permitted and denied flows, session and route checks, and invariants.

**Functional scope.** FR-013, 014, 015, 023, 033, 034, 035, 061 (config ops), 064 (F2), 067, 069, 074. NFR-07.

**Technical requirements.**
- Batfish service in Compose and Helm (pinned digest, internal network). Adapter with normalized result types. Snapshot builder and cache. Parse-coverage gate with stanza classifiers per profile.
- Redaction pipeline per vendor profile (blocking prerequisite; Track O gate O-2).
- Blob store abstraction (filesystem and S3 API) with envelope encryption.
- Device, Interface, Link, Vlan, Vrf, Prefix, IpAddress, Zone entities; config extraction; neighbor import; NetBox adapter.
- Vendor profiles: initial set ([DEVICE_CAPABILITY_MODEL §6](../architecture/DEVICE_CAPABILITY_MODEL.md)), each with reference cases.
- CLI `cyberforge validate`.

**Affected components.** `engines/network/`, `ingest/{device_configs,neighbors,netbox}`, `profiles/`, `platform/blobs`, `validation` checks, UI (zone-pair matrix, policy diff, path view), Helm/Compose.
**Dependencies.** Phase 1; Track O gates O-1 (RLS) and O-2 (redaction) **before any customer config**; initial vendor set fixed by D-03 (Cisco IOS/IOS-XE, Arista EOS, PAN-OS, FRR).
**Architectural decisions.** ADR-0004, ADR-0011.
**Implementation tasks.**
1. **Spike (2 weeks, go/no-go):** pinned Batfish on 3 example topologies (Cisco IOS, Arista EOS, PAN-OS, FRR) covering ACL diff, reachability, BGP sessions, fork deactivation. Measure memory and time, confirm question availability at the pinned version, and confirm the project maintenance status. Output: ADR-0004 confirmed or revised.
2. Adapter, normalized types, coverage gate.
3. Redaction plus fixtures per profile.
4. Topology entities and extraction; L1 import; NetBox adapter.
5. Checks: parse coverage, declared-flow reachability, differential reachability, newly permitted/denied, shadowed rules, sessions, critical prefixes, undefined references, interface-map completeness; F2 invariants.
6. Ops: `edit_config`, `replace_device`, `add_device`, `remove_device`.
7. Example environments 03, 07, 08 extended with real configs (FRR/EOS/PAN-OS syntax, fictional addressing).
8. UI: policy diff, zone matrix, path explorer (revision-bound).
9. Post-change verification (FR-067).

**Acceptance criteria.** AC-2.1 … AC-2.10.
**Automated testing.** Reference cases per profile (expected results recorded from FRR/SR Linux emulation or documented vendor examples); a Batfish integration job in CI (service container); golden-file tests for normalized results; redaction fixtures with secret canaries that must never appear in DB or blobs (grep test); performance test on a 300-device synthetic topology recorded as a baseline, not a claim.
**Security requirements.** Gates O-1/O-2; Batfish isolation test (unreachable from API pods and outside); blobs encrypted; no raw secret in logs.
**Migration strategy.** None for legacy data. Network devices from legacy assets get a generic profile until configs are imported.
**Risks and limitations.** Vendor coverage gaps (mitigated by the UNKNOWN gate, which may produce many UNKNOWNs for some customers; that is expected and honest). Batfish resource use. Batfish maintenance risk (spike plus abstraction). Customers without L1 data get the weaker inferred adjacency. Convergence and timing are not covered.
**Definition of done.** UC-04 and UC-02 (F2 parts) pass end to end on reference topologies, with at least one regression case each producing `FAIL` with correct witnesses, and one unsupported-feature case producing `UNKNOWN`; CI integration works with exit codes.

---

## Phase 3: Service-flow coupling, network SPOF, VLAN migration, comparison (≈ 8 weeks)

**Business objective.** Connect network changes to business-service impact; find network-path SPOFs; support switch/VLAN migration and architecture alternatives (UC-03, UC-09 F2, UC-10).
**Functional scope.** FR-017, 022, 032, 068; L2 lint checks; structured VLAN ops for profiles with renderers.
**Technical requirements.** `FlowRequirement` entity; F2 → F1 coupling (`edge_ok`); three-valued propagation into services; fork-based SPOF with path-restricted candidates and budget; L2 consistency checks; renderer framework (Arista EOS and Cisco IOS first); branch comparison report.
**Affected components.** `engines/logical`, `engines/network`, `validation`, `changes` (structured L2 ops), UI (service impact view, comparison).
**Dependencies.** Phase 2.
**Architectural decisions.** ADR-0008 (flow coupling semantics).
**Implementation tasks.** Flow requirement model and UI; header expansion; coupling; SPOF network sweep; L2 lint; renderers; flow suggestions from observed evidence (review queue); comparison profile and report.
**Acceptance criteria.** AC-3.1 … AC-3.6.
**Automated testing.** Reference cases: a two-path topology where removing one path makes a service survive and removing both makes it fail (F2-derived); VLAN pruned from a trunk breaks a flow; UNKNOWN propagation to service level.
**Security requirements.** Flow evidence import treated as sensitive; same redaction and encryption.
**Migration strategy.** Optional promotion of `Requires` edges to `FlowRequirement` through a suggested change set (never automatic).
**Risks and limitations.** Spanning tree not modeled (D-05: `NOT_EVALUATED`). Customers lack flow inventories; mitigated by zone-level invariants and flow suggestions.
**Definition of done.** UC-03, UC-09 and UC-10 pass end to end; business-service verdicts change when, and only when, F2 flow verdicts change, on reference cases.

---

## Phase 4: Temporal engine and change plans, F3 (≈ 10 weeks)

**Business objective.** Answer "what happens during the change window": fleet patching waves (UC-05), failed firmware upgrade (UC-06), simultaneous changes (UC-11), router cutover windows (UC-02).
**Functional scope.** FR-016, 036, 037, 042, 050 (full `univers`), 061 (fleet/firmware ops), 066.
**Technical requirements.** Deterministic event kernel ([ADR-0005](../architecture/adr/0005-in-house-deterministic-event-kernel.md)); lifecycle machines from profiles; plan executor; wave planner (greedy, OR-Tools optional); composition and interactions; HA failover semantics including config divergence; Ansible facts import; vulnerability service on `univers`.
**Affected components.** `engines/temporal`, `scenarios`, `vuln`, `changes`, `profiles`, UI (timeline view).
**Dependencies.** Phases 1 and 3 (flow coupling for HA config divergence).
**Architectural decisions.** ADR-0005, ADR-0010.
**Implementation tasks.** Kernel and serialization; checkpoints; lifecycle handlers; plan model; wave planner; fleet and firmware ops; composition; timeline UI; `univers` migration of advisories.
**Acceptance criteria.** AC-4.1 … AC-4.7.
**Automated testing.** Analytic timelines (hand-computed outage windows); determinism test (same seed → byte-identical log); checkpoint/resume equivalence; property tests for wave feasibility (no wave violates k-of-n); version-range fixtures across deb/rpm/semver/pypi.
**Security requirements.** Resource bounds on runs (events, duration, wall clock).
**Migration strategy.** Advisories with literal versions converted to `vers:` exact matches; unconvertible ones flagged for review.
**Risks and limitations.** All timings are declared assumptions (low confidence by default); reports must make that prominent. Wave optimization quality is heuristic.
**Definition of done.** UC-05, UC-06 and UC-11 pass end to end with timelines whose every event has a causal chain to an input.

---

## Phase 5: Disaster recovery validation (≈ 6 weeks)

**Business objective.** Let continuity leads test DR plans against RTO/RPO with honest separation of "plan-consistent" from "verified" (UC-08).
**Functional scope.** FR-018, 025, 038; frozen logical recovery labs replaced by DR scenarios.
**Technical requirements.** Continuity entities; recovery procedures as plans; DR checks; restore-evidence import; evidence freshness policy.
**Affected components.** `model`, `engines/temporal`, `scenarios`, `validation`, `reports`, UI.
**Dependencies.** Phase 4.
**Architectural decisions.** No new ADR.
**Implementation tasks.** Entities; procedure editor; DR checks; evidence import and freshness; DR report section; retire legacy recovery routes.
**Acceptance criteria.** AC-5.1 … AC-5.5.
**Automated testing.** Reference DR scenarios with analytic RPO/RTO; a circular-dependency case (backup authenticates via the failed IdP); a stale-evidence case.
**Security requirements.** Evidence attachments scanned for size and type; stored encrypted.
**Migration strategy.** Legacy recovery scenarios are archived as read-only exercise history.
**Risks and limitations.** Plan validation is only as good as declared parameters; F5 evidence depends on customer process.
**Definition of done.** UC-08 passes end to end; the report never says "verified" without F5 evidence newer than the freshness policy.

---

## Phase 6: Security scenarios and synthetic telemetry (≈ 10 weeks)

**Business objective.** Topology-faithful defensive practice and detection-coverage testing (UC-07), and reachability-aware exposure (FR-053/054).
**Functional scope.** FR-024, 039, 040, 053, 054; replaces the frozen custom incident.
**Technical requirements.** Identity entities; playbook format (ATT&CK technique IDs, preconditions, effects); security engine on the F3 kernel; OCSF event generators per telemetry capability; seeded background noise; investigation workspace (existing `investigation.py` provenance model); optional pySigma evaluation; NDJSON export with safeguards.
**Affected components.** `engines/security`, `scenarios`, `vuln` (exposure), `exercises` (investigation reuse), UI.
**Dependencies.** Phases 2–4.
**Architectural decisions.** ADR-0009.
**Implementation tasks.** Identity model; playbook DSL and 5 reference playbooks; generators; ground truth; scoring against ground truth; Sigma integration; exposure analysis and deltas.
**Acceptance criteria.** AC-6.1 … AC-6.6.
**Automated testing.** Precondition tests (blocked by firewall or EDR → different outcome and events); OCSF schema validation; event-source consistency (no EDR event from a host without EDR); determinism.
**Security requirements.** Synthetic-data labeling; export confirmation; no executable content.
**Migration strategy.** Legacy incident runs remain viewable; new runs use scenarios.
**Risks and limitations.** Realism is limited to schema and causality; detection results do not measure production efficacy.
**Definition of done.** UC-07 passes end to end; changing a firewall rule or EDR control in a change set changes the adversary outcome and the emitted events on reference cases.

---

## Phase 7: Emulation tier, F4 (optional, ≈ 10 weeks)

**Business objective.** Calibrate F2 per vendor and offer optional high-fidelity validation of bounded subgraphs for high-risk changes.
**Functional scope.** FR-041; optional VM canaries for UC-05.
**Technical requirements.** Emulation runner agent; lab spec generation from a subgraph with FRR stubs; containerlab orchestration; probes; evidence collection; strict isolation host.
**Dependencies.** Phase 2; D-07 (internal calibration first; commercial offering decided after Phase 4).
**Architectural decisions.** ADR-0007.
**Acceptance criteria.** AC-7.1 … AC-7.4.
**Automated testing.** Emulation reference runs in a dedicated CI runner (nightly); isolation probe; cleanup verification.
**Security requirements.** SECURITY_AND_ISOLATION §6.
**Risks and limitations.** Vendor image licensing; resource cost; timing indicative only.
**Definition of done.** At least two vendor profiles have F2 reference cases calibrated against F4 runs; an optional subgraph emulation completes and is cleaned up with isolation verified.

---

## Track O: Operations and security gates (continuous)

| Gate | Content | Required before |
|---|---|---|
| O-1 | PostgreSQL RLS, role separation, cross-tenant test matrix | Any customer data (Phase 2 configs, or earlier pilots) |
| O-2 | Config redaction per profile with canary tests | Any customer configs |
| O-3 | Release provenance: one digest built, scanned, SBOM'd, signed, approved (audit P0.3) | First production pilot |
| O-4 | Backup/restore of the platform DB with RPO/RTO measured; schema upgrade rehearsal | First production pilot |
| O-5 | Performance envelope measured (NFR-02/03) on declared hardware, mixed load including analysis jobs | General availability |
| O-6 | Platform SLIs and alerts (job lag, worker liveness, Batfish health, pool saturation, webhook failures, retention sweep) | General availability |
| O-7 | Retire custom OS backports when vendor packages pass gates | When available |
| O-8 | Emulation isolation probe on the target host | Phase 7 in production |
