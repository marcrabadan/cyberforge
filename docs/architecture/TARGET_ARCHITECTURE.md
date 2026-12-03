# Target architecture

**Status:** Proposed. Revised in the corrective review. **Related ADRs:** all (`adr/`). **Defers to:** [SIMULATION_FIDELITY](SIMULATION_FIDELITY.md). **Product identity:** [MASTER_SPEC_RECONCILIATION §3](MASTER_SPEC_RECONCILIATION.md).

## 1. Architectural drivers

| Driver | Consequence |
|---|---|
| CyberForge is an infrastructure **simulation**, architecture **validation** and cyber **defence** platform | One unified model and one engine stack serve three pillars: Simulation Workbench, change and architecture validation, defence and training |
| Credibility over breadth | Multi-fidelity engines behind one contract; mandatory result envelope; verdict aggregation that can never `PASS` unevaluated gating checks |
| Extensibility without model replacement | Engine contract and capability registry ([ADR-0014](adr/0014-engine-contract-and-capability-registry.md)); engines read model views and never own facts |
| Reuse proven engines where they exist | Batfish for L3 analysis; FRR, Linux bridges and namespaces, real services and microVMs in the lab tier; in-house only where nothing suitable exists (event kernel, L2/STP steady state, flow-level capacity) |
| Self-hostable, modest footprint, regulated customers | Modular monolith, PostgreSQL, no broker, air-gapped install possible |
| Sensitive inputs (device configs, topology) | Keyed redaction at ingest, separate key custody, encryption at rest, RLS, internal-only engines |
| Long-running analysis and simulation | Asynchronous jobs; the API never blocks on engines; no external I/O inside DB transactions |

## 2. System context

```mermaid
flowchart LR
  subgraph Users
    NE[Network / platform engineers]
    SA[Security architects]
    CAB[Change managers / CAB]
    RES[Resilience / DR leads]
    SOC[SOC analysts / trainees / instructors]
  end
  subgraph Sources[Customer sources - imported, never actively scanned]
    CFG[Device config repos / backups]
    NB[NetBox / Nautobot / CMDB]
    IAC[IaC: K8s, Terraform plan, Compose, Ansible]
    SBOM[SBOM / installed software / Ansible facts]
    EVD[Restore tests, flow logs, hit counts, CI test results]
  end
  CF[(CyberForge)]
  IDP[Enterprise IdP - OIDC / SCIM]
  CI[CI/CD and change tooling]
  SIEM[SIEM - optional synthetic event export]
  ADV[Advisory feeds - opt-in]
  KMS[KMS / HSM - key custody]
  Users --> CF
  Sources --> CF
  IDP --> CF
  CI <-->|change set in, verdict out| CF
  CF -.-> SIEM
  CF -.->|consented public identifiers| ADV
  CF -->|wrap / unwrap keys| KMS
```

CyberForge never connects to customer production devices.

## 3. Containers and modules

```mermaid
flowchart TB
  UI[Web UI - Simulation Workbench, Validation, Defence, Training]
  CLI[cyberforge CLI]
  subgraph APP[cyberforge image - one codebase]
    API[API role]
    WRK[Worker role: ingest, analysis, simulation]
  end
  PG[(PostgreSQL - model, runs, jobs, audit; RLS)]
  BLOB[(Blob store - encrypted configs and artifacts)]
  BF[Batfish - internal only]
  LAB[Lab runner host - Increment 2 CI harness; Increment 8 opt-in tier]
  EXT[External simulators - optional, e.g. ns-3 adapter]
  UI --> API
  CLI --> API
  API --> PG & BLOB
  WRK --> PG & BLOB
  WRK -->|service class| BF
  WRK -.->|service class| EXT
  WRK -.->|lab class| LAB
```

| Container | Responsibility | Notes |
|---|---|---|
| **API role** | Authn/authz, commands and queries, preflight, job submission, results, SSE | Stateless; **no access to redaction keys** |
| **Worker role** | Ingest (incl. redaction), engine execution, scenarios, reports, webhooks, retention | Per-queue concurrency. The ingest queue is the only holder of unwrapped redaction keys. |
| **PostgreSQL** | System of record, job queue, RLS | SQLite only for single-user development without F2 engines |
| **Blob store** | Redacted configs, snapshot bundles, artifacts | Filesystem or S3 API; per-workspace envelope encryption |
| **Batfish** | L3 configuration analysis (F2) | Pinned digest, internal-only, behind the engine contract ([ADR-0004](adr/0004-batfish-for-configuration-analysis.md)) |
| **Lab runner** | F4 emulation and isolated execution: containerlab, FRR, Linux namespaces and bridges, real services, microVMs | Increment 2: CI calibration harness only. Increment 8: opt-in customer tier on a dedicated host ([ADR-0007](adr/0007-emulation-and-isolated-execution-tier.md)). |
| **External simulators** | Optional adapters (e.g. packet-level) | EXTERNAL INTEGRATION; registered through the engine contract |

