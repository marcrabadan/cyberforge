# Architecture Decision Records

Format: context, decision, alternatives, consequences, verification. **All records are Proposed.** None is accepted until PR #7 receives independent architectural approval and the product owner records the decisions in a signed-off review (see [ARCHITECTURE_REVIEW_RESOLUTION](../ARCHITECTURE_REVIEW_RESOLUTION.md) §3). Once accepted, an ADR is binding, and changing it requires a superseding ADR.

| ADR | Title | Status |
|---|---|---|
| [0001](0001-modular-monolith-with-workers.md) | Modular monolith with API and worker roles | Proposed |
| [0002](0002-revision-history-and-content-manifests.md) | Revision history separated from content-addressed manifests; change sets as only write path | Proposed (revised) |
| [0003](0003-multi-fidelity-engines-and-result-envelope.md) | Multi-fidelity engines, result envelope, non-bypassable verdict aggregation | Proposed (revised) |
| [0004](0004-batfish-for-configuration-analysis.md) | Batfish as the L3 configuration-analysis engine | Proposed; spike not performed |
| [0005](0005-in-house-deterministic-event-kernel.md) | In-house deterministic event kernel, Increment 1 | Proposed (revised) |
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

**History.** On 2026-12-02 the product owner replied "Approve all" in the authoring session, and the first PR revision then marked everything Accepted/Approved. That was premature (no independent review, unresolved findings, master specification unseen, no spike), and the corrective review reverted all statuses to Proposed. That reply is recorded as a provisional preference only. **No decision below is approved.** Approval is recorded in `docs/reviews/PRODUCT_OWNER_DECISIONS.md` by the product owner, not by the author.

Classification: **READY FOR APPROVAL** (evidence sufficient; needs only a human decision) · **CONDITIONAL** (approvable now, effective only when a stated condition holds) · **BLOCKED** (cannot be decided: required input missing) · **REQUIRES TECHNICAL VALIDATION** (needs spike or measurement results first) · **SUPERSEDED**.

| ID | Question | Recommendation | Classification | Blocks independent review? | Blocks implementation? |
|---|---|---|---|---|---|
| D-01 | Reconcile the master product specification | Supply the text; reconcile requirement by requirement | **BLOCKED** (text not supplied in any session) | No, but the reviewer cannot validate requirements completeness against it | Increment 1 scope sign-off |
| D-02 | Removals (ADR-0013) | Approve | READY FOR APPROVAL | No | Increment 0 |
| D-03 | Initial vendor profiles | Cisco IOS/IOS-XE, Arista EOS, PAN-OS, FRR | REQUIRES TECHNICAL VALIDATION (spike S1) | No | Increment 2 |
| D-04 | Frontend stack | TypeScript SPA (ADR-0012) | READY FOR APPROVAL | No | Increment 1 UI |
| D-05 | L2 / spanning tree | In-house L2 engine; domains in Increment 2, STP and loops in Increment 5 (ADR-0015). *Supersedes the first draft's "NOT_EVALUATED indefinitely".* | CONDITIONAL (L2 extraction depends on spike S3) | No | Increment 2 (domains), 5 (STP) |
| D-06 | AI providers | Registry off by default, never in validation or simulation paths | READY FOR APPROVAL | No | No |
| D-07 | Emulation tier | Internal calibration harness from Increment 2; customer tier as advanced optional in Increment 8 | READY FOR APPROVAL | No | Increment 8 |
| D-08 | Deployment model | Self-hosted first | READY FOR APPROVAL | No | Track O sequencing |
| D-09 | Batfish risk acceptance | Decide after spike S1–S5 | REQUIRES TECHNICAL VALIDATION | No | Increment 2 Batfish-dependent tasks |
| D-10 | MVP boundary | Increments 0–3; DR is a candidate pull-in (+~6 weeks, estimate) | READY FOR APPROVAL | No | Release planning |
| D-11 | Professional training | Reinstate as an Increment 7 capability | READY FOR APPROVAL | No | Increment 7 |
| D-12 | Redaction key custody | KMS/HSM for enterprise; file KEK on a separate volume for air-gapped installs | READY FOR APPROVAL | No | Increment 2 (before customer configs) |
| D-13 | Risk-acceptance policy | Allowed for UNKNOWN/INCOMPLETE with `change:accept-risk`; forbidden for FAIL on critical invariants; expiry required | READY FOR APPROVAL | No | Increment 1 |
| D-14 | Blocking scan finding CVE-2026-119586 (SQLite CLI; no fix) | Scoped, expiring VEX now; remove SQLite from the production image in Increment 0 | READY FOR APPROVAL (**security owner**) | No (architecture); yes for green CI | Image publication |

Full option analysis: [PRODUCT_OWNER_DECISIONS](../../reviews/PRODUCT_OWNER_DECISIONS.md).
