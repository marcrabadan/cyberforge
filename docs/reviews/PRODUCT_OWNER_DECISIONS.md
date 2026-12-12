# Product Owner decisions

**Status (2026-12-03):** decisions recorded in §3 from the repository owner's answers in the authoring session. The author did not decide any of them; the author only wrote down the owner's answers. Before this date nothing here was approved. Record each decision in the table in §3 (or in a signed PR review comment that references the decision ID). Classification and blocking status mirror `docs/architecture/adr/README.md`.

## 1. At a glance

| ID | Decision | Recommended | Classification | Blocks Project Phase 3 review? | Blocks implementation? |
|---|---|---|---|---|---|
| D-01 | Supply and reconcile the master product specification | Supply it | **APPROVED (alternative (a): brief baseline adopted)** | No (reviewer told it is missing) | Increment 1 scope sign-off |
| D-02 | Remove misleading/low-value features (ADR-0013) | Approve | **APPROVED** | No | Increment 0 |
| D-03 | Initial vendor profiles | IOS/IOS-XE, EOS, PAN-OS, FRR | CONDITIONAL (approved; effective after S1 / E04) | No | Increment 2 |
| D-04 | Frontend stack | TypeScript SPA | CONDITIONAL (approved; effective after E08) | No | Increment 1 UI |
| D-05 | L2 / STP approach | In-house L2 engine | CONDITIONAL (approved; effective after S3 / E05) | No | Increments 2, 5 |
| D-06 | AI providers | Off by default | **APPROVED** | No | No |
| D-07 | Emulation tier | Calibration now, customer tier later | **APPROVED** | No | Increment 8 |
| D-08 | Deployment model | Self-hosted first | **APPROVED** | No | Track O |
| D-09 | Accept Batfish dependency | After spikes S1–S5 | REQUIRES EXPERIMENTAL EVIDENCE (procedure approved) | No | Increment 2 Batfish tasks |
| D-10 | MVP boundary | Increments 0–3 | CONDITIONAL (approved; effective after E12) | No | Release planning |
| D-11 | Professional training | Reinstate (Increment 7) | **APPROVED** | No | Increment 7 |
| D-12 | Redaction key custody | KMS/HSM; file KEK for air-gapped | CONDITIONAL (approved; effective once AC-O.15 rights are defined) | No | Before customer configs |
| D-13 | Risk-acceptance policy | As proposed | CONDITIONAL (approved; effective once AC-1.54 is verified) | No | Increment 1 |
| D-14 | CVE-2026-119586 in the image gate | Scoped expiring VEX + remove SQLite from the production image | **APPROVED (SQLite removed)** | No | Image publication; green CI |