### 3.1 Package layout (modular monolith)

```
cyberforge/
  platform/      auth (oidc, access, SCIM), tenancy/RLS, audit, http guard, settings, telemetry, keys (KEK/DEK, redaction keys)
  model/         entities, manifests, revisions, branches, whole-revision validation, diff, ModelView
  ingest/        adapters (csv, netbox, device_configs, neighbors, iac/*, sbom, facts, evidence) + redaction
  changes/       change-set ops, composition, conflicts, materialization, risk acceptance
  engines/
    contract.py  Engine protocol, normalized result types, registry
    logical/     F1 requirements solver, SPOF, common-mode
    temporal/    F3 event kernel, plan executor, lifecycle machines, scenario runtime
    network/     F2 Batfish adapter (L3)
    l2/          F2 in-house L2 domains (MVP), STP and loops (Increment 5)
    services/    F2 DNS resolution, DHCP scopes, host listeners (Increment 5)
    capacity/    F2 flow-level utilization, latency, compute N+1, declared cost (Increment 4)
    security/    F3 adversary playbooks, synthetic OCSF telemetry (Increment 6)
    lab/         F4 lab runner client and LabSpec builder
  vuln/          advisories, univers matching, applicability, exposure
  validation/    checks, profiles, preflight, invariants, aggregation
  scenarios/     scenario DSL, runs, checkpoints, branching (Simulation Workbench backend)
  training/      Increment 7: exercises on the scenario engine (reuses teams, learning, investigation)
  jobs/  reports/  api/v2/  api/legacy/
  exercises/     FROZEN legacy authored training
```

**Dependency rule** (import-linter in CI): `engines/*` depend only on `engines/contract` and `model` read interfaces. `validation`, `scenarios` and `training` orchestrate engines through the registry only. `api` contains no domain logic.

## 4. Three workflows, one engine stack

| Workflow | Entry | Orchestrator | Engines | Output |
|---|---|---|---|---|
| **Simulation Workbench** (Simulate) | Scenario on any revision | `scenarios` | Temporal kernel as conductor; F1/F2 engines on state changes; recorded F4/F5 observations as parameters | Event log, state intervals, service timelines, checkpoints, branches |
| **Change and architecture validation** (Validate) | Change set + profile | `validation` | Any registered engines per profile; plan execution through the scenario runtime | Verdicts, witnesses, report |
| **Defence and training** (Defend) | Security scenario, exposure analysis, exercise | `scenarios`, `vuln`, `training` | Security engine, network/L2 engines, temporal kernel | Adversary state, synthetic telemetry, exposure, exercise records |

## 5. Data flow of a change validation

```mermaid
sequenceDiagram
  participant U as User/CLI
  participant A as API
  participant Q as Job queue
  participant W as Worker
  participant R as Engine registry
  participant E as Engines (logical, temporal, Batfish, L2, ...)
  U->>A: POST change-set (base_revision_id, ops)
  A->>Q: enqueue materialize
  W->>W: apply ops → prospective manifest; whole-revision validation; no-op rule
  W->>W: create revision (ULID, manifest_id, parent, digest)
  U->>A: POST validations (profile)
  A->>R: preflight (capabilities × scope)
  alt gating check not evaluable and allow_incomplete=false
    A-->>U: 422 profile-not-runnable (missing engines/capabilities)
  else
    A->>Q: enqueue validate
    W->>R: plan per engine
    W->>E: execute (cached by manifest_id where possible)
    W->>W: aggregate (FAIL > INCOMPLETE > UNKNOWN > PASS), persist immutable run
    A-->>U: SSE progress / run with envelope
  end
```

## 6. Persistence architecture

