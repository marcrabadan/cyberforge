# Implementation roadmap

**Status:** Proposed. Revised in the corrective review: simulation core moved to Increment 1, MVP boundary defined (Increments 0–3), reassessed capabilities sequenced (Increments 4–8), spike status corrected. Revised in Project Phase 3.1: Project Phase 4 scope, simplifications and entry gates (section below). **Supersedes on approval:** `docs/roadmap.md`. Durations are planning estimates for a team of 3–4 engineers. They are not commitments and are re-estimated after each phase.

## Principles

1. **Vertical slices.** Each increment ends with at least one workflow working end to end: import → model → (change or scenario) → engines → verdict or timeline → report. A UI without an engine result behind it is not done.
2. **Every configuration change has verifiable consequences.** Each increment includes a case where a change flips a verdict, with a witness, and a case where unsupported input gives `UNKNOWN` or `NOT_EVALUATED`, and so an aggregate that is not `PASS`.
3. **Simulation is fundamental.** The temporal kernel and Simulation Workbench ship in Increment 1. Every later engine also appears in the Workbench, not only in validation.
4. **Fidelity before breadth.** No capability expands to new vendors or use cases until its reference cases pass.
5. **Strangler migration** (MIGRATION_STRATEGY).
6. **Track O** runs in parallel. No customer configuration is ingested before gates O-1 and O-2.
7. **No claim without an artifact.** Spikes, calibrations and approvals are "done" only when their recorded results are linked from the relevant ADR or phase.

## Overview

| Increment | Name | Est. | MVP | Use cases | Key ADRs |
|---|---|---|---|---|---|
| 0 | Trust baseline | 5 w | ✔ | trust in existing F1 | 0003, 0013 |
| 1 | Unified model, change core and simulation core | 12 w | ✔ | UC-01 (non-config), UC-06 (F3), UC-09 (F1), UC-S | 0001, 0002, 0003, 0005, 0006, 0008, 0012, 0014 |
| 2 | Network configuration analysis (L3 + L2 domains) | 13 w | ✔ | **UC-04**, UC-02, UC-01 (configs), UC-03 (domains), UC-06 (F2) | 0004, 0011, 0015, 0007 (CI harness) |
| 3 | Service coupling, fleet and multi-change validation | 10 w | ✔ | UC-03, UC-05, UC-09 (F2), UC-10, UC-11; exposure | 0008, 0010 |
| 4 | Resilience: DR, capacity, latency, cost, compatibility constraints | 10 w | | UC-08, capacity/cost extensions | 0005 |
| 5 | L2 control plane and infrastructure service behaviour | 10 w | | STP, loops, DNS, DHCP, host services | 0015 |
| 6 | Cyber defence scenarios and synthetic telemetry | 10 w | | UC-07, IDS/IPS coverage, endpoint groups | 0009 |
| 7 | Professional training | 8 w | | UC-T | 0013 |
| 8 | Emulation and isolated execution tier (advanced optional) | 12 w | | F4 for UC-02/03/05, services, IDS | 0007 |
| O | Operations and security gates | continuous | gates O-1–O-4 before pilots | – | 0011 |

**MVP ≈ 40 weeks (Increments 0–3).** Dependency note for D-10: Increment 4's DR part depends only on Increment 1 and could run in parallel with Increment 2 if staffed.

```mermaid
flowchart LR
  P0 --> P1 --> P2 --> P3
  P1 --> P4DR[P4 DR part]
  P3 --> P4[P4 capacity, cost, compatibility]
  P2 --> P5
  P3 --> P5
  P1 --> P6
  P2 --> P6
  P3 --> P6
  P6 --> P7
  P1 --> P7
  P2 --> P8[P8 lab tier]
  O1[O-1 RLS] --> P2
  O2[O-2 keyed redaction] --> P2
  S[Spikes S1–S5 go/no-go<br/>Project Phase 4] --> P2b[P2 Batfish-dependent tasks]
  S --> P5
  K[Spike K1 kernel/Workbench PoC<br/>Project Phase 4] --> P1
```

### Critical path

