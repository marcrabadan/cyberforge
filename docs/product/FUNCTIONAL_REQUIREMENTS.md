# Functional requirements

**Status:** Proposed. Revised in the corrective review: internal phases renumbered (now "Increments") (MVP = Increments 0–3), revision/manifest identity, aggregation, keyed redaction, engine contract, and requirements for reassessed capabilities (FR-090+). IDs are stable. Withdrawn IDs are kept as "withdrawn" rather than reused. Traceability: [REQUIREMENTS_TRACEABILITY](../architecture/REQUIREMENTS_TRACEABILITY.md).

Columns: **Pri** (MoSCoW for the full target), **Inc** (first increment), **F** (highest fidelity relied on), **MVP** (✔ if in Increments 0–3).

## 1. Workspace, model and revisions

| ID | Requirement | Pri | Inc | F | MVP |
|---|---|---|---|---|---|
| FR-001 | Store model content as immutable, content-addressed **manifests** (identical content → identical `manifest_id`), and history as immutable **revisions** (ULID, manifest, parents, change set, author, time, chained digest). A → B → A creates three revisions and two manifests. | M | 1 | – | ✔ |
| FR-002 | Named branches with compare-and-swap head updates; stale update → 409. | M | 1 | – | ✔ |
| FR-003 | Every model write from any entry point goes through a change set and whole-revision validation. | M | 1 | – | ✔ |
| FR-004 | Whole-revision validation rejects referential, placement, arity, interface/link and schema violations with entity-level messages, leaving the base unchanged. | M | 0 (legacy), 1 | F0 | ✔ |
| FR-005 | Structural diff between any two revisions (by manifest). | M | 1 | – | ✔ |
| FR-006 | Provenance on every fact. | M | 1 | – | ✔ |
| FR-007 | Layout and presentation do not affect manifests. A change set that yields the base manifest creates no revision. | S | 1 | – | ✔ |
| FR-008 | Retention may prune unreferenced manifests and entity versions; never ones referenced by a revision, run, change set or branch. | S | 1 | – | ✔ |
| FR-009 | Revision digests are verifiable; tampering with any revision row is detectable by digest-chain verification. | S | 1 | – | ✔ |

## 2. Import

| ID | Requirement | Pri | Inc | F | MVP |
|---|---|---|---|---|---|
| FR-010 | CSV assets/relationships as change sets with preview and row errors. | M | 1 | – | ✔ |
| FR-011 | Kubernetes, Compose, Terraform plan and Ansible inventory as change sets, with deletions only within declared authority. | M | 1 | – | ✔ |
| FR-012 | SBOM and installed-software import into `Package`. | M | 1 | – | ✔ |
| FR-013 | Device configs for supported profiles, with keyed redaction before persistence and per-device parse coverage. | M | 2 | F2 | ✔ |
| FR-014 | Layer-1 neighbours (LLDP/CDP, NetBox cables) into `Link`. | M | 2 | – | ✔ |
| FR-015 | NetBox/Nautobot devices, interfaces, VLANs, prefixes and cables. | S | 2 | – | ✔ |
| FR-016 | Ansible facts for hosts (OS, kernel, packages). | S | 3 | – | ✔ |
| FR-017 | Observed flow evidence suggests `FlowRequirement`s for review; never auto-commits. | C | 3 | F5 | ✔ |
| FR-018 | Restore-test evidence for `DataStore`s. | M | 4 | F5 | |
| FR-019 | Idempotent imports (re-import → empty change set, no revision). | M | 1 | – | ✔ |

## 3. Domain modelling

| ID | Requirement | Pri | Inc | F | MVP |
|---|---|---|---|---|---|
| FR-020 | Entities of INFRASTRUCTURE_DOMAIN_MODEL §3, delivered by increment. | M | 1–7 | – | partial |
| FR-021 | Requirements with mandatory, any-of and k-of-n semantics. | M | 1 | F1 | ✔ |
| FR-022 | `FlowRequirement` evaluated against F2 reachability. | M | 3 | F2 | ✔ |
| FR-023 | Vendor profiles; unknown platforms fall back to generic profiles (F2 gating → `NOT_EVALUATED`). | M | 2 | – | ✔ |
| FR-024 | Minimal identity entities. | S | 6 | – | |
| FR-025 | Continuity entities. | M | 4 | – | |

## 4. Simulation and analysis

