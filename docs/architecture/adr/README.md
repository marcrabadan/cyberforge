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

**History.** On 2026-12-02 the product owner replied "Approve all" in the authoring session, and the first PR revision then marked everything Accepted/Approved. That was premature (no independent review, unresolved findings, master specification unseen, no spike), and the corrective review reverted all statuses to Proposed. That reply is recorded as a provisional preference only. **Until 2026-12-03 no decision below was approved.** Approval is recorded in `docs/reviews/PRODUCT_OWNER_DECISIONS.md` by the product owner, not by the author.

**Project Phase 3.1 reclassification (GOV-01).** The Project Phase 3 review found that other
documents described D-04 and D-06 as "approved" although no approval record exists. Those claims
were corrected (FEATURE_DECISIONS). The decision record in PRODUCT_OWNER_DECISIONS §3 is still empty,
so **no decision is APPROVED**. The classification now uses the categories below; the former
"READY FOR APPROVAL" becomes PROPOSED, and decisions that the review tied to experiment results
become REQUIRES EXPERIMENTAL EVIDENCE.

**Owner decisions recorded 2026-12-03.** The repository owner answered each decision in the
authoring session: D-14 approved as the SQLite removal (acting as security owner); D-01 approved as
alternative (a), adopting the brief-stated baseline; the recommendations for D-02 – D-13 approved.
The rows below follow PRODUCT_OWNER_DECISIONS §3. Where the Project Phase 3 review tied a decision to
evidence, the approval is recorded but the classification stays CONDITIONAL (or, for D-09, REQUIRES
EXPERIMENTAL EVIDENCE) until that evidence exists. ADRs are not approved by these decisions; every
ADR stays Proposed until its own review.

Classification: **APPROVED** (approval recorded in PRODUCT_OWNER_DECISIONS §3 by the authorized owner, with date and exact option) · **PROPOSED** (recommendation stated; awaits the owner's decision) · **CONDITIONAL** (approvable, effective only when a stated condition holds) · **BLOCKED** (cannot be decided: required input missing) · **REQUIRES EXPERIMENTAL EVIDENCE** (needs spike or experiment results first) · **SUPERSEDED**.

*Superseded classification (Project Phase 2):* READY FOR APPROVAL · CONDITIONAL · BLOCKED · REQUIRES TECHNICAL VALIDATION · SUPERSEDED.

| ID | Question | Recommendation | Classification | Blocks independent review? | Blocks implementation? |
|---|---|---|---|---|---|
| D-01 | Reconcile the master product specification | Supply the text; reconcile requirement by requirement | **APPROVED** (alternative (a): the brief-stated requirements PB-01 – PB-66 and this specification set are the baseline; no master specification exists; recorded in PRODUCT_OWNER_DECISIONS §3, 2026-12-03) | No, but the reviewer cannot validate requirements completeness against it | Increment 1 scope sign-off |
| D-02 | Removals (ADR-0013) | Approve | **APPROVED** (PRODUCT_OWNER_DECISIONS §3, 2026-12-03) | No | Increment 0 |
| D-03 | Initial vendor profiles | Cisco IOS/IOS-XE, Arista EOS, PAN-OS, FRR | CONDITIONAL (owner approved 2026-12-03; effective per vendor after spike S1 and experiment E04) | No | Increment 2 |
| D-04 | Frontend stack | TypeScript SPA (ADR-0012) | CONDITIONAL (owner approved 2026-12-03; effective after E08 and a support-cost estimate) | No | Increment 1 UI |
| D-05 | L2 / spanning tree | In-house L2 engine; domains in Increment 2, STP and loops in Increment 5 (ADR-0015). *Supersedes the first draft's "NOT_EVALUATED indefinitely".* | CONDITIONAL (owner approved 2026-12-03; effective after spike S3 and experiment E05) | No | Increment 2 (domains), 5 (STP) |
| D-06 | AI providers | Registry off by default, never in validation or simulation paths | **APPROVED** (PRODUCT_OWNER_DECISIONS §3, 2026-12-03) | No | No |
| D-07 | Emulation tier | Internal calibration harness from Increment 2; customer tier as advanced optional in Increment 8 | **APPROVED** (PRODUCT_OWNER_DECISIONS §3, 2026-12-03) | No | Increment 8 |
| D-08 | Deployment model | Self-hosted first | **APPROVED** (PRODUCT_OWNER_DECISIONS §3, 2026-12-03) | No | Track O sequencing |
| D-09 | Batfish risk acceptance | Decide after spike S1–S5 | REQUIRES EXPERIMENTAL EVIDENCE (owner approved the procedure 2026-12-03; acceptance waits for spikes S1 – S5 and experiments E04, E12) | No | Increment 2 Batfish-dependent tasks |
| D-10 | MVP boundary | Increments 0–3; DR is a candidate pull-in (+~6 weeks, estimate) | CONDITIONAL (owner approved 2026-12-03; effective after measured sizing (E12) and design-partner input) | No | Release planning |
| D-11 | Professional training | Reinstate as an Increment 7 capability | **APPROVED** (PRODUCT_OWNER_DECISIONS §3, 2026-12-03) | No | Increment 7 |
| D-12 | Redaction key custody | KMS/HSM for enterprise; file KEK on a separate volume for air-gapped installs | CONDITIONAL (owner approved 2026-12-03; effective once restore and deletion rights are defined (SECURITY_AND_ISOLATION §4.3, AC-O.15), before any customer configuration) | No | Increment 2 (before customer configs) |
| D-13 | Risk-acceptance policy | Allowed for UNKNOWN/INCOMPLETE with `change:accept-risk`; forbidden for FAIL on critical invariants; expiry required | CONDITIONAL (owner approved 2026-12-03; effective once approval binding and invalidation (CHANGE_VALIDATION §1.2, AC-1.54) are verified) | No | Increment 1 |
| D-14 | Blocking scan finding CVE-2026-119586 (SQLite CLI; no fix) | Scoped, expiring VEX now; remove SQLite from the production image in Increment 0 | **APPROVED** (SQLite removed from the production image, `6d67909`; gate unchanged and green; no exception; PRODUCT_OWNER_DECISIONS §3, 2026-12-03) | No (architecture); yes for green CI | Image publication |

Full option analysis: [PRODUCT_OWNER_DECISIONS](../../reviews/PRODUCT_OWNER_DECISIONS.md).
