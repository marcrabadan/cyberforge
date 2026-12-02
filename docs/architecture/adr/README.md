# Architecture Decision Records

Format: context, decision, alternatives, consequences, verification. **All records are Proposed.** None is accepted until PR #7 receives independent architectural approval and the product owner records the decisions in a signed-off review (see [ARCHITECTURE_REVIEW_RESOLUTION](../ARCHITECTURE_REVIEW_RESOLUTION.md) §3). Once accepted, an ADR is binding, and changing it requires a superseding ADR.

| ADR | Title | Status |
|---|---|---|
| [0001](0001-modular-monolith-with-workers.md) | Modular monolith with API and worker roles | Proposed |
| [0002](0002-revision-history-and-content-manifests.md) | Revision history separated from content-addressed manifests; change sets as only write path | Proposed (revised) |
| [0003](0003-multi-fidelity-engines-and-result-envelope.md) | Multi-fidelity engines, result envelope, non-bypassable verdict aggregation | Proposed (revised) |
| [0004](0004-batfish-for-configuration-analysis.md) | Batfish as the L3 configuration-analysis engine | Proposed; spike not performed |
| [0005](0005-in-house-deterministic-event-kernel.md) | In-house deterministic event kernel, Phase 1 | Proposed (revised) |
| [0006](0006-postgres-job-queue.md) | PostgreSQL-backed job queue, no message broker | Proposed |
| [0007](0007-emulation-and-isolated-execution-tier.md) | Remove synthetic K8s workloads; lab runner for emulation and isolated execution | Proposed (revised) |
| [0008](0008-typed-dependency-requirements.md) | Typed dependency requirements (k-of-n, flow) | Proposed |
| [0009](0009-state-derived-synthetic-telemetry.md) | State-derived synthetic security telemetry in OCSF | Proposed |
| [0010](0010-version-semantics-with-univers.md) | Ecosystem-aware version semantics with `univers` | Proposed |
| [0011](0011-tenant-isolation-and-config-redaction.md) | Database-enforced tenancy and keyed (HMAC) configuration redaction | Proposed (revised) |
| [0012](0012-frontend-strangler-typescript-spa.md) | TypeScript SPA for new workflows (strangler) | Proposed |
| [0013](0013-scope-reduction.md) | Scope focus: remove misleading features, freeze authored training, path for every valuable capability | Proposed (revised) |
| [0014](0014-engine-contract-and-capability-registry.md) | Engine contract and capability registry | Proposed (new) |
| [0015](0015-in-house-layer2-engine.md) | In-house Layer 2 engine | Proposed (new) |

## Decision register

**History.** On 2026-12-02 the product owner replied "Approve all" in the authoring session, and the first revision of this PR then marked everything Accepted and Approved. That was premature: the PR had no independent review, Codex findings were unresolved, the master specification had not been reviewed, and no spike had run. The corrective review the same day reverted every status to Proposed. The in-session approval is recorded here as *the product owner's provisional preference*, not as acceptance.

| ID | Question | Recommendation | Status |
|---|---|---|---|
| D-01 | Reconcile the master product specification | Supply the text; map it in REQUIREMENTS_TRACEABILITY §1 | **Open.** Text not available to either review. |
| D-02 | Removals in ADR-0013 | Approve as revised (training is no longer frozen permanently) | Open (provisional preference: approve) |
| D-03 | Initial vendor profiles | Cisco IOS/IOS-XE, Arista EOS, PAN-OS, FRR; confirm in spike S1 | Open (provisional preference: approve) |
| D-04 | Frontend stack | TypeScript SPA (ADR-0012) | Open (provisional preference: approve) |
| D-05 | Spanning tree / L2 control plane | **Revised:** in-house L2 engine; broadcast domains in MVP, steady-state STP and loops in Phase 5 (ADR-0015). The earlier "NOT_EVALUATED indefinitely" is withdrawn. | Open |
| D-06 | AI providers | Registry off by default; never in validation or simulation paths | Open (provisional preference: approve) |
| D-07 | Emulation | **Revised:** internal FRR/namespace calibration from Phase 2; customer-facing lab tier as ADVANCED OPTIONAL in Phase 8 | Open |
| D-08 | Deployment model | Self-hosted first | Open (provisional preference: approve) |
| D-09 | Batfish risk acceptance | Decide **after** spike S1–S4 results are recorded | **Open. Spike not performed.** |
| D-10 | MVP boundary | Phases 0–3; DR (Phase 4) is a candidate pull-in (+~6 weeks) | Open |
| D-11 | Professional training | Reinstate as a post-MVP product capability (Phase 7) | Open |
| D-12 | Redaction key custody | KMS/HSM for the enterprise profile; file-based KEK on a separate volume for air-gapped installs (ADR-0011) | Open |
| D-13 | Risk acceptance policy | Allowed for `UNKNOWN`/`INCOMPLETE` with `change:accept-risk`; forbidden for `FAIL` on invariants marked `critical`; expiry required | Open |
