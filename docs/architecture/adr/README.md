# Architecture Decision Records

Format: context, decision, alternatives considered, consequences. All records were **accepted** by the product owner on 2026-12-02. Accepted ADRs are binding, and changing one requires a superseding ADR.

| ADR | Title | Status |
|---|---|---|
| [0001](0001-modular-monolith-with-workers.md) | Modular monolith with API and worker roles | Accepted |
| [0002](0002-immutable-model-revisions-and-change-sets.md) | Immutable content-addressed model revisions and change sets | Accepted |
| [0003](0003-multi-fidelity-engines-and-result-envelope.md) | Multi-fidelity engines and mandatory result envelope | Accepted |
| [0004](0004-batfish-for-configuration-analysis.md) | Adopt Batfish for configuration-derived network analysis | Accepted (conditional on the Phase 2 spike, D-09) |
| [0005](0005-in-house-deterministic-event-kernel.md) | In-house deterministic discrete-event kernel | Accepted |
| [0006](0006-postgres-job-queue.md) | PostgreSQL-backed job queue, no message broker | Accepted |
| [0007](0007-emulation-tier-deferred.md) | Remove synthetic Kubernetes workloads; optional containerlab emulation tier | Accepted |
| [0008](0008-typed-dependency-requirements.md) | Typed dependency requirements (k-of-n, flow) coupling logical and network layers | Accepted |
| [0009](0009-state-derived-synthetic-telemetry.md) | State-derived synthetic security telemetry in OCSF | Accepted |
| [0010](0010-version-semantics-with-univers.md) | Ecosystem-aware version semantics with `univers` | Accepted |
| [0011](0011-tenant-isolation-and-config-redaction.md) | Database-enforced tenancy and config redaction | Accepted |
| [0012](0012-frontend-strangler-typescript-spa.md) | TypeScript SPA for new workflows (strangler) | Accepted |
| [0013](0013-scope-reduction.md) | Scope reduction: remove and freeze off-core features | Accepted |

## Decision log (approved 2026-12-02 by the product owner)

All open decisions were approved as recommended.

| ID | Decision | Outcome |
|---|---|---|
| D-01 | Master product specification | This specification set is the target product definition. If the master specification is supplied later, conflicts are resolved by a superseding ADR, not by silently editing these documents. |
| D-02 | Removals | Approved: quick drills and their Job, synthetic Kubernetes recovery runtime, connected range, service fixtures, controller, AI mentor, evidence triage, framework views, composite score (ADR-0013). Executed in Phase 0 with the export procedure in MIGRATION_STRATEGY §5. |
| D-03 | Initial vendor profiles | Cisco IOS/IOS-XE, Arista EOS, Palo Alto PAN-OS, FRR. Junos and FortiOS are added once the spike confirms coverage. |
| D-04 | Frontend | TypeScript SPA (React + Vite + Cytoscape.js, client generated from OpenAPI), strangler over the frozen console (ADR-0012). |
| D-05 | Spanning tree / L2 control plane | `NOT_EVALUATED`. Re-evaluate after Phase 3 if customer demand is shown. |
| D-06 | AI providers | Registry kept, off by default, never in validation paths. Mentor removed. |
| D-07 | Emulation (F4) | Internal calibration use first. Commercial offering decided after Phase 4. |
| D-08 | Deployment model | Self-hosted first (single node + Helm). |
| D-09 | Batfish maintenance risk | Accepted, **conditional** on the Phase 2 spike passing its go/no-go criteria (IMPLEMENTATION_ROADMAP Phase 2, task 1). A failed spike reopens ADR-0004. |
