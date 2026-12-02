# Target architecture

**Status:** Approved (2026-12-02). **Related ADRs:** all of them (`adr/`). **Defers to:** [SIMULATION_FIDELITY](SIMULATION_FIDELITY.md).

## 1. Architectural drivers

| Driver | Consequence |
|---|---|
| Change validation is the primary workflow | Versioned model, change sets and differential analysis are the core abstractions, not snapshots of a document |
| Credibility over breadth | Multi-fidelity engines with a mandatory result envelope; reuse proven engines (Batfish) instead of building a proprietary network simulator |
| Self-hostable, modest footprint, regulated customers | Modular monolith, PostgreSQL, no message broker, no mandatory cloud services; air-gapped install possible |
| Sensitive inputs (device configs, topology) | Redaction at ingest, encryption at rest, database-enforced tenancy, analysis engines on an internal network only |
| Long-running analysis (seconds to minutes) | Asynchronous jobs with a durable queue; the API never blocks on engines |
| Small team | Few deployables, one language for the product core (Python), one external engine image (Batfish, JVM) |

## 2. System context

```mermaid
flowchart LR
  subgraph Users
    NE[Network / platform engineers]
    SA[Security architects]
    CAB[Change managers / CAB]
    SOC[SOC analysts]
  end
  subgraph Sources[Customer sources - pushed or uploaded, never scanned]
    CFG[Device config repos / backups]
    NB[NetBox / Nautobot]
    CMDB[CMDB CSV export]
    IAC[IaC: K8s, Terraform plan, Compose, Ansible]
    SBOM[SBOM / installed software]
    EVD[Restore tests, flow logs, hit counts]
  end
  CF[(CyberForge)]
  IDP[Enterprise IdP - OIDC / SCIM]
  CI[CI/CD and change tooling]
  SIEM[SIEM - optional synthetic event export]
  ADV[Advisory feeds: NVD, KEV, EPSS, OSV - opt-in]
  Users --> CF
  Sources --> CF
  IDP --> CF
  CI <-->|change set in, verdict out| CF
  CF -->|webhooks, exports| CI
  CF -.-> SIEM
  CF -.->|consented, public identifiers only| ADV
```

CyberForge **never connects to customer production devices** in the target scope. Collection is the customer's tooling's job (Oxidized/RANCID/NetBox/SuzieQ/Ansible), and CyberForge imports its output.

## 3. Containers and modules

```mermaid
flowchart TB
  UI[Web UI - TypeScript SPA + frozen legacy console]
  CLI[cyberforge CLI - CI integration]
  subgraph APP[cyberforge image - one codebase]
    API[API role - FastAPI /api/v2 + /api legacy]
    WRK[Worker role - job execution]
  end
  PG[(PostgreSQL - model, runs, jobs, audit; RLS)]
  BLOB[(Blob store - encrypted configs, run artifacts; filesystem or S3 API)]
  BF[Batfish service - internal only]
  EMU[Emulation runner - Phase 7, optional, separate host/cluster]
  UI --> API
  CLI --> API
  API --> PG
  API --> BLOB
  WRK --> PG
  WRK --> BLOB
  WRK --> BF
  WRK -.-> EMU
```

| Container | Responsibility | Scaling | Notes |
|---|---|---|---|
| **API role** | Authentication, authorization, commands and queries, job submission, result retrieval, SSE progress | Horizontal, stateless | Same image as worker; `cyberforge serve` |
| **Worker role** | Executes jobs: imports, validation, engine runs, reports, webhooks, retention | Horizontal; per-job-type concurrency | `cyberforge worker --queues=analysis,ingest,default` |
| **PostgreSQL** | System of record; job queue; RLS for tenancy | Vertical, plus a read replica if needed | SQLite remains supported **only** for single-user development, without Batfish features |
| **Blob store** | Raw (redacted) configs, Batfish snapshot bundles, large run artifacts, exported reports | Filesystem (single node) or any S3-compatible API | Envelope-encrypted per workspace |
| **Batfish** | F2 network analysis | One or more instances; workers hold a lease per snapshot | Pinned image digest; no ingress except from workers ([ADR-0004](adr/0004-batfish-for-configuration-analysis.md)) |
| **Emulation runner** | F4 subgraph emulation with containerlab | Dedicated host(s) | Optional; Phase 7 ([ADR-0007](adr/0007-emulation-tier-deferred.md)) |

### 3.1 Python package layout (modular monolith)