| Table group | Shape | Mutability |
|---|---|---|
| `workspaces`, `branches` | Branch → `revision_id` | Pointer updated by compare-and-swap |
| `entity_versions` | `PK (workspace_id, content_hash)`, tenant_id, kind, natural_key, body JSONB | Immutable; deduplicated **within a workspace only** (Project Phase 3.1, DATA-01) |
| `manifests` | `PK (workspace_id, manifest_id)` with `manifest_id = sha256(canonical manifest)`, tenant_id, entry count; `manifest_entries(workspace_id, manifest_id, entity_id, content_hash)` | Immutable; deduplicated **within a workspace only** |
| `revisions` | `revision_id` ULID PK, tenant_id, workspace_id, `(workspace_id, manifest_id)` FK, parent_revision_ids[] (same workspace), change_set_id, author, created_at, revision_digest | Immutable; the runtime role has INSERT only |
| `change_sets` | Ops, base revision, state, author, approvals, risk acceptances | Ops immutable once submitted |
| `analysis_runs`, `check_results` | Envelope and results; reference `revision_id` and `manifest_id`; sealed plan, attempt and terminal record (§6.2) | Immutable once sealed |
| `engine_cache` | Keyed by `(workspace_id, engine, engine_version_or_digest, effective_state_digest, inputs_digest)` (§6.3) | Derived; evictable; never shared across workspaces |
| `scenario_runs`, `sim_events`, `checkpoints` | Append-only event log and serialized kernel states | Append-only |
| `observations` | F4/F5 evidence with provenance | Immutable |
| `jobs` | Queue ([ADR-0006](adr/0006-postgres-job-queue.md)); workspace_id, principal, authorization epoch, attempt | Lease-managed; generation-fenced |
| `outbox` | Staged external effects keyed by stable effect ID, attempt and run (§6.2) | Insert under fence; delivered once |
| `audit_events` | Request ID, entity, change-set and revision IDs | Append-only; external export |
| `workspace_keys` | Wrapped DEKs and **wrapped redaction keys** per epoch; KEK reference | Plaintext keys never stored |
| `legacy_projects` | Former `projects` | Frozen |

Every tenant-owned table has `tenant_id` and `workspace_id` and an RLS policy on both ([ADR-0011](adr/0011-tenant-isolation-and-config-redaction.md); workspace authorization per [SECURITY_AND_ISOLATION §3.1](SECURITY_AND_ISOLATION.md)).

**Revision semantics** ([ADR-0002](adr/0002-revision-history-and-content-manifests.md)): content identity is `manifest_id`; history identity is `revision_id`. A → B → A yields three revisions and two manifests. A change set producing the base's manifest creates no revision.

### 6.1 Identity scoping (corrected in Project Phase 2 finalization, finding F-01; narrowed in Project Phase 3.1, DATA-01)

**Project Phase 3.1 correction.** Storage ownership is **workspace-scoped**: content-addressed rows
and blobs are keyed by `(workspace_id, content_hash)`, and one workspace can neither reference nor
pin an object stored by another, even in the same tenant. Cross-workspace deduplication is deferred.
This removes the shared-object race the Project Phase 3 review reported (DATA-01): every bind and
every collection of an object happen under the same workspace serialization domain. The text below
describes the Project Phase 2 tenant scope; read "tenant" as "workspace" for storage identity.

Content addressing is **tenant-scoped**. The same content in two tenants produces two rows with the same hash but different `tenant_id`. Insert paths use `INSERT … ON CONFLICT (tenant_id, content_hash) DO NOTHING`, so one tenant's writes can neither collide with nor reveal another tenant's content. There is no unique-violation, timing or existence path across tenants. Deduplication saves less storage than global deduplication; that cost is accepted, because global dedup is incompatible with RLS and leaks existence information. Hashes are plain SHA-256 of canonical content (not secret). They are never used as access tokens, and every lookup is also filtered by tenant under RLS.

### 6.2 Transaction boundaries and concurrency (F-05)

| Operation | Boundary |
|---|---|
| Blob upload (configs, attachments) | Before the DB transaction; blobs are content-addressed per tenant and unreferenced blobs are collected by GC (§6.4) |
| **Materialization** | One transaction: insert entity versions and manifest entries (idempotent), insert the revision, and, if the change set targets a branch head, compare-and-swap the branch. All or nothing. Keyed by the change set's idempotency key, so a retried job returns the existing revision. |
| Branch update | `UPDATE branches SET head=$new WHERE id=$b AND head=$expected`; zero rows means `409 stale-base` |
| Change-set composition | Composition produces a new change set (ops copied, provenance recorded); materialized like any other. Inputs are never mutated. |
| Analysis/scenario run | Short transactions only: create the run (pins manifests, engine versions, profile versions and the sealed check plan), append results/events, and seal. Engine calls happen **outside** DB transactions. |
| Job claim/settle | ADR-0006 lease protocol; claim increments `attempt` (the fencing generation) |
| **Every published effect** (Project Phase 3.1, DATA-02) | One transaction that locks the job row and the run row and requires `job.attempt = caller attempt AND job.state = 'claimed' AND run.state = 'RUNNING'`. Applies to check results, scenario events, intermediate artifacts and blob bindings, cache writes, external engine results, outbox rows (webhooks, notifications, exports) and the terminal seal. A write that fails the fence changes nothing. **Project Phase 3.2:** the fence also requires that the job and the run exist and that `job.run_id` equals the target run, so a worker of one run can never write into or seal another; a request without a valid job, run and attempt is refused. |
| Logical-op identity | Every published effect carries a stable logical identity (`run, question` for results; `run, logical_op` for events; effect ID for outbox rows). An identical replay is idempotent; a different payload under the same identity is a conflict, recorded, and the check becomes `NOT_EVALUATED (conflict)`. |
| External effects | Written only as outbox rows under the fence; a delivery process reads the outbox. A retried attempt can never create a second logical effect. |
| Terminal seal | Compare-and-set from `RUNNING` in the same transaction that computes the aggregate from committed rows ([SIMULATION_FIDELITY §5.2.3](SIMULATION_FIDELITY.md)). After the seal, every fence fails. |
| **Lock order** (Project Phase 3.2) | Every transaction that touches a run and its jobs locks the run row first, then job rows in ascending id order: claim, lease expiry, every published effect, cancellation, finalization and settlement. Two such transactions then queue on the run row and cannot deadlock. |