`Project Phase 3 approval → Spike K1 + Increment 0 → Increment 1 (model, change core, kernel) → [gates O-1, O-2] + [spikes S1–S5] → Increment 2 (network F2, L2 domains) → Increment 3 (coupling, fleet, multi-change) = MVP`, about 40 weeks of increment work (estimate) plus spike time.

The **longest-risk item** on the path is the Batfish spike: failure narrows the vendor set or triggers evaluation of an alternative L3 engine behind ADR-0014. It does not stop Increments 0–1. Track O gates O-1/O-2 run in parallel with Increment 1 and must finish before any customer configuration is ingested in Increment 2.

### High-risk assumptions (tracked in docs/reviews/TECHNICAL_RISK_REGISTER.md)

| Assumption | If false | Gate |
|---|---|---|
| Batfish covers the D-03 vendor set adequately, and its version pairing is manageable | Narrow the vendor set or swap the L3 engine | Spikes S1, S4 |
| Batfish exposes the L2/STP configuration structures needed | Profile-specific extractors (more effort in Increments 2 and 5) | Spike S3 |
| Batfish handles customer-scale snapshots within the memory and time targets | Per-tenant sizing changes; NFR-03 revised | Spike S2 |
| Batfish cloud (AWS) support is usable | Cloud F2 stays `NOT_EVALUATED`; FR-124 F2 re-planned | Spike S5 |
| Kernel + F1 + Workbench meet interactive latency at the declared size | Narrow the Workbench envelope; incremental recomputation work | Spike K1 |
| Customers can supply L1 data, flows, durations and demands | More assumptions in envelopes; suggestion features prioritized | Pilots |
| SQLite CLI CVE (D-14) resolved by decision or upstream fix | Image publication blocked. Project Phase 3.1 evidence: the vulnerable recovery code is present only in the CLI binary, not in the shipped `libsqlite3`, but no fixed upstream release exists and the scanner matches by version; the gate stayed red. **2026-12-03 (`6d67909`): SQLite removed from the production image; the unchanged gate passes** (docs/security-backports.md). D-14 recorded as APPROVED (PRODUCT_OWNER_DECISIONS §3) | D-14 (security owner), REL-01 |

## Project Phase 4 scope and entry gates (Project Phase 3.1)

Project Phase 4 is the proof of concept specified in the Project Phase 3 review
(`docs/reviews/phase-3/PHASE_4_PROOF_OF_CONCEPT.md`, experiments E01 – E12). It runs on the
**bounded synthetic reference estate only**. It does not authorize customer data ingestion, legacy
project migration, pilots or production use.

**Execution status (2026-12-12).** E01 – E12, K1 and R1 were run on the reference estate: see the
[results record](../reviews/phase-4/PHASE_4_RESULTS.md). All automated cards match their oracles.
E08 has a headless browser repeat but no human role trials, so the minimum slice has not passed.
Independent review is pending ([brief](../reviews/phase-4/INDEPENDENT_REVIEW_BRIEF.md)).

**Simplifications adopted for Project Phase 4** (the long-term product scope is unchanged):

| Area | Project Phase 4 form | Deferred until |
|---|---|---|
| Application | One modular application (ADR-0001), one worker role, PostgreSQL | – |
| Storage | Workspace-scoped content and blobs; no cross-workspace deduplication | A measured storage-cost need and a reviewed shared-object protocol |
| Garbage collection | Report-only; destructive sweep disabled (TARGET_ARCHITECTURE §6.4) | AC-1.53 with the gated sweep enabled, and review |
| Engines and checks | Static capability registry compiled into the release; no plugin or entry-point loading | A concrete out-of-tree engine |
| Kernel | Small deterministic synchronous event kernel (SIMULATION_ENGINE §5.2); no pre-computed configuration variants | K1 measurements |
| Workbench | Minimal: run, step, timeline, causal chain, compare | E08 results |
| Vendors | The reference estate's profiles only | Spikes S1 – S4 per profile |
| Emulation, customer emulation | None | Increment 8 decision |

