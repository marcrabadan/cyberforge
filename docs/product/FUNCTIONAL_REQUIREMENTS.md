# Functional requirements

**Status:** Approved (2026-12-02). Requirement IDs are stable and referenced by [ACCEPTANCE_CRITERIA](../testing/ACCEPTANCE_CRITERIA.md) and the [roadmap](../roadmap/IMPLEMENTATION_ROADMAP.md). Priority uses MoSCoW for the target release (all phases). **Phase** is the first phase delivering the requirement. **F** is the highest fidelity the requirement relies on.

## 1. Workspace, model and revisions

| ID | Requirement | Pri | Phase | F |
|---|---|---|---|---|
| FR-001 | The system shall store infrastructure models as immutable, content-addressed revisions; identical content yields an identical revision ID. | M | 1 | – |
| FR-002 | The system shall support named branches with compare-and-swap head updates; a stale update returns 409. | M | 1 | – |
| FR-003 | Every model write from any entry point (UI, CSV, IaC, API, CLI, import) shall go through a change set and whole-revision validation. | M | 1 | – |
| FR-004 | Whole-revision validation shall reject referential, placement, requirement-arity, interface/link and schema violations with entity-level messages, and leave the base unchanged. | M | 0 (legacy), 1 | F0 |
| FR-005 | The system shall show a structural diff (entity and attribute level) between any two revisions. | M | 1 | – |
| FR-006 | Every stored fact shall carry provenance (`declared`, `imported`, `inferred`, `observed`, `simulated`). | M | 1 | – |
| FR-007 | Layout and presentation state shall not affect revision identity. | S | 1 | – |
| FR-008 | Unreferenced revisions may be pruned by a retention policy; revisions referenced by runs, change sets or branches shall not be. | S | 1 | – |

## 2. Import

| ID | Requirement | Pri | Phase | F |
|---|---|---|---|---|
| FR-010 | Import CSV assets and relationships (existing formats) as change sets, with preview and row-level errors. | M | 1 | – |
| FR-011 | Import Kubernetes/Helm-rendered, Compose, Terraform plan and Ansible inventory (existing parsers) as change sets including deletions within declared authority scope. | M | 1 | – |
| FR-012 | Import SBOM (CycloneDX/SPDX JSON) and installed-software CSV into `Package` entities (existing). | M | 1 | – |
| FR-013 | Import device configuration files for supported vendor profiles, with redaction before persistence and a parse-coverage report per device. | M | 2 | F2 |
| FR-014 | Import layer-1 neighbor data (LLDP/CDP tables, NetBox cables) into `Link` entities. | M | 2 | – |
| FR-015 | Import devices, interfaces, VLANs, prefixes and cables from a NetBox (and Nautobot) export or API with read-only token. | S | 2 | – |
| FR-016 | Import Ansible facts for compute hosts (OS, kernel, packages). | S | 4 | – |
| FR-017 | Import observed flow evidence (flow logs, firewall hit counts) to suggest `FlowRequirement`s for human review; never auto-commit. | C | 3 | F5 |
| FR-018 | Import restore-test evidence records for `DataStore`s. | M | 5 | F5 |
| FR-019 | Imports shall be idempotent: re-importing the same bundle against the result produces an empty change set. | M | 1 | – |

## 3. Domain modeling

| ID | Requirement | Pri | Phase | F |
|---|---|---|---|---|
| FR-020 | Model the entities in INFRASTRUCTURE_DOMAIN_MODEL §3.1–3.5. | M | 1–3 | – |
| FR-021 | Requirements shall support mandatory, any-of and k-of-n semantics. | M | 1 | F1 |
| FR-022 | `FlowRequirement` shall express consumer, provider, protocol and ports, and be evaluated against F2 reachability when configs exist. | M | 3 | F2 |
| FR-023 | Devices shall reference a vendor profile; unknown platforms fall back to a generic profile with F2 marked not evaluated. | M | 2 | – |
| FR-024 | Identity entities (accounts, groups, privileges, sessions) minimal set. | S | 6 | – |
| FR-025 | Continuity entities (DataStore, ProtectionPolicy, RecoveryProcedure). | M | 5 | – |

## 4. Analysis and simulation

| ID | Requirement | Pri | Phase | F |
|---|---|---|---|---|
| FR-030 | Compute entity and service availability for a failure set with explanation paths. | M | 1 | F1 |
| FR-031 | Exhaustive single-failure SPOF analysis with common-mode detection, bounded, with stated coverage. | M | 1 | F1 |
| FR-032 | Network SPOF analysis for critical flows via deactivation forks. | S | 3 | F2 |
| FR-033 | Compute reachability for declared flows and arbitrary header queries on a revision. | M | 2 | F2 |
| FR-034 | Compute differential reachability and differential filter decisions between two revisions. | M | 2 | F2 |
| FR-035 | Report routing protocol session compatibility/status and critical-prefix route diffs. | M | 2 | F2 |
| FR-036 | Execute plans and scenarios on a deterministic event kernel with declared durations and lifecycle state machines. | M | 4 | F3 |
| FR-037 | Plan fleet update waves that preserve requirement minimums; report infeasibility with the minimal violating set. | M | 4 | F3 |
| FR-038 | Evaluate DR achievability (RPO, RTO, circular recovery dependencies, copy co-location). | M | 5 | F3 |
| FR-039 | Execute adversary playbooks whose step success depends on reachability, credentials and controls; emit state-derived synthetic OCSF events. | S | 6 | F3 |
| FR-040 | Evaluate Sigma rules against synthetic events to report detection coverage. | C | 6 | F3 |
| FR-041 | Run emulation of a bounded subgraph with customer-supplied images and collect observations. | C | 7 | F4 |
| FR-042 | Checkpoint and branch temporal scenario runs. | S | 4 | F3 |