| ID | Requirement | Pri | Inc | F | MVP |
|---|---|---|---|---|---|
| FR-030 | Entity/service availability for a failure set, with explanations (three-valued). | M | 1 | F1 | ✔ |
| FR-031 | Exhaustive single-failure SPOF and common-mode, bounded, with coverage. | M | 1 | F1 | ✔ |
| FR-032 | Network SPOF for critical flows via deactivation forks. | S | 3 | F2 | ✔ |
| FR-033 | Reachability for declared flows and header queries. | M | 2 | F2 | ✔ |
| FR-034 | Differential reachability and filter decisions between revisions. | M | 2 | F2 | ✔ |
| FR-035 | Routing session status and critical-prefix route diffs. | M | 2 | F2 | ✔ |
| FR-036 | Deterministic event kernel with declared durations and lifecycle state machines. | M | 1 | F3 | ✔ |
| FR-037 | Fleet update waves preserving requirement minimums; infeasibility with minimal violating set. | M | 3 | F3 | ✔ |
| FR-038 | DR achievability (RPO, RTO, circular recovery dependencies, copy co-location). | M | 4 | F3 | |
| FR-039 | Adversary playbooks gated by reachability, credentials and controls; state-derived synthetic OCSF. | S | 6 | F3 | |
| FR-040 | Sigma rule evaluation over synthetic events. | C | 6 | F3 | |
| FR-041 | Lab-tier emulation of bounded subgraphs with customer-supplied images (opt-in). | C | 8 | F4 | |
| FR-042 | Checkpoint and branch scenario runs. | S | 1 | F3 | ✔ |

## 5. Vulnerability and exposure

| ID | Requirement | Pri | Inc | F | MVP |
|---|---|---|---|---|---|
| FR-050 | Ecosystem-aware version ranges (univers); unsupported syntax rejected at import (Increment 0 rejects ranges until Increment 3). | M | 0, 3 | F0 | ✔ |
| FR-051 | Most specific evidence determines status; all observations retained. | M | 0 | F0 | ✔ |
| FR-052 | Rank the full population before pagination; total and rank keys returned. | M | 0 | F0 | ✔ |
| FR-053 | Exposure (reachable-from zones) for affected network-facing components. | S | 3 | F2 | ✔ |
| FR-054 | Exposure deltas per change set. | S | 3 | F2 | ✔ |
| FR-055 | Consented OSV and NVD/KEV/EPSS lookups (existing). | M | – | – | ✔ |

## 6. Change and architecture validation

| ID | Requirement | Pri | Inc | F | MVP |
|---|---|---|---|---|---|
| FR-060 | Change-set lifecycle (CHANGE_VALIDATION §1), including stale detection. | M | 1 | – | ✔ |
| FR-061 | Operation catalogue per CHANGE_VALIDATION §2.1, by increment. | M | 1–5 | – | partial |
| FR-062 | Versioned analysis profiles with gating flags, scope selectors and minimum fidelity. | M | 1 | – | ✔ |
| FR-063 | Check verdicts `PASS/FAIL/UNKNOWN/NOT_EVALUATED/NOT_APPLICABLE`; aggregate `FAIL > INCOMPLETE > UNKNOWN > PASS`. A gating `NOT_EVALUATED` can never produce `PASS`. | M | 1 | – | ✔ |
| FR-064 | Invariants evaluated on every validation and every new `main` revision. | M | 1 (F1), 2 (F2) | F2 | ✔ |
| FR-065 | *Withdrawn* (waivers). Replaced by FR-113. | – | – | – | – |
| FR-066 | Composition of change sets, conflict detection, interaction findings. | M | 3 | F1–F3 | ✔ |
| FR-067 | Post-implementation verification by manifest comparison. | S | 2 | – | ✔ |
| FR-068 | Architecture comparison across branches with comparability rules. | M | 3 | F1–F2 | ✔ |
| FR-069 | CLI/API for CI with exit codes 0/1/2/3/10. | M | 2 | – | ✔ |

## 7. Results, reporting and UI

| ID | Requirement | Pri | Inc | F | MVP |
|---|---|---|---|---|---|
| FR-070 | Result envelope on every analytical response (both revision and manifest IDs). | M | 0 (subset), 1 | – | ✔ |
| FR-071 | UI renders results only from revisions named in the envelope. | M | 0 | – | ✔ |
| FR-072 | Approval and simulation views show fidelity, assumptions, unknowns and not-evaluated items next to verdicts. | M | 1 | – | ✔ |
| FR-073 | Validation report (HTML/PDF/JSON), with verdict and approval or risk-acceptance state shown separately. | M | 1 | – | ✔ |
| FR-074 | Topology view with revision-bound overlays, scaling to 2,000 nodes with filtering. | S | 2 | – | ✔ |
| FR-075 | No composite score mixing units. | M | 0 | – | ✔ |

## 8. Platform