Reference model and races: `diagnostics/phase3_1/fencing.py`, run on SQLite and PostgreSQL by
`tests/test_p31_verdict_and_fencing.py` (expired-lease writer, duplicate and conflicting results,
25 concurrent cancel/finalize races) and `tests/test_p31_fencing_regressions.py` (Project Phase 3.2:
cross-run binding, malformed verdicts, controlled publication/cancellation/finalization interleavings).

### 6.3 Cache correctness (F-02)

A cached engine result may be reused only if **every input that can change the result** is identical. The cache key is:

`(workspace_id, engine, engine_version_or_image_digest, effective_state_digest, inputs_digest)`

*Corrected in Project Phase 3.1 (SIM-01, DATA-01).* `effective_state_digest` covers the manifest
**and** the scenario overlay and assumptions ([SIMULATION_ENGINE §5.2](SIMULATION_ENGINE.md)); for
a plain validation run with no overlay it is a function of the manifest alone. The Project Phase 2
key used `manifest_id(s)` and the tenant.

`inputs_digest = sha256(canonical JSON of {question/check ids and parameters, profile id@version, vendor-profile ids@versions in scope, hardware-profile versions, assumption overrides and their values, seed, redaction epochs of configs in scope, engine configuration})`.

Rules: no cross-workspace reuse, even for identical manifests; a vendor-profile or assumption change invalidates by construction; cache entries record the run that produced them; a cache hit is noted in the envelope (`coverage.cache_hits`).

### 6.4 Garbage collection (F-04; revised Project Phase 3.1, DATA-01)

**Project Phase 4: destructive garbage collection is disabled.** The collector runs in report-only
mode: it computes and reports the unreferenced set and deletes nothing. Storage growth is bounded
by the synthetic reference estate and by workspace deletion (§6.5). Enabling destructive collection
is gated: it needs (a) workspace-scoped storage (§6.1), (b) binding and sweeping serialized by the
same per-workspace lock, (c) a final re-check of references inside the sweep transaction, and
(d) a concurrency test that binds and unbinds while the collector runs and finds every pinned object
readable (`tests/test_p31_security_and_storage.py`, `PinnedStorageTest`). The Project Phase 2
design below is kept as history; the Project Phase 3 review showed that a tenant-shared object
could be rebound from another workspace between mark and sweep.

Project Phase 2 design: mark-and-sweep **per tenant**, as a maintenance job that sets the tenant for its transaction:
1. **Roots:** branch heads, all revisions (history is never collected), change sets in non-terminal states, runs and checkpoints within retention, pinned evidence.
2. **Mark:** manifests referenced by roots → entity versions and blobs referenced by those manifests or runs.
3. **Sweep:** delete unmarked objects **older than a grace period** (default 24 h).
4. **Race protection:** materialization takes a per-workspace advisory lock in shared mode and the GC sweep takes it in exclusive mode. Combined with the grace period, an object that a concurrent materialization is about to reference can never be swept.

Revisions are retained (history). Retention policy may archive runs and checkpoints; it never deletes a revision referenced by a branch, run, change set or audit record.

### 6.5 Workspace deletion (F-13)

Deletion is a tracked job that removes all tenant-scoped rows for the workspace (revisions, manifests, entity versions not referenced by another workspace of the same tenant, runs, events, caches, jobs, observations), deletes blobs, Batfish snapshots and lab artifacts, and destroys the workspace DEKs and redaction keys. Audit records are retained per the audit retention policy, with identifiers only. Completion is recorded and verifiable (AC-O.12).

