# Architecture Decision Records

Format: context, decision, alternatives considered, consequences. Status is **Proposed** for all records until the architectural review approves them. Approved ADRs are binding, and changing one requires a superseding ADR.

| ADR | Title | Status |
|---|---|---|
| [0001](0001-modular-monolith-with-workers.md) | Modular monolith with API and worker roles | Proposed |
| [0002](0002-immutable-model-revisions-and-change-sets.md) | Immutable content-addressed model revisions and change sets | Proposed |
| [0003](0003-multi-fidelity-engines-and-result-envelope.md) | Multi-fidelity engines and mandatory result envelope | Proposed |
| [0004](0004-batfish-for-configuration-analysis.md) | Adopt Batfish for configuration-derived network analysis | Proposed (confirm after Phase 2 spike) |
| [0005](0005-in-house-deterministic-event-kernel.md) | In-house deterministic discrete-event kernel | Proposed |
| [0006](0006-postgres-job-queue.md) | PostgreSQL-backed job queue, no message broker | Proposed |
| [0007](0007-emulation-tier-deferred.md) | Remove synthetic Kubernetes workloads; optional containerlab emulation tier | Proposed |
| [0008](0008-typed-dependency-requirements.md) | Typed dependency requirements (k-of-n, flow) coupling logical and network layers | Proposed |
| [0009](0009-state-derived-synthetic-telemetry.md) | State-derived synthetic security telemetry in OCSF | Proposed |
| [0010](0010-version-semantics-with-univers.md) | Ecosystem-aware version semantics with `univers` | Proposed |
| [0011](0011-tenant-isolation-and-config-redaction.md) | Database-enforced tenancy and config redaction | Proposed |
| [0012](0012-frontend-strangler-typescript-spa.md) | TypeScript SPA for new workflows (strangler) | Proposed (needs D-04) |
| [0013](0013-scope-reduction.md) | Scope reduction: remove and freeze off-core features | Proposed (needs D-02) |

## Open decisions requiring human approval

| ID | Decision | Recommendation | Blocks |
|---|---|---|---|
| D-01 | Reconcile the master product specification (not available to this review) with PRODUCT_VISION §8 | Product owner performs the reconciliation; conflicts resolved by a superseding ADR | Phase 1 scope sign-off |
| D-02 | Approve removal of quick drills, synthetic Kubernetes recovery runtime, controller, AI mentor, evidence triage, framework views, composite score | Approve | Phase 0 |
| D-03 | Initial vendor profile set for Phase 2 | Cisco IOS/IOS-XE, Arista EOS, Palo Alto PAN-OS, FRR. Add Junos and FortiOS after the spike confirms coverage. | Phase 2 |
| D-04 | Frontend: TypeScript SPA (React + Vite + Cytoscape.js) vs extending the vanilla console | TypeScript SPA (ADR-0012) | Phase 1 UI |
| D-05 | Spanning-tree / L2 control plane: bounded proprietary model, F4 only, or `NOT_EVALUATED` | `NOT_EVALUATED` until customer demand is shown; re-evaluate after Phase 3 | Phase 3 scope |
| D-06 | AI providers: remove entirely or keep off-by-default | Keep the registry off by default; no AI in validation paths | – |
| D-07 | Offer the F4 emulation tier commercially, or use it only internally for calibration | Internal calibration first; commercial decision after Phase 4 | Phase 7 |
| D-08 | Deployment model priority: self-hosted first (single node + Helm) vs hosted SaaS | Self-hosted first: config sensitivity and regulated buyers | Track O sequencing |
| D-09 | Batfish maintenance risk acceptance (outcome of the Phase 2 spike) | Accept if the spike passes; keep the adapter boundary so an alternative engine can be swapped in | Phase 2 continuation |