| ID | Requirement | Pri | Inc | F | MVP |
|---|---|---|---|---|---|
| FR-080 | OIDC, SSO, SCIM, roles, ACLs (existing). | M | – | – | ✔ |
| FR-081 | RLS for all tenant data. | M | Track O | – | ✔ (gate O-1) |
| FR-082 | Audit with request, entity, change-set, revision and run IDs; append-only; exportable. | M | 1 | – | ✔ |
| FR-083 | Signed webhooks for validation, invariant violations and change transitions. | S | 1 | – | ✔ |
| FR-084 | Retention policies per data class with visible sweep status. | S | Track O | – | ✔ |

## 9. Reassessed capabilities and corrective additions

| ID | Requirement | Pri | Inc | F | MVP |
|---|---|---|---|---|---|
| FR-090 | Per-VLAN L2 broadcast domains, trunk/native/SVI consistency, domain-split detection (in-house L2 engine). | M | 2 | F2 | ✔ |
| FR-091 | Steady-state spanning tree (802.1D, RSTP, MSTP, PVST+): root and port roles from configured priorities and costs. | S | 5 | F2 | |
| FR-092 | L2 loop detection with witness, including STP-failure variants. | S | 5 | F2 | |
| FR-093 | DNS resolution simulation from zone and resolver data, under failures and changes. | S | 5 | F2 | |
| FR-094 | DHCP: relay path reachability (Inc 3); scope capacity vs endpoint groups, overlaps, failover consistency (Inc 5). | S | 3, 5 | F2 | partial |
| FR-095 | Flow-level link utilization for declared demands, normal and per failure. | S | 4 | F2 decl | |
| FR-096 | Static path latency from declared link and device latencies. | C | 4 | F2 decl | |
| FR-097 | Compute N+k capacity after host or site failure from declared CPU/RAM. | S | 4 | F2 decl | |
| FR-098 | Declared cost aggregation and comparison across branches, labelled declared. | C | 4 | F0 | |
| FR-099 | IDS/IPS sensor coverage of flows and zone pairs. | S | 6 | F2 | |
| FR-100 | Endpoint groups (count, OS profile, placement, controls, telemetry sources). | S | 5 (DHCP sizing), 6 | – | |
| FR-101 | Declared compatibility constraints evaluated on change sets. | S | 4 | F0 | |
| FR-102 | Application compatibility evidence: import customer test results (F5, Inc 4); customer suites in isolated microVMs (F4, Inc 8). | C | 4, 8 | F4/F5 | |
| FR-103 | Custom scenario DSL and Simulation Workbench (run, pause, step, checkpoint, branch, compare, export). | M | 1 | F3 | ✔ |
| FR-104 | Professional training: exercises on the scenario engine, objectives as checks on simulation state, roles, injects, debrief, competency records. | S | 7 | F1–F3 | |
| FR-105 | Hardware profile fit checks for device replacement. | S | 3 | F0 | ✔ |
| FR-106 | Engine contract and capability registry; engines added without model or API change; conformance suites. | M | 1 | – | ✔ |
| FR-107 | Lab runner contract and backends (nos-container, frr, linux-ns, linux-service, microvm); opt-in customer tier. | C | 8 | F4 | |
| FR-108 | Real Linux service execution (DNS/DHCP/HTTP/DB) in the lab tier for calibration and opt-in checks. | C | 8 | F4 | |
| FR-109 | Lightweight VM execution for kernel-level canaries and endpoint images. | C | 8 | F4 | |
| FR-110 | IDS rule execution (Suricata) on generated traffic in the lab tier. | C | 8 | F4 | |
| FR-111 | FRR and Linux-namespace calibration harness in CI producing F2 reference cases. | M | 2 | F4 | ✔ |
| FR-112 | Preflight: reject runs whose applicable gating checks cannot be evaluated (`422 profile-not-runnable`) unless `allow_incomplete`. | M | 1 | – | ✔ |
| FR-113 | Risk acceptance: separate permission, reason, expiry, audit; never modifies verdicts; forbidden for `FAIL` on critical invariants. | M | 1 | – | ✔ |
| FR-114 | Keyed redaction: workspace- and epoch-scoped HMAC tokens; redaction KEK separate from the data KEK; keys only in the ingest worker; rotation; crypto-shredding on deletion. | M | 2 | – | ✔ |
| FR-115 | Host listeners and host firewall reachability where supported. | C | 5 | F2 | |
| FR-116 | Packet-level performance via external simulator adapter with a user-supplied traffic model (external integration). | W | post-8 | – | |

## 9a. Simulation Workbench, capability areas and correctness (Project Phase 2 finalization)