**Deletion guarantees (corrected in Project Phase 3.1: SEC-02).** The Project Phase 2 text claimed
that crypto-shredding made residual copies in backups unreadable. That holds only if no backup or
restore path can bring the wrapped keys back. The corrected statement is in
[SECURITY_AND_ISOLATION §4.3](SECURITY_AND_ISOLATION.md): the product reports deletion as
`DELETED_FROM_LIVE_SYSTEM` with the backup expiry date, and claims irreversible deletion only where
key custody is outside the database backup and the key-destruction record is enforced on restore.

## 7. Frontend–backend contracts

- Versioned REST under `/api/v2`, with an OpenAPI 3.1 file in `docs/api/openapi-v2.json` (created in Increment 1). CI fails on breaking diffs without a version bump.
- Engine work returns `202` and a job or run resource. Progress over SSE.
- Every analytical response carries the envelope. The UI fetches revisions by `revision_id` and never joins with current state.
- Optimistic concurrency with `If-Match` on branch heads and change-set states → `409` on conflict.
- Cursor pagination with `total`.
- Errors as RFC 9457 problem details. Stable types include `profile-not-runnable`, `empty-change-set`, `stale-base`.
- A generated TypeScript client. The CLI uses the same API (exit codes per SIMULATION_FIDELITY §5.4).

## 8. Observability

Two separate planes. **Platform telemetry** (request metrics, job lag, queue depth, engine timings and memory, Batfish and lab health, KEK unwrap counts, retention sweep age) goes to Prometheus/OTLP. **Simulated telemetry and events** (engine event logs, synthetic OCSF) are stored per run with `simulated:` provenance. Neither plane ever feeds the other.

## 9. Snapshot and rollback

| Object | Mechanism |
|---|---|
| Model | Rollback = a new revision referencing an earlier manifest, with the current head as parent. History is never rewritten. |
| Change set | `revert` produces an inverse change set from the manifest diff, validated like any other |
| Analysis run | Immutable; re-running creates a new run; comparisons across engine versions are flagged |
| Scenario | Event-sourced; serialized kernel checkpoints; branch from a checkpoint with a recorded parent run |
| Engine caches | Derived, keyed per §6.3 (tenant-scoped), rebuildable |
| Lab | Ephemeral; observations persisted, labs destroyed after TTL |
| Platform DB | PostgreSQL backups and PITR (Track O) |

## 10. Deployment architecture

| Profile | Components | Notes |
|---|---|---|
| Developer | `serve` + SQLite from a source install (the container image ships no SQLite); no Batfish | F2 gating checks are `NOT_EVALUATED`, so preflight rejects network profiles or the aggregate is `INCOMPLETE`. Never `PASS`. |
| Single node | Compose: app (API + worker), PostgreSQL, Batfish, filesystem blobs, file-based KEK on a separate volume | Evaluation, small teams, air-gapped |
| Enterprise | Helm: API ×2+, workers, Batfish StatefulSet, PostgreSQL, S3-compatible blobs, KMS, NetworkPolicies | Production |
| Lab tier (Increment 8) | Dedicated host(s) with the lab runner agent | Opt-in, isolated |

Sizing figures (Batfish memory, run times) are **not yet measured**. They come from spike S2 and Track O-5 before being published.

## 11. Extension and integration mechanisms

| Mechanism | Form | Trust |
|---|---|---|
| Engines | `Engine` protocol + **static** capability registry compiled into the release ([ADR-0014](adr/0014-engine-contract-and-capability-registry.md)); in-process, service or lab class | Release code; conformance suite required. No plugin loading in Project Phase 4 (Project Phase 3.1 simplification) |
| Import adapters | Modules listed in the static registry (entry-point loading deferred) | Release code |
| Vendor profiles | YAML + JSON Schema | Admin-uploaded data; fidelity claims require reference cases |
| Checks | Modules listed in the static registry with declared fidelity and scope selector (entry-point loading deferred) | Release code |
| Invariants, scenarios, playbooks, exercises | Declarative YAML | Reviewed workspace data |
| Outbound | Signed webhooks, report exports, OCSF NDJSON | – |
| CI | `cyberforge validate` | Scoped token |

No in-product scripting runtime. No user code execution in the API or workers. Customer-supplied images run only in the isolated lab tier.

## 12. Not in the architecture

No message broker, no graph database, no per-domain microservices, no synthetic per-asset Kubernetes workloads, no live device access, no wall-clock co-simulation between the kernel and emulation ([ADR-0005](adr/0005-in-house-deterministic-event-kernel.md)).
