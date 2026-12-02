# Review of the independent audit

**Status:** Proposed. Updated in the corrective review: A2, A16, A18 and A20 dispositions revised to match MASTER_SPEC_RECONCILIATION.

**Scope.** All eight reports in `docs/audit/` (revision `19ef49f`), cross-checked against the source at `b6cc1b8`. The only change between those revisions is the audit documents themselves, so the audit's source references still apply.

**Method.**
1. Ran the full suite: `python -m unittest discover -s tests` → **115 tests, OK, 3 skipped** (PostgreSQL-dependent). That matches the audit's count.
2. Re-ran the audit's distinguishing probes against a temporary SQLite database. Results are below.
3. Read the cited code paths for every finding that affects an architectural decision.

**Verdicts.** **CONFIRMED** means reproduced or verified in code, and accepted. **ESCALATED** means confirmed, but this review assigns it more weight than the audit did. **CHALLENGED** means the facts are confirmed but the audit's recommended disposition is rejected or changed. **REJECTED** means the finding does not hold. No finding was rejected on its facts. The audit is accurate. Most disagreements concern disposition and priority, because the audit judged the product against its *current* positioning (a dependency workbench plus training), and this specification moves it to *change validation*.

## 1. Reproduced probes (this review)

| Probe | Audit claim | Observed here | Verdict |
|---|---|---|---|
| D1 · retype host via CSV | Import accepted, editor save returns 422 | `retype import 200 committed=True`, `save 422` | CONFIRMED |
| Relationship CSV replace without revision | Stale replacing write possible | `POST relationships/import` with empty body committed (200) with no revision argument | CONFIRMED |
| D4 · patch queue truncation | 500 of 501 returned; highest-impact asset missing | `500 False` | CONFIRMED |
| D5 · additive Compose import | Removed dependency persists | 1 edge remains after re-import without it | CONFIRMED |
| D6 · idle scheduler writes | Every project updated | 2 updates for 2 idle projects | CONFIRMED |
| Historical overlay staleness | Stale state held in browser memory | `static/app.js:3–5` holds `staleSnapshots` in a JS `Set`, reset at line 148 | CONFIRMED |
| Engine inputs | Propagation consumes only IDs, relation type and group | `core.dependency_model` / `core.propagate` (`core.py:386–446`) read nothing else | CONFIRMED |
| Version matching | Literal string comparison | `core.findings`: `if version and version != v["affected_version"]` | CONFIRMED |
| Snapshot content | Assets, relationships and controls only | `api.py:361–367` | CONFIRMED |

## 2. Finding-by-finding disposition