*Project Phase 3.1 (GOV-01).* Classifications use the categories of the
[decision register](../architecture/adr/README.md#decision-register): APPROVED, PROPOSED,
CONDITIONAL, BLOCKED, REQUIRES EXPERIMENTAL EVIDENCE, SUPERSEDED. On 2026-12-03 the
repository owner's decisions were recorded in §3; classifications follow those records. For D-14, independent evidence from
Project Phase 3.1 is in [security-backports](../security-backports.md); it informs the security
owner's decision and does not make it.

## 2. Decisions in detail

### D-01: Master product specification (BLOCKED)
- **Recommended:** supply the specification text (or a controlled reference) and run MASTER_SPEC_RECONCILIATION §9.
- **Reasoning:** requirements completeness cannot be validated without it. 66 brief-stated requirements are reconciled, but the specification is the product's source of truth.
- **Alternatives:** (a) declare the briefs plus this specification set the product definition, accepting the risk of unknown requirements; (b) supply the specification later, after Project Phase 3.
- **Trade-offs:** (a) unblocks quickly but may hide conflicts; (b) risks re-review.
- **If approved (supplied):** reconciliation is completed and D-01 closes. **If rejected:** Project Phase 2 cannot be declared complete; the product definition remains brief-based.
- **Evidence required:** the specification text.

### D-02: Removals (ADR-0013)
- **Recommended:** approve removal of quick drills and their Job, synthetic K8s recovery runtime, connected range, hostname fixtures, controller, AI mentor, evidence triage, framework views and the composite score; freeze the authored training catalogue until Increment 7.
- **Reasoning:** the audit classified these as SUPERFICIAL, MOCKED, UNNECESSARY or misleading. They add attack surface without product value.
- **Alternatives:** keep them labelled as legacy; remove more (e.g. all training).
- **Trade-offs:** existing users lose features (an export path is provided).
- **If approved:** Increment 0 proceeds. **If rejected:** Increment 0 must instead relabel every misleading output; the composite score must still go (fidelity rule).
- **Evidence:** docs/audit, FEATURE_DECISIONS.

### D-03: Initial vendor profiles (requires technical validation)
- **Recommended:** Cisco IOS/IOS-XE, Arista EOS, Palo Alto PAN-OS, FRR.
- **Reasoning:** market prevalence; Batfish coverage claims; FRR as a free calibration baseline.
- **Alternatives:** add Junos/SRX and FortiOS now; fewer vendors.
- **If approved:** spike S1 tests exactly this set. **If rejected:** the spike topology set changes.
- **Evidence required:** spike S1 results (G1).

### D-04: Frontend stack
- **Recommended:** a TypeScript SPA (React, Vite, Cytoscape.js; client generated from OpenAPI).
- **Reasoning:** typed envelope contract; testability; graph rendering. All MIT/Apache-2.0 (verified).
- **Alternatives:** vanilla JS; HTMX; Svelte or Vue.
- **If rejected:** ADR-0012 is superseded; the Workbench UI effort increases.

### D-05: L2 / STP (conditional on spike S3)
- **Recommended:** an in-house L2 engine; broadcast domains in Increment 2, steady-state STP and loops in Increment 5.
- **Alternatives:** STP `NOT_EVALUATED` indefinitely (the first draft's position, now superseded); F4-only.
- **Condition:** S3 shows L2 structures are extractable; otherwise profile extractors add effort.
- **If rejected:** UC-03 has no STP coverage; PB-18/PB-21 become deferred without a plan.

### D-06: AI providers
- **Recommended:** keep the registry off by default; never in validation or simulation paths; remove the mentor.
- **Alternatives:** remove entirely; enable for scenario drafting.
- **If rejected (enable):** data-egress review and consent flows are required.

### D-07: Emulation tier
- **Recommended:** FRR/namespace calibration harness from Increment 2 (internal); customer-facing lab tier in Increment 8 as advanced optional.
- **Alternatives:** earlier customer tier (cost, isolation risk); no emulation (weaker calibration).

### D-08: Deployment model
- **Recommended:** self-hosted first (single node + Helm).
- **Reasoning:** configuration sensitivity; regulated buyers; air-gap support.
- **Alternatives:** hosted SaaS first (faster onboarding; stronger isolation and compliance burden).

### D-09: Batfish dependency (requires technical validation)
- **Recommended:** decide after spikes S1–S5 against the go/no-go criteria in TECHNICAL_FEASIBILITY_PLAN §2.6.
- **If no-go:** alternatives in TECHNICAL_FEASIBILITY_PLAN §7; Increments 0–1 unaffected.
- **Evidence (Project Phase 4, 2026-12-11):** [S1–S5 and H1 result record](spikes/S1-S5-H1-2026-12-11.md). It recommends conditional acceptance. The decision itself is not taken.

### D-10: MVP boundary
- **Recommended:** Increments 0–3 (~40 weeks, estimate).
- **Alternative:** add DR (Increment 4 DR part, ~+6 weeks), which depends only on Increment 1 and has a strong regulatory driver (DORA).
- **Trade-off:** time to first release vs regulatory pull.

### D-11: Professional training
- **Recommended:** reinstate as an Increment 7 capability on the scenario engine.
- **If rejected:** PB-31/PB-49/PB-50 become rejected requirements and need explicit justification.

### D-12: Redaction key custody
- **Recommended:** KMS/HSM for enterprise; a file KEK on a separate volume (ingest worker only) for air-gapped installs.
- **Alternatives:** a single KEK for data and redaction (simpler; larger blast radius).
- **Required before:** any customer configuration import (gate O-2).

### D-13: Risk-acceptance policy
- **Recommended:** allowed for `UNKNOWN`/`INCOMPLETE` with `change:accept-risk`; forbidden for `FAIL` on `critical` invariants; mandatory expiry; audited.
- **Alternatives:** forbid all risk acceptance (blocks legitimate changes); allow all (weakens gates).

### D-14: CVE-2026-119586 (security owner)
- **Facts:** see `docs/security-backports.md` (2026-12-02 section).
- **Recommended:** (1) a scoped VEX `not_affected / vulnerable_code_not_present` for this CVE × `sqlite-libs` × `3.54.1-r100`, with a 30-day expiry, enforced by the existing CLI-absence assertion; (2) remove SQLite from the production image in Increment 0.
- **Alternatives:** wait for an upstream fix (CI and image publication stay blocked); remove SQLite now (a product change outside this PR).
- **If approved:** the CI `test` job can become green without weakening any other finding. **If rejected:** CI stays red until upstream fixes it.
- **Update 2026-12-03 (Project Phase 3.1, not a decision).** Alternative "remove SQLite now" was
  implemented in `6d67909` at the repository owner's request in the authoring session. The image is
  PostgreSQL-only, and CI run 47207728139 passes the unchanged gate on one image ID
  (`docs/reviews/phase-3-remediation/VERIFICATION_EVIDENCE.md` §4a). A VEX is no longer needed for
  this CVE. The owner then recorded this as the D-14 decision in §3.

## 3. Decision record (to be completed by the product owner / security owner)

| ID | Decision (approve / reject / modify) | Decided by | Date | Notes |
|---|---|---|---|---|
| D-01 | Approve alternative (a): the brief-stated requirements PB-01 – PB-66 (MASTER_SPEC_RECONCILIATION §8) and this specification set are the product baseline in place of a master specification. Risk of unknown requirements accepted | Repository owner (GitHub `marcrabadan`) | 2026-12-03 | answer in the authoring session, recorded by the author. |
| D-02 | Approve the recommendation (removals per ADR-0013; authored training catalogue frozen until Increment 7) | Repository owner (GitHub `marcrabadan`) | 2026-12-03 | answer in the authoring session, recorded by the author. |
| D-03 | Approve the recommendation (IOS/IOS-XE, EOS, PAN-OS, FRR), effective per vendor once spike S1 and E04 confirm it | Repository owner (GitHub `marcrabadan`) | 2026-12-03 | answer in the authoring session, recorded by the author. Conditional: not effective until the condition holds. |
| D-04 | Approve the recommendation (TypeScript SPA), effective once E08 and the support-cost estimate confirm it | Repository owner (GitHub `marcrabadan`) | 2026-12-03 | answer in the authoring session, recorded by the author. Conditional: not effective until the condition holds. |
| D-05 | Approve the recommendation (in-house L2 engine), effective once S3 and E05 confirm it | Repository owner (GitHub `marcrabadan`) | 2026-12-03 | answer in the authoring session, recorded by the author. Conditional: not effective until the condition holds. |
| D-06 | Approve the recommendation (registry off by default; never in validation or simulation) | Repository owner (GitHub `marcrabadan`) | 2026-12-03 | answer in the authoring session, recorded by the author. |
| D-07 | Approve the recommendation (internal calibration from Increment 2; customer tier Increment 8) | Repository owner (GitHub `marcrabadan`) | 2026-12-03 | answer in the authoring session, recorded by the author. |
| D-08 | Approve the recommendation (self-hosted first) | Repository owner (GitHub `marcrabadan`) | 2026-12-03 | answer in the authoring session, recorded by the author. |
| D-09 | Approve the recommended procedure: decide Batfish acceptance after S1 – S5 against TECHNICAL_FEASIBILITY_PLAN §2.6. The acceptance itself is not yet made | Repository owner (GitHub `marcrabadan`) | 2026-12-03 | answer in the authoring session, recorded by the author. The decision it defers is still open. |
| D-10 | Approve the recommendation (Increments 0 – 3), effective once E12 sizing and design-partner input confirm it | Repository owner (GitHub `marcrabadan`) | 2026-12-03 | answer in the authoring session, recorded by the author. Conditional: not effective until the condition holds. |
| D-11 | Approve the recommendation (reinstate in Increment 7) | Repository owner (GitHub `marcrabadan`) | 2026-12-03 | answer in the authoring session, recorded by the author. |
| D-12 | Approve the recommendation (KMS/HSM; file KEK for air-gapped), effective once restore and deletion rights are defined (SECURITY_AND_ISOLATION §4.3, AC-O.15) and before any customer configuration | Repository owner (GitHub `marcrabadan`) | 2026-12-03 | answer in the authoring session, recorded by the author. Conditional: not effective until the condition holds. |
| D-13 | Approve the recommendation, effective once approval binding and invalidation (CHANGE_VALIDATION §1.2, AC-1.54) are verified | Repository owner (GitHub `marcrabadan`) | 2026-12-03 | answer in the authoring session, recorded by the author. Conditional: not effective until the condition holds. |
| D-14 | Approve removal of SQLite from the production image (`6d67909`) as the disposition of CVE-2026-119586. No VEX or exception. Owner states they act as security owner | Repository owner (GitHub `marcrabadan`) | 2026-12-03 | answer in the authoring session, recorded by the author. |