## 5. Vulnerability and exposure

| ID | Requirement | Pri | Phase | F |
|---|---|---|---|---|
| FR-050 | Version matching shall use ecosystem-aware ranges (`univers`); unsupported range syntax is rejected at advisory import. | M | 0 (precedence), 4 | F0 |
| FR-051 | When multiple observations exist for one asset/advisory, the most specific evidence determines status and all observations are retained. | M | 0 | F0 |
| FR-052 | Rank the full finding population before pagination; responses include total and rank keys. | M | 0 | F0 |
| FR-053 | Compute exposure (reachable-from zones) for affected network-facing components. | S | 6 | F2 |
| FR-054 | Report exposure deltas for change sets. | S | 6 | F2 |
| FR-055 | Keep consented OSV and NVD/KEV/EPSS lookups (existing). | M | – | – |

## 6. Change validation

| ID | Requirement | Pri | Phase | F |
|---|---|---|---|---|
| FR-060 | Change sets with the lifecycle in CHANGE_VALIDATION §1, including stale detection on base movement. | M | 1 | – |
| FR-061 | Operation catalogue per CHANGE_VALIDATION §2.1, delivered by phase. | M | 1–4 | – |
| FR-062 | Analysis profiles: versioned, named lists of checks with gating flags. | M | 1 | – |
| FR-063 | Verdict per check (`PASS/FAIL/UNKNOWN/NOT_EVALUATED`) with witnesses; aggregation per SIMULATION_FIDELITY §5. | M | 1 | – |
| FR-064 | Workspace invariants evaluated on every validation and every new `main` revision. | M | 1 (F1), 2 (F2) | F2 |
| FR-065 | Waivers for `UNKNOWN` gating checks require a named approver and reason, recorded in audit. | M | 1 | – |
| FR-066 | Composition of multiple change sets, conflict detection and interaction findings. | M | 4 | F1–F3 |
| FR-067 | Post-implementation verification: compare a re-imported revision with the approved candidate. | S | 2 | – |
| FR-068 | Architecture comparison across branches with comparability rules. | M | 3 | F1–F2 |
| FR-069 | CLI and API for CI with exit codes per CHANGE_VALIDATION §9. | M | 2 | – |

## 7. Results, reporting and UI

| ID | Requirement | Pri | Phase | F |
|---|---|---|---|---|
| FR-070 | Every analytical response carries the result envelope (SIMULATION_FIDELITY §4). | M | 0 (legacy subset), 1 | – |
| FR-071 | UI renders results only from the revision named in the envelope; no joins with current state. | M | 0 | – |
| FR-072 | Approval views show fidelity, assumptions and unknowns adjacent to verdicts. | M | 1 | – |
| FR-073 | Validation report (HTML/PDF/JSON) per CHANGE_VALIDATION §8. | M | 1 | – |
| FR-074 | Topology view with revision-bound overlays (failure, diff, path) scaling to 2,000 nodes with filtering. | S | 2 | – |
| FR-075 | No composite score mixing units anywhere in UI, API or reports. | M | 0 | – |

## 8. Platform

| ID | Requirement | Pri | Phase | F |
|---|---|---|---|---|
| FR-080 | OIDC, browser SSO, SCIM, roles and workspace ACLs (existing). | M | – | – |
| FR-081 | Database-enforced tenant isolation (RLS) for all tenant data. | M | Track O | – |
| FR-082 | Audit with request ID, actor, entity/change IDs; append-only; exportable. | M | 1 | – |
| FR-083 | Signed webhooks for validation completed, invariant violated and change state transitions. | S | 1 | – |
| FR-084 | Retention policies per data class with visible sweep status. | S | Track O | – |

## 9. Non-functional requirements

| ID | Requirement | Phase |
|---|---|---|
| NFR-01 | Determinism: identical inputs (revisions, parameters, engine versions, seed) produce byte-identical result bodies. | 1 |
| NFR-02 | API p95 < 300 ms for synchronous CRUD on the declared envelope; analysis is asynchronous. **Targets to be measured before claiming** (Track O). | Track O |
| NFR-03 | Declared size envelope (initial targets, to be validated): 50k entities/revision; F1 single-failure sweep over 5k entities < 60 s; F2 differential validation for 300 devices < 10 min on 16 GiB Batfish. Admission control rejects work outside the envelope before commit. | 1–2 |
| NFR-04 | Availability: API horizontally scalable; a worker crash results in job retry with lease expiry ≤ 2 min; at-least-once job execution with idempotent handlers. | 1 |
| NFR-05 | Security: per SECURITY_AND_ISOLATION, verified by the gates in ACCEPTANCE_CRITERIA §4. | Track O |
| NFR-06 | Accessibility: WCAG 2.2 AA for new UI. | 1+ |
| NFR-07 | Air-gapped installation supported (no mandatory external calls). | 2 |
| NFR-08 | Every engine change re-runs reference cases; any output delta needs approval. | 0 |