```
cyberforge/
  platform/      auth (oidc, access, provisioning/SCIM), tenancy, audit, http guard, settings, telemetry
  model/         entities, revision store, branches, whole-revision validation, diff
  ingest/        adapters: csv, netbox, device_configs, neighbors, iac/{k8s,compose,terraform,ansible}, sbom, evidence
  changes/       change-set ops, composition, conflict detection, application to revisions
  engines/
    logical/     F1 (from core.propagate), requirement evaluation, SPOF, common-mode
    network/     F2 Batfish adapter: snapshot builder, question runners, result normalization
    temporal/    F3 event kernel, plan executor, lifecycle state machines
    security/    adversary playbooks, synthetic OCSF telemetry
  vuln/          advisory store, univers matching, applicability, exposure
  validation/    check registry, invariants, verdict aggregation, analysis profiles
  scenarios/     scenario definitions and runs (failure, DR, security)
  jobs/          queue, worker loop, leases, retries
  reports/       report assembly, exports
  api/v2/        routers per bounded context; api/legacy/ frozen v1 routes
  exercises/     FROZEN legacy training (incidents, missions, learning)
```

**Dependency rule:** `engines/*` depend only on `model` read interfaces and their own libraries. They never import `api`, `jobs` or `platform`. `validation` orchestrates engines. `api` depends on everything but contains no domain logic. This rule is enforced with an import-linter contract in CI.

## 4. Data flow of a change validation

```mermaid
sequenceDiagram
  participant U as User/CLI
  participant A as API
  participant Q as Job queue (PG)
  participant W as Worker
  participant B as Batfish
  U->>A: POST /v2/workspaces/{w}/change-sets (base_revision, ops[])
  A->>A: authorize, validate op schema
  A->>Q: enqueue materialize(change_set)
  W->>Q: claim (SKIP LOCKED, lease)
  W->>W: apply ops → prospective revision; whole-revision validation
  W->>Q: settle; enqueue validate(change_set, profile)
  W->>B: init/fork snapshots (baseline cached by revision hash)
  W->>B: questions (reachability diff, filters, sessions…)
  W->>W: logical/temporal checks, invariants, verdict aggregation
  W->>Q: settle; persist analysis run (immutable) + envelope
  A-->>U: SSE progress / GET run → verdict + envelope
```

Long external calls (Batfish) never run inside a database transaction (fixes audit A10).

## 5. Persistence architecture

See [ADR-0002](adr/0002-immutable-model-revisions-and-change-sets.md) and [INFRASTRUCTURE_DOMAIN_MODEL §5](INFRASTRUCTURE_DOMAIN_MODEL.md).

| Table group | Shape | Mutability |
|---|---|---|
| `workspaces`, `branches` | Rows; a branch points to a revision | Branch pointer updated with compare-and-swap on the expected head |
| `revisions` | `(id = sha256 of canonical manifest, workspace_id, parent_ids[], created_by, created_at, manifest_digest)` | Immutable |
| `entity_versions` | `(content_hash PK, kind, natural_key, body JSONB)`, content-addressed and deduplicated across revisions | Immutable |
| `revision_entities` | `(revision_id, entity_id, content_hash)` | Immutable |
| `change_sets` | Ops JSONB, base revision, state machine, author, approvals | Ops immutable once `submitted` |
| `analysis_runs`, `check_results` | Envelope plus results; reference revisions | Immutable once `completed` |
| `scenario_runs`, `sim_events` | Event log (append-only), checkpoints | Append-only |
| `jobs` | Queue ([ADR-0006](adr/0006-postgres-job-queue.md)) | Lease-managed |
| `audit_events` | Existing table, extended (request ID, entity/change IDs) | Append-only; the runtime role has no UPDATE/DELETE |
| `blobs` | Metadata; content in the blob store | Immutable |
| `legacy_projects` | Today's `projects` table, renamed | Frozen exercises only |

Every tenant-owned table has `tenant_id` and an RLS policy ([ADR-0011](adr/0011-tenant-isolation-and-config-redaction.md)).

## 6. Frontend–backend contracts