**Entry gate (independent checkpoint 1 of the review's remediation plan).** Integrated Project Phase 4
 work starts only after an independent reviewer has re-derived the expected outcomes of the
Project Phase 3.1 fixtures for ENG-01, SIM-01, NET-01, DOM-01, DOM-02 and DATA-02 (plus DOM-03 for
the kernel-upgrade claim and SEC-01 for any shared job, cache or data path), and confirmed that
destructive GC is disabled. The relevant criteria are AC-1.45 – AC-1.54 and AC-O.14. A revised
document alone does not close an experimental gate: each contract becomes **verified** only when
the corresponding E-experiment passes on the product code.

**Not gates for Project Phase 4 (synthetic data only), but gates for later stages:** SEC-02 and
SEC-03 (AC-O.15, AC-O.16) before any customer erasure, retention or independent-audit claim;
DATA-03 (AC-O.17) before any legacy migration; SEC-04 (AC-2.29) before a stable redaction format is
published; triage of sub-High image findings before any image is published (the REL-01 gate is green from `6d67909`; D-14 recorded).

---

## Increment 0: Trust baseline (≈ 5 w, MVP)

**Execution status (2026-12-12, Project Phase 5).** AC-0.1 – AC-0.8 pass on the release-N build; retired features
are in their deprecation release, and release N+1 (410, code, controller and Helm removal) follows once it ships.
See the [results record](../reviews/phase-5/INCREMENT_0_RESULTS.md) and the [Project Phase 5 plan](../reviews/phase-5/PHASE_5_PLAN.md).

- **Business objective:** make every existing result trustworthy and honestly labelled; remove misleading scope.
- **Functional scope:** fix D1, D4, evidence precedence, stale relationship import, historical overlay (A12); legacy envelope subset; remove the composite score; suppress unsupported authored events; removals per ADR-0013; reference-suite structure with the audit's 3,024-case oracle; documentation lint for forbidden claims.
- **Technical requirements:** no schema change beyond snapshot/simulation digests; deprecation then `410`.
- **Affected components:** `core.py`, `designer.py`, `api.py`, `training.py`, `correlation.py`, `resilience.py`, `incidents.py`, `static/app.js`, `static/console.js`, Helm, tests, CI.
- **Dependencies:** D-02.
- **Architectural decisions:** ADR-0003, ADR-0013.
- **Tasks:** (1) single prospective validator for all legacy writers; (2) revision-checked relationship import; (3) rank before page in the patch plan; (4) correlation precedence; (5) digest-bound historical views; (6) envelope helper on legacy analytical routes; (7) removals with export; (8) docs lint; (9) port the oracle into `tests/reference/`.
- **Acceptance criteria:** AC-0.1 … AC-0.8.
- **Automated testing:** audit probes A, B and C as regression tests; Playwright historical-overlay test; F1 reference suite in CI.
- **Security:** removed routes and dependencies; no orphaned RBAC paths.
- **Migration:** data retained; exports for removed features (MIGRATION_STRATEGY §5).
- **Risks/limitations:** marketing copy must change; the legacy console stays limited.
- **Definition of done:** AC-0.* green in CI; audit items D1, D4, A8, A12, A13, A14 closed with test references.

## Increment 1: Unified model, change core and simulation core (≈ 12 w, MVP)

- **Business objective:** deliver the unified versioned model, change validation at F1, and the **Simulation Workbench** with custom scenarios over time, so the product simulates from its first release.
- **Functional scope:** FR-001–012, 019, 021, 030, 031, 036, 042, 060, 062–064, 070, 072, 073, 082, 083, 103, 106, 112, 113, 117, 119–122, 126, 129–133, 135, 137, 138; NFR-01, 03, 04, 06, 09. UC-01 (non-config sources), UC-06 (lifecycle and HA at F3), UC-09 (F1), UC-S.
- **Technical requirements:** manifests, revisions, branches (ADR-0002); Postgres job queue (ADR-0006); `/api/v2` and OpenAPI file; engine contract and registry (ADR-0014); logical engine v2 (k-of-n, three-valued, incremental SPOF); temporal kernel and scenario runtime (ADR-0005); lifecycle machines; preflight; aggregation (SIMULATION_FIDELITY §5.2); risk acceptance; invariants (F0/F1); checks registry with ported architecture-review rules; TypeScript SPA shell (D-04) with Workbench, change editor, diff and report.
- **Affected components:** new `model/`, `changes/`, `engines/{contract,logical,temporal}/`, `scenarios/`, `validation/`, `jobs/`, `reports/`, `api/v2/`, `ui/`; refactored `core.py`, `designer.py`, `iac.py`, `sbom.py`, `store.py`, `migrations.py`, `webhooks.py`.
- **Dependencies:** Increment 0; RLS design (O-1) agreed. No customer data yet.
- **Architectural decisions:** ADR-0001, 0002, 0003, 0005, 0006, 0008, 0012, 0014.
- **Tasks:** (1) entity schemas, canonical serialization, content hashing; (2) manifest/revision store with digest chain and no-op rule; (3) whole-revision validator; (4) change-set ops and materialization; (5) project → workspace migration with equivalence check; (6) engine contract, registry, conformance kit; (7) logical engine v2; (8) temporal kernel, checkpoints, lifecycle machines, scenario DSL; (9) profiles, preflight, aggregation, risk acceptance, invariants; (10) reports; (11) API v2 and SSE; (12) UI: Workbench, change editor, diff, report.
- **Acceptance criteria:** AC-1.1 … AC-1.54 (AC-1.45 – AC-1.54 added in Project Phase 3.1).
- **Automated testing:** property tests (hash/diff/apply/revert round trips; aggregation truth table); migration equivalence on all 10 examples plus reference graphs; job crash/retry; OpenAPI contract tests; kernel determinism and checkpoint equivalence; engine conformance suite with a fake engine; Playwright E2E for both the propose → validate → report and scenario → timeline flows.
- **Security:** INSERT-only revisions and audit for the runtime role; `change:approve` vs `change:accept-risk`; change-set and scenario size limits; run bounds.
- **Migration:** on-demand workspace migration; legacy model routes become read-only per migrated project.
- **Risks/limitations:** early schema churn (versioned schemas and upcasters); F1/F3 only, so network checks are `NOT_EVALUATED`, network profiles fail preflight, and network changes cannot reach `PASS` in this phase (by design).
- **Definition of done:** UC-09 (F1), UC-06 (F3) and UC-S pass end to end via API, CLI and UI on migrated examples; AC-1.* green.

## Increment 2: Network configuration analysis, L3 and L2 domains (≈ 13 w, MVP)

- **Business objective:** first commercial network slice: **firewall replacement without regressions (UC-04)** and core router replacement (UC-02) at F2, plus VLAN broadcast-domain analysis, with real configs, from the Workbench and CI.
- **Functional scope:** FR-013–015, 023, 033–035, 061 (config ops), 064 (F2), 067, 069, 074, 090, 111, 114, 118, 123, 125, 127 (reachability), 136, 139; NFR-07.
- **Technical requirements:** Batfish service behind the engine contract (pinned digest, internal-only); snapshot builder keyed by `manifest_id`; coverage gate; in-house L2 engine (domains and consistency); FRR + `linux-ns` calibration harness in CI; keyed redaction with key custody (ADR-0011); blob store with envelope encryption; topology entities, config extraction, neighbour import, NetBox adapter; initial vendor profiles (D-03) with reference cases; CLI.
- **Affected components:** `engines/network/`, `engines/l2/`, `engines/lab/` (CI harness client), `ingest/{device_configs,neighbors,netbox}`, `platform/keys`, `profiles/`, validation checks, UI (policy diff, zone matrix, path and L2 views), Compose/Helm.
- **Dependencies:** Increment 1; **gates O-1 and O-2 before any customer config**; **spikes S1–S5 go/no-go before Batfish-dependent tasks 3–7**; D-03; D-12.
- **Architectural decisions:** ADR-0004, ADR-0007 (CI harness), ADR-0011, ADR-0015.
- **Tasks:**
  1. **Spikes S1–S5 (go/no-go; specified in docs/reviews/TECHNICAL_FEASIBILITY_PLAN.md; executed in Project Phase 4). Performed 2026-12-11: [result record](../reviews/spikes/S1-S5-H1-2026-12-11.md); G1–G8 pass with conditions, G9 partial; D-09 open.** S1 functional reference topologies; S2 memory and time; S3 L2/STP structures; S4 maintenance and version pairing; S5 cloud configuration support. Results must be recorded and linked from ADR-0004. On failure: narrow the vendor set or evaluate an alternative L3 engine behind the contract. Increment 1 deliverables are unaffected.
  2. Keyed redaction, key custody, KMS and file KEK, canaries (can run in parallel with task 1).
  3. Batfish adapter, normalized types, coverage gate.
  4. Topology entities and extraction; L1 import; NetBox adapter.
  5. L2 engine (domains, consistency, split detection).
  6. Calibration harness (FRR, namespaces, Linux bridge) producing reference results in CI.
  7. Checks and ops (CHANGE_VALIDATION §4.5 Increment 2 row); F2 invariants; HA config-variant support in the kernel.
  8. Examples 03, 07 and 08 extended with configs (fictional addressing).
  9. UI views; post-change verification; CLI.
- **Acceptance criteria:** AC-2.1 … AC-2.29 (AC-2.29 added in Project Phase 3.1).
- **Automated testing:** per-profile reference cases cross-checked against harness results; Batfish service-container CI job; golden normalized results; redaction canary scan; dictionary-resistance test; key-separation tests; 300-device performance baseline (recorded, not claimed).
- **Security:** O-1, O-2; Batfish isolation; no key material outside the ingest worker; KEK unwrap audit.
- **Migration:** legacy network assets get generic profiles until configs are imported.
- **Risks/limitations:** spike outcome unknown; vendor coverage gaps (many honest `UNKNOWN`s); missing L1 data weakens adjacency; no STP until Increment 5; no timing beyond declared parameters.
- **Definition of done:** UC-04 and UC-02 (F2) pass end to end on reference topologies, each with one `FAIL` with correct witnesses and one `UNKNOWN`/`INCOMPLETE` case; L2 domain-split case passes; spike results linked; CI exit codes correct.

## Increment 3: Service coupling, fleet and multi-change validation (≈ 10 w, MVP end)

- **Business objective:** connect network and L2 changes to business-service impact; deliver VLAN migration, fleet patching, simultaneous changes, network SPOF, architecture comparison and reachability-aware exposure, completing the MVP.
- **Functional scope:** FR-016, 017, 022, 032, 037, 050 (full), 053, 054, 061 (VLAN, fleet ops), 066, 068, 094 (relay), 105, 124 (F1).
- **Technical requirements:** `FlowRequirement` coupling (three-valued); fork-based network SPOF with budget; profile renderers (EOS, IOS) for structured VLAN ops; wave planner; composition and interactions; univers matching; exposure and exposure deltas; DHCP relay checks; hardware profile fit.
- **Affected components:** `engines/logical`, `engines/network`, `engines/l2`, `engines/temporal`, `vuln`, `changes`, `validation`, UI (service impact, comparison, waves timeline, exposure).
- **Dependencies:** Increment 2.
- **Architectural decisions:** ADR-0008, ADR-0010.
- **Tasks:** flow model and header expansion; coupling; SPOF sweep; renderers; L2 + flow integration for VLAN moves; wave planner; composition; univers migration; exposure; DHCP relay; hardware fit; comparison report; flow suggestion queue.
- **Acceptance criteria:** AC-3.1 … AC-3.14.
- **Automated testing:** reference cases (dual path, shared switch, VLAN prune, fleet-12, interaction pair, exposure opening, relay ACL); version fixtures (deb, rpm, semver, pypi).
- **Security:** flow evidence treated as sensitive; same encryption.
- **Migration:** suggested change sets to promote `Requires` to `FlowRequirement` (never automatic); advisories converted to `vers:` ranges.
- **Risks/limitations:** customers lack flow inventories (mitigated by zone invariants and suggestions); STP still `NOT_EVALUATED`.
- **Definition of done:** UC-03, UC-05, UC-09 (F2), UC-10 and UC-11 pass end to end; MVP release readiness review (Track O gates O-1–O-4 passed).

## Increment 4: Resilience, DR, capacity, latency, cost, compatibility (≈ 10 w)

- **Business objective:** DR plan validation against RTO/RPO; capacity and headroom under failure; architecture cost comparison; declared compatibility checks.
- **Functional scope:** FR-018, 025, 038, 095–098, 101, 102 (F5 import).
- **Technical requirements:** continuity entities, recovery procedures as plans, DR checks, restore-evidence freshness; capacity engine (demands over F2 paths, failure cases, latency sums, compute N+k); cost aggregation (declared); compatibility constraint evaluation; F5 import of test results.
- **Affected components:** `model`, `engines/{temporal,capacity}`, `scenarios`, `validation`, `reports`, UI.
- **Dependencies:** Increment 1 (DR), Increment 3 (capacity needs flow paths).
- **Architectural decisions:** ADR-0005, ADR-0014.
- **Tasks:** entities; procedure editor; DR checks; evidence import; capacity engine; latency; compute N+k; cost; constraints; retire legacy recovery routes.
- **Acceptance criteria:** AC-4.1 … AC-4.11.
- **Automated testing:** analytic DR, utilization and latency cases; stale-evidence case; constraint fixtures.
- **Security:** evidence attachments size- and type-checked and encrypted.
- **Migration:** legacy recovery scenarios archived as read-only history.
- **Risks/limitations:** results depend on declared demands and durations, labelled; no packet-level performance.
- **Definition of done:** UC-08 passes; capacity, cost and compatibility cases pass; reports never say "verified" without fresh F5 evidence.

## Increment 5: L2 control plane and infrastructure service behaviour (≈ 10 w)

- **Business objective:** spanning-tree and loop analysis for switch changes; DNS/DHCP behaviour; host service exposure.
- **Functional scope:** FR-091–094 (scope), 100 (DHCP sizing), 115, 124 (F2, conditional on spike S5).
- **Technical requirements:** STP extraction per profile; steady-state STP algorithm; loop detection; calibration against Linux bridge and mstpd in the harness; services engine (zone and resolver import, resolution, DHCP scopes); host listeners and host firewall where supported.
- **Affected components:** `engines/l2`, `engines/services`, `ingest` (zone files, resolver configs), profiles, harness, UI.
- **Dependencies:** Increments 2 and 3; spike S3 result.
- **Architectural decisions:** ADR-0015.
- **Tasks:** extractors; STP solver; loop witness; invariants (`stp_root`); services engine; BIND/Unbound/Kea reference runs in the harness; host listener model.
- **Acceptance criteria:** AC-5.1 … AC-5.7.
- **Automated testing:** STP calibration matrix; loop cases; DNS and DHCP reference cases against real services in the harness.
- **Security:** zone files may contain sensitive names; same handling as configs (no secrets expected; entropy scan applied).
- **Migration:** none.
- **Risks/limitations:** vendor STP deviations (PVST+ details), resolver-specific behaviour; convergence timing still declared or F4.
- **Definition of done:** STP and loop cases agree with calibration; DNS/DHCP behaviour cases pass.

## Increment 6: Cyber defence scenarios and synthetic telemetry (≈ 10 w)

- **Business objective:** topology-faithful attack scenarios, synthetic telemetry, detection coverage, IDS/IPS coverage, endpoint populations.
- **Functional scope:** FR-024, 039, 040, 099, 100, 126 (identity graph), 128.
- **Technical requirements:** identity entities; playbook DSL; security engine on the kernel; OCSF generators per telemetry capability; endpoint groups; sensor coverage; Sigma evaluation; investigation workspace reuse; SIEM export safeguards.
- **Affected components:** `engines/security`, `scenarios`, `vuln`, `exercises` (investigation reuse), UI.
- **Dependencies:** Increments 1–3.
- **Architectural decisions:** ADR-0009.
- **Tasks:** identity model; five reference playbooks; generators; ground truth; scoring; sensors; Sigma; endpoint groups.
- **Acceptance criteria:** AC-6.1 … AC-6.9.
- **Automated testing:** precondition and control effects; OCSF schema validation; source consistency; determinism; endpoint-group scale.
- **Security:** simulation labelling; export confirmation; no executable content.
- **Migration:** legacy incident runs remain viewable.
- **Risks/limitations:** realism limited to schema and causality; detection results are not production efficacy.
- **Definition of done:** UC-07 passes; changing a firewall rule or EDR control changes the outcome and the emitted events.

## Increment 7: Professional training (≈ 8 w)

- **Business objective:** practical professional training on realistic infrastructure, built on the scenario engine.
- **Functional scope:** FR-104, 127 (OT exercises); reuse of teams, learning paths, competency and investigation.
- **Technical requirements:** exercise format (scenario + objectives as checks + roles + injects); instructor controls (pause, inject, reveal); trainee actions as audited change-set ops and investigation actions; scoring from ground truth; debrief from causal logs; template estates; redacted copies of customer revisions.
- **Affected components:** `training/`, `scenarios`, `exercises` (migration), UI.
- **Dependencies:** Increments 1 and 6.
- **Architectural decisions:** ADR-0013.
- **Tasks:** exercise model; instructor and trainee UI; scoring; debrief; migration of frozen training data; three reference exercises (outage, change gone wrong, intrusion).
- **Acceptance criteria:** AC-7.1 … AC-7.5.
- **Automated testing:** objectives evaluated on state; topology changes alter expected outcomes; role permissions; migration counts.
- **Security:** trainee isolation per workspace; training copies use redacted data only.
- **Migration:** frozen teams, learning paths and competency records migrated.
- **Risks/limitations:** training fidelity equals engine fidelity, and this is shown to trainees.
- **Definition of done:** UC-T passes end to end with three reference exercises.

## Increment 8: Emulation and isolated execution tier (≈ 12 w, advanced optional)

- **Business objective:** opt-in higher fidelity for bounded, high-risk subgraphs; real services, microVM canaries and IDS execution; extended calibration.
- **Functional scope:** FR-041, 102 (F4), 107–110.
- **Technical requirements:** lab runner agent; `LabSpec` builder with FRR stubs; backends `nos-container`, `frr`, `linux-ns`, `linux-service`, `microvm`; probes; observation collection; isolation host; licence review of GPL tooling distribution.
- **Affected components:** `engines/lab`, lab host deployment, UI.
- **Dependencies:** Increment 2 (harness), Increments 5–6 for service and IDS use; D-07.
- **Architectural decisions:** ADR-0007.
- **Tasks:** runner; backends; probes; teardown verification; isolation probe; microVM pipeline; Suricata pipeline.
- **Acceptance criteria:** AC-8.1 … AC-8.6.
- **Automated testing:** nightly lab CI; isolation and cleanup verification.
- **Security:** SECURITY_AND_ISOLATION §6; O-8.
- **Migration:** none.
- **Risks/limitations:** licensing, resource cost, indicative timing.
- **Definition of done:** two vendor profiles calibrated against F4; subgraph emulation, microVM canary and IDS run complete with isolation verified.

## Track O: Operations and security gates

| Gate | Content | Required before |
|---|---|---|
| O-1 | RLS, role separation, cross-tenant matrix | Any customer data |
| O-2 | Keyed redaction, key custody, canary and dictionary-resistance tests | Any customer configs |
| O-3 | Release provenance (one digest built, scanned, SBOM'd, signed, approved) | First pilot |
| O-4 | Platform DB backup/restore with measured RPO/RTO; upgrade rehearsal | First pilot |
| O-5 | Measured performance envelope (NFR-02/03) incl. analysis and simulation jobs | GA |
| O-6 | Platform SLIs and alerts (job lag, workers, Batfish, pool, webhooks, retention, KEK unwrap anomalies) | GA |
| O-7 | Retire custom OS backports when vendor packages pass gates. **OpenSSL backport retired 2026-12-02** (vendor 3.5.10-r0 supersedes it; `docs/security-backports.md`); **the SQLite backport retired 2026-12-03** (SQLite removed from the production image) | When available |
| O-8 | Lab-tier isolation probe on the target host | Increment 8 in production |
| O-9 | Licence review: GPL tooling in the lab tier; Sigma rule content (DRL) and pySigma (LGPL) | Increment 6 (Sigma) / Increment 8 customer release |
| O-10 | Image vulnerability gate green without unapproved suppressions (D-14 for CVE-2026-119586) | First pilot; any image publication |