| ID | Requirement | Pri | Inc | F | MVP |
|---|---|---|---|---|---|
| FR-117 | Manual infrastructure creation in the Workbench (typed editor and canvas → draft change set with validation feedback). | M | 1 | F0 | ✔ |
| FR-118 | Interactive device configuration editor producing `edit_config` ops with parse-coverage and F2 feedback (`NOT_EVALUATED` without Batfish). | M | 2 | F2 | ✔ |
| FR-119 | Scenario replay with pinned inputs; replay refused (with reason) if a pinned engine version is unavailable. | M | 1 | F3 | ✔ |
| FR-120 | Run cancellation, budgets and partial results with exact per-check coverage. | M | 1 | – | ✔ |
| FR-121 | Before/after comparison of runs (verdicts, intervals, flows, events) with comparability rules. | M | 1, 3 | F1–F3 | ✔ |
| FR-122 | Evidence-based troubleshooting: cause chains, provenance drill-down to entity versions and config lines, path traces. | M | 1–2 | – | ✔ |
| FR-123 | In-scenario configuration changes (`apply_change_set` inject at simulated time). | S | 2 | F2/F3 | ✔ |
| FR-124 | Cloud and hybrid entities and import (Terraform plan) at F1; F2 cloud reachability only after spike S5 confirms engine support. | S | 3 (F1), 5 (F2, conditional) | F1/F2 | partial |
| FR-125 | IPAM checks: prefix overlap, duplicate addresses, utilization thresholds. | S | 2 | F0 | ✔ |
| FR-126 | Identity infrastructure as dependencies (directory domains, k-of-n domain controllers, trusts); identity graph in Inc 6. | M | 1, 6 | F1 | ✔ |
| FR-127 | OT / critical-infrastructure modelling: Purdue levels, OT protocol endpoints by port, safety-critical flags, OT reachability invariants; OT exercise templates (Inc 7). | S | 2, 7 | F2 | ✔ (reachability) |
| FR-128 | Incident response actions (contain, block, disable, isolate, restore) as change-set ops inside security scenarios, with an incident timeline. | S | 6 | F3 | |
| FR-129 | Virtualization and container placement (hypervisor clusters, declared HA admission and anti-affinity, K8s replicas) as k-of-n requirements; N+k in Inc 4. | M | 1, 4 | F1 | ✔ |
| FR-130 | Tenant-scoped content addressing and complete, tenant-scoped engine cache keys. | M | 1 | – | ✔ |
| FR-131 | Garbage collection safe under concurrent materialization; atomic, idempotent materialization. | M | 1 | – | ✔ |
| FR-132 | Run pinning of manifests, engine and profile versions; no mixing across versions. | M | 1 | – | ✔ |
| FR-133 | Engine failures, timeouts and cancellations map to `NOT_EVALUATED`, never `PASS` or `UNKNOWN`. | M | 1 | – | ✔ |
| FR-134 | Complete workspace deletion with crypto-shredding and verification. | M | Track O | – | ✔ (gate) |
| FR-135 | Per-tenant audit hash chain with offline verification. | S | 1 | – | ✔ |
| FR-136 | Untrusted upload limits (size, count, ratio, path safety) and per-job engine resource limits. | M | 2 | – | ✔ |
| FR-137 | Job tenant binding: immutable job tenant, worker sets tenant per job, no `BYPASSRLS` runtime roles. | M | 1 | – | ✔ |
| FR-138 | No model, config or tenant data in logs, traces or metric labels; short-lived tenant-bound export links. | M | 1–2 | – | ✔ |
| FR-139 | Batfish snapshots isolated per tenant; no cross-tenant reuse. | M | 2 | – | ✔ |

## 10. Non-functional requirements

| ID | Requirement | Inc |
|---|---|---|
| NFR-01 | Determinism: identical (manifests, parameters, engine versions, seed) → identical result bodies. | 1 |
| NFR-02 | API p95 < 300 ms for synchronous CRUD on the declared envelope. **Target, unmeasured**; measured in Track O-5 before any claim. | Track O |
| NFR-03 | Size envelope **targets** (unmeasured): 50k entities per manifest; F1 single-failure sweep over 5k entities < 60 s; F2 differential validation for 300 devices < 10 min on 16 GiB Batfish. Admission control enforces the declared envelope. | 1–2 |
| NFR-04 | At-least-once jobs with idempotent handlers; lease expiry ≤ 2 min. | 1 |
| NFR-05 | Security per SECURITY_AND_ISOLATION, verified by the gates in ACCEPTANCE_CRITERIA §4. | Track O |
| NFR-06 | WCAG 2.2 AA for new UI. | 1+ |
| NFR-07 | Air-gapped installation supported (file-based KEK, no mandatory egress). | 2 |
| NFR-08 | Every engine change re-runs reference cases; deltas need approval. | 0 |
| NFR-09 | New engines are added through the engine contract only (no model replacement); architecture rule enforced by import-linter. | 1 |