- **Versioned REST** under `/api/v2`, an OpenAPI 3.1 document generated from Pydantic models and checked into `docs/api/openapi-v2.json`. CI fails on any breaking diff without a version bump.
- **Command/query separation:** state-changing endpoints return `202 Accepted` and a `job` or `run` resource whenever engine work is involved. Synchronous responses only for CRUD under 200 ms.
- **Progress:** Server-Sent Events at `/api/v2/runs/{id}/events`. Polling is equivalent.
- **Envelope:** every analytical response follows [SIMULATION_FIDELITY §4](SIMULATION_FIDELITY.md). The UI must not join results to *current* model state. It fetches the revision referenced by the envelope (closes A12).
- **Optimistic concurrency:** branch heads and change-set states use `If-Match` with the revision/etag. A stale write returns `409` (closes the stale relationship-import issue).
- **Pagination:** cursor-based, with `total` always present (closes D4's "Show all on a truncated list").
- **Errors:** RFC 9457 problem details with a stable `type` URI per error class.
- **Generated client:** the TypeScript client is generated from OpenAPI. The CLI uses the same API.

## 7. Observability

Two strictly separated planes:

| Plane | Contents | Sink |
|---|---|---|
| **Platform telemetry** | Request metrics, job latency, queue depth, lease expiries, Batfish call duration and memory, error rates, audit volume | Prometheus `/metrics`, OTLP traces (existing `telemetry.py`), structured logs |
| **Simulated telemetry** | Engine event logs and synthetic OCSF events, stored per run with `simulated:<run>` provenance | PostgreSQL `sim_events`; optional NDJSON export |

Simulated data is never emitted to platform metrics or logs, and platform data is never shown as simulation output. Required platform SLIs and alerts (job lag, worker liveness, Batfish health, DB pool saturation, failed webhook deliveries, retention sweep age) are defined in Track O.

## 8. Snapshot and rollback

| Object | Mechanism |
|---|---|
| Model | Immutable revisions. "Rollback" creates a new revision whose content equals a prior one (same manifest hash) and moves the branch pointer. History is never rewritten. |
| Change set | `revert` produces an inverse change set, computed from the revision diff, that is itself validated. |
| Analysis run | Immutable. Re-running creates a new run. Comparison between runs requires the same engine versions or is flagged. |
| Temporal simulation | Event-sourced. Kernel state is serializable at any event boundary, and checkpoints are stored every N events. Branching a scenario from a checkpoint is supported ([SIMULATION_ENGINE §6](SIMULATION_ENGINE.md)). |
| Batfish | Snapshots are derived caches keyed by revision hash and can be rebuilt from blobs. |
| Platform DB | Backups and PITR of PostgreSQL (Track O). Unrelated to model rollback. |

## 9. Deployment architecture

| Profile | Components | Target |
|---|---|---|
| **Developer** | `cyberforge serve` + SQLite, no Batfish (F2 checks report `NOT_EVALUATED`) | Laptop |
| **Single node** | Docker Compose: app (API+worker), PostgreSQL, Batfish, filesystem blobs | Evaluation, small teams, air-gapped |
| **Enterprise** | Helm: API ×2+, worker ×N, Batfish ×N (StatefulSet), managed or operator PostgreSQL, S3-compatible blobs, NetworkPolicies | Production |
| **Emulation add-on** | Dedicated host(s) running containerlab with the emulation runner agent | Optional, Phase 7 |

**Sizing guidance (to be measured in Track O, not claimed):** Batfish memory scales with network size and question complexity. Plan 8–16 GiB per Batfish instance for networks of a few hundred devices, and validate with customer-sized reference sets before publishing an envelope.

## 10. Extension and integration mechanisms

| Mechanism | Form | Trust |
|---|---|---|
| **Import adapters** | Python entry points (`cyberforge.ingest`) implementing `Adapter.parse(bundle) → Fragment` | Code shipped or installed by the operator. No runtime upload of code. |
| **Vendor profiles** | YAML data files validated by JSON Schema ([DEVICE_CAPABILITY_MODEL §5](DEVICE_CAPABILITY_MODEL.md)) | Data, uploadable by admins |
| **Checks** | Python entry points (`cyberforge.checks`) implementing `Check.evaluate(ctx) → CheckResult` with declared fidelity | Operator-installed code |
| **Invariants** | Declarative DSL ([CHANGE_VALIDATION §5](CHANGE_VALIDATION.md)) | Data, per workspace |
| **Scenarios** | Declarative YAML (failure, DR, adversary playbooks) | Data, reviewed before publish (keeps existing authoring review flow) |
| **Outbound** | Signed webhooks (existing outbox), report exports (JSON, PDF/HTML), OCSF NDJSON | – |
| **CI** | `cyberforge validate --workspace W --change-set file.yaml --fail-on FAIL,UNKNOWN` | Token with `change:submit` scope |

There is no in-product scripting runtime and no user-supplied code execution in the API or workers.

## 11. What is explicitly not in the architecture

- No message broker (Kafka/RabbitMQ/Redis). PostgreSQL queue is sufficient at the target scale ([ADR-0006](adr/0006-postgres-job-queue.md)).
- No graph database. Model sizes (≤ 50k entities per revision, NFR-03) fit in-memory graph computation from relational storage.
- No per-domain microservices ([ADR-0001](adr/0001-modular-monolith-with-workers.md)).
- No synthetic per-asset Kubernetes workloads ([ADR-0007](adr/0007-emulation-tier-deferred.md)).
- No live device access.