| # | Audit finding (report) | Audit disposition | This review | Rationale and evidence |
|---|---|---|---|---|
| A1 | Failure engine is a correct Boolean fixpoint; 3,024-case oracle, zero mismatches (SIMULATION_ACCURACY) | Retain as named logical model | **CONFIRMED** | The algorithm is sound and well tested (`tests/test_redundancy.py`). It becomes the F1 engine ([ADR-0008](adr/0008-typed-dependency-requirements.md)), extended with k-of-n and flow requirements. |
| A2 | No forwarding, routing, ACL or protocol model (SIMULATION_ACCURACY, PRODUCT_ASSESSMENT) | P2.1, after one independent network claim is validated | **CHALLENGED: priority** | The target product's primary use cases (UC-02/03/04) are impossible without configuration-derived network analysis. Deferring it to P2 means the product never becomes a change-validation tool. This review agrees with the audit's *method* (one calibrated claim before expanding) and moves L3 analysis into Increment 2 using an existing engine (Batfish, [ADR-0004](adr/0004-batfish-for-configuration-analysis.md), pending its spike), with in-house L2 ([ADR-0015](adr/0015-in-house-layer2-engine.md)) and FRR/namespace calibration alongside, all behind the engine contract ([ADR-0014](adr/0014-engine-contract-and-capability-registry.md)). |
| A3 | One JSON document per project is the unit of persistence and locking (ARCHITECTURE_ASSESSMENT) | Refactor: give high-write histories their own keys | **ESCALATED: replace** | Change sets, branches, revision diffs and multi-revision analysis need entities addressable by revision. Splitting histories out of the document fixes contention but leaves the model unversionable at entity granularity. Model persistence is replaced by content-addressed revisions ([ADR-0002](adr/0002-revision-history-and-content-manifests.md)). Transaction discipline, migrations and audit are kept. |
| A4 | Snapshot quota (25), no lifecycle (TECHNICAL_DEBT D3) | Archive or rotate | **CONFIRMED, superseded** | Revisions are deduplicated by content hash, so an unchanged model creates no new revision. Retention applies only to unreferenced revisions. |
| A5 | D1 split validation paths | Single prospective validator | **CONFIRMED** | Increment 0 deliverable. Every writer goes through the change-set path from Increment 1 onward. |
| A6 | D2 inconsistent size limits (10,000 import vs 1,000 edit/analysis) | Publish an envelope | **CONFIRMED** | One declared envelope per operation, enforced at admission ([FUNCTIONAL_REQUIREMENTS](../product/FUNCTIONAL_REQUIREMENTS.md) NFR-03). |
| A7 | D4 queue truncated before ranking | Rank full population | **CONFIRMED** | Increment 0 fix. |
| A8 | Evidence precedence: unknown-version row suppresses exact package match (FEATURE_INVENTORY) | Fix precedence | **CONFIRMED** | Increment 0 fix. Version semantics replaced with ecosystem-aware ranges ([ADR-0010](adr/0010-version-semantics-with-univers.md)). |
| A9 | D5 IaC import is additive, so deletions are invisible | Explicit semantics for removals | **CONFIRMED** | Imports produce a change set containing deletes, which goes through review ([CHANGE_VALIDATION §3](CHANGE_VALIDATION.md)). |
| A10 | D6 idle writes; Kubernetes I/O inside project lock | Skip idle writes; claim/act/settle | **CONFIRMED** | Postgres job queue with short claim transactions ([ADR-0006](adr/0006-postgres-job-queue.md)). |
| A11 | D7 scheduled regression re-evaluates two immutable snapshots | Retire as drift signal | **CONFIRMED** | Replaced by invariants evaluated on each new revision. |
| A12 | Historical overlay mixes revisions (PRODUCT_ASSESSMENT) | Render from one snapshot | **CONFIRMED** | Result envelope binds every view to a revision (and its manifest). Increment 0 fix in the legacy console. |
| A13 | Composite "resilience score" mixes availability with control lower bounds | Separate them | **ESCALATED: remove** | A single number with mixed units invites misuse in approval decisions. The composite is removed. Its parts are reported separately with units. |
| A14 | Custom incident emits a scripted "dependent degraded" event contradicting topology | Derive events from run state | **CONFIRMED** | General rule: no authored text may be presented as a simulated fact ([ADR-0009](adr/0009-state-derived-synthetic-telemetry.md)). |
| A15 | Incident risk/cost/timing are fixed increments (MOCKED) | Keep, label as instructional | **CHALLENGED: freeze** | Labeling is necessary but insufficient. These numbers have no counterpart in the target product, so they are frozen in a legacy exercise module, excluded from reports and replaced by state-derived security scenarios (Increment 6) and training exercises (Increment 7). |
| A16 | Incident command, teams, learning paths FULLY FUNCTIONAL (FEATURE_INVENTORY) | Retain | **CHALLENGED: freeze, then rebuild** | They work, but 26 authored scenarios built on a demo topology are disconnected from the customer's infrastructure. The authored catalogue is frozen. Professional training is rebuilt on the scenario engine in Increment 7, reusing teams, learning paths and competency ([MASTER_SPEC_RECONCILIATION §5](MASTER_SPEC_RECONCILIATION.md) #14). |
| A17 | Quick drills SUPERFICIAL; cluster Job UNNECESSARY | Consolidate drills; remove Job | **ESCALATED: remove both** | One multiple-choice question with an obviously wrong option has negligible value. `docs/product-strategy.md` §5 already marked them as removal candidates. |
| A18 | Synthetic per-asset Kubernetes Deployments, profile chosen by hostname substring (SIMULATION_ACCURACY) | Retain controller boundary, label fixtures | **CHALLENGED: remove runtime** | The desired replica count (0/1) is computed from the graph result, so the cluster re-expresses a logical answer at real infrastructure cost and adds no fidelity. Removed. Replaced by a lab runner contract for genuine emulation and isolated execution (FRR, namespaces, real services, microVMs): a CI calibration harness from Increment 2 and an opt-in tier in Increment 8 ([ADR-0007](adr/0007-emulation-and-isolated-execution-tier.md)). |
| A19 | Protocol Compose exercise: real transactions, fixed topology | Keep as fixtures | **CONFIRMED** | Moved to `tests/integration/` scope. Not a product feature. |
| A20 | AI mentor and drafts PARTIALLY FUNCTIONAL | Keep optional; consolidate transports | **CHALLENGED: disable by default** | Not on any target use case's critical path, and it sends infrastructure context to third parties. The provider registry is kept behind a feature flag. The mentor is removed. Open decision **D-06**. |
| A21 | Control framework views (6 frameworks over 7 themes) | Keep checklist; require coverage evidence | **CHALLENGED: remove framework views** | Illustrative mappings create compliance-claim liability. Control *records* become `SecurityControl` entities that engines consume. |
| A22 | Email/file/behavior triage PARTIALLY FUNCTIONAL | Retain bounded intake | **CHALLENGED: remove** | Commodity, off the core loop, and an extra untrusted-parser attack surface. The investigation workspace (provenance-tagged records) is kept. |
| A23 | Database-enforced tenant isolation MISSING (SECURITY_ASSESSMENT) | Agree an isolation contract | **ESCALATED** | Network configs contain secrets and topology that customers treat as highly sensitive. PostgreSQL row-level security plus import-time redaction become Track O gates before any customer configuration is ingested ([ADR-0011](adr/0011-tenant-isolation-and-config-redaction.md)). |
| A24 | Single API deployable; no broker needed | Keep | **CONFIRMED** | Modular monolith plus a worker role from the same image ([ADR-0001](adr/0001-modular-monolith-with-workers.md)). The only new deployable is the Batfish service, an external engine. |
| A25 | OS library backports add release burden | Retire when vendor packages pass gates | **CONFIRMED** | Track O. |
| A26 | Load check measures one GET route only | Publish an envelope on mixed load | **CONFIRMED** | Track O, with analysis-job throughput added (Batfish dominates cost). |
| A27 | Public demo is MOCKED | Keep separate | **CONFIRMED** | Must not be used as acceptance evidence ([ACCEPTANCE_CRITERIA](../testing/ACCEPTANCE_CRITERIA.md) §1). |
| A28 | Recovery checkpoint stores only a failed-ID set; DR MISSING | Require restore oracle | **CONFIRMED** | Increment 4 separates *plan consistency* (F3) from *verified recoverability* (F5 imported restore evidence). |

## 3. Gaps the audit did not cover

1. **No change object.** Nothing in the code represents an intended change. "Candidate" is just another snapshot, with no operations, author, intent or diff. This is the central missing concept for the target product ([CHANGE_VALIDATION](CHANGE_VALIDATION.md)).
2. **No interfaces, links, addresses or VRFs as entities.** The asset record has a free-text `ip_address` and a single `vlan`. Device-level change validation needs `Interface`, `Link`, `Vlan`, `Prefix` and `Vrf` ([INFRASTRUCTURE_DOMAIN_MODEL](INFRASTRUCTURE_DOMAIN_MODEL.md)).
3. **No notion of a traffic requirement.** A dependency `app → db` cannot express "app needs TCP/5432 to db". So a firewall change can never affect a business service. That link is the core of [ADR-0008](adr/0008-typed-dependency-requirements.md).
4. **No time.** The only clock is the incident runner's fixed +5 minutes. Maintenance windows, rolling patching, failover timers and RTO all need a temporal engine ([ADR-0005](adr/0005-in-house-deterministic-event-kernel.md)).
5. **Raw device configuration is not ingested at all.** IaC import discards resource configuration by design (`iac.py` docstring "never … retain raw source"). Configuration-derived analysis needs raw configs, so the decision is reversed under strict redaction and encryption controls ([ADR-0011](adr/0011-tenant-isolation-and-config-redaction.md)).
6. **Asset type drives no behavior.** `type` affects placement validation only (`core.placement_errors`). A router and a server fail identically. The capability model fixes this ([DEVICE_CAPABILITY_MODEL](DEVICE_CAPABILITY_MODEL.md)).
