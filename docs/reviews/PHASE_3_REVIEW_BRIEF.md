# Project Phase 3: independent architectural validation brief

**For:** an independent Principal Software Architect (reviewer), using ChatGPT Codex or equivalent.
**You are asked to challenge, not to approve.** Do not approve the architecture by default. Report findings with evidence. Approval, if any, is a separate decision recorded by the product owner after your review.

## 1. What you are reviewing

| Item | Reference |
|---|---|
| Repository | https://github.com/marcrabadan/cyberforge |
| Pull request | https://github.com/marcrabadan/cyberforge/pull/7 (branch `claude/beautiful-rubin-dx3ave`) |
| Base (main) | `b6cc1b8618b585f6620a273e5c23c05dae83f419` (1.0.0-rc.1 + audit documents) |
| Audited code revision | `19ef49f97147bdb25f9ed0d3a315a55de94a0725` (`docs/audit/*` refer to it; code unchanged since, except the image build files in this PR) |
| Specification commits | `14e71d2` initial redesign · `7f2a0aa` premature approval (reverted in content by the next) · `1d6d2f1` corrective review · `9ed391c`, `2a57df8` CI image fixes · the Project Phase 2 finalization commits after `2a57df8`. **Review the PR head SHA recorded in the PR description** and verify it with `git rev-parse HEAD`. |
| Scope | Documentation and specification only, plus image-build files (`Dockerfile`, `security/*`, `scripts/verify_image.sh`) and `scripts/check_architecture_docs.py` (+ tests). No simulator code exists yet. |

## 2. Reading order
1. `docs/reviews/PHASE_2_COMPLETION_REPORT.md`: status, evidence, blockers.
2. `docs/architecture/README.md`: precedence and vocabulary.
3. `docs/architecture/MASTER_SPEC_RECONCILIATION.md`: product identity, capability classification, PB-01 – PB-66, and **D-01 BLOCKED** (the master specification was never supplied).
4. `docs/architecture/SIMULATION_FIDELITY.md`, then `TARGET_ARCHITECTURE.md`, `INFRASTRUCTURE_DOMAIN_MODEL.md`, `SIMULATION_ENGINE.md`, `NETWORK_SIMULATION.md`, `CHANGE_VALIDATION.md`, `SECURITY_AND_ISOLATION.md`, `DEVICE_CAPABILITY_MODEL.md`.
5. `docs/architecture/adr/` (ADR-0001 – ADR-0015, decision register).
6. `docs/product/*`, `docs/roadmap/*`, `docs/testing/ACCEPTANCE_CRITERIA.md`, `docs/architecture/REQUIREMENTS_TRACEABILITY.md`.
7. `docs/reviews/TECHNICAL_FEASIBILITY_PLAN.md`, `TECHNICAL_RISK_REGISTER.md`, `PRODUCT_OWNER_DECISIONS.md`.
8. Evidence of the current system: `docs/audit/*` and `docs/architecture/AUDIT_REVIEW.md`.

## 3. Questions you must challenge

For each area, state whether you agree, disagree or see gaps, with file and section references.

1. **Product alignment.** Does the architecture serve all three pillars (Simulate, Validate, Defend), or has it drifted toward a change-validation tool around Batfish? Are the PB-01 – PB-66 dispositions defensible? What would a master specification likely require that is missing?
2. **Architectural complexity.** Are the 8 engine types, the lab tier and the decision register proportionate for a 3–4 engineer team? What would you cut or defer? Is anything speculative (SIMULATION_ENGINE §12)?
3. **Infrastructure domain model.** Is one unified model credible across network, compute, services, cloud, OT and identity? Are natural keys, provenance and the requirement types (ADR-0008) sufficient? Where will the model break first?
4. **Simulation fidelity.** Are the F0–F5 levels and the capability matrix honest? Is any claim stronger than its engine? Is three-valued propagation sound?
5. **Engine contracts.** Can ADR-0014 actually host Batfish, an L2 engine, a DES kernel and a lab runner without leaking types? Is preflight implementable? Is the cross-engine consistency rule (run pinning) sufficient?
6. **Persistence semantics.** Verify manifests vs revisions (ADR-0002), A → B → A, CAS branches, tenant-scoped dedup, the GC race protection, transaction boundaries and cache keys. Construct counterexamples.
7. **Security boundaries.** Look for cross-tenant channels (storage, caches, Batfish, jobs, logs, exports, backups). Is HMAC redaction key custody sound? Are RLS, roles and the maintenance-job design correct?
8. **Concurrency and consistency.** Concurrent change sets, composition, GC, job retries, cancellation. Find races.
9. **Failure handling.** Engine crash, timeout, budget exhaustion, partial results, cancellation. Can any path produce a misleading `PASS`? (Check SIMULATION_FIDELITY §5.2–5.2.2 against CHANGE_VALIDATION §4.)
10. **Performance assumptions.** NFR-02/03 and the Workbench latency hypotheses are **unmeasured**. Are the spike thresholds sensible?
11. **Technology selection.** Batfish (activity verified, capabilities not experimentally verified), containerlab, FRR, Linux namespaces and bridges, Firecracker, PostgreSQL, FastAPI, React/TypeScript, Cytoscape.js, Kubernetes/Helm. Licensing (GPL/LGPL items) and maintenance risks.
12. **Operational requirements.** Is the self-hosted deployment (single node and Helm, air-gapped) operable? Key management? Observability?
13. **MVP feasibility.** Increments 0–3 (~40 weeks, estimate) and the critical path. Is the MVP too large or too small?
14. **Migration strategy.** Does it preserve customer data and F1 semantics? Are the rollback paths credible?
15. **Requirements completeness.** Use REQUIREMENTS_TRACEABILITY and the PB table. Where are gaps beyond D-01?
16. **Acceptance criteria quality.** Are the ACs measurable, unambiguous and testable by automation? Do any test the documentation rather than behaviour?

## 4. Known gaps and limitations (do not rediscover; assess their impact)
- D-01: the master specification was not available, so requirements completeness against it is unverifiable.
- No spike has been executed (TECHNICAL_FEASIBILITY_PLAN). Batfish capabilities are documented, not experimentally verified.
- CI: the `test` job's image vulnerability gate fails on CVE-2026-119586 (SQLite CLI, no upstream fix); D-14 is pending. No suppression was added.
- All acceptance criteria are future tests. None is implemented.
- Effort estimates are estimates.

## 5. What the automated checks do and do not prove
`scripts/check_architecture_docs.py` proves **structural** consistency only: links resolve, IDs are unique and defined, traceability is complete, statuses are not "Accepted", ADRs have required sections, and PB dispositions agree with increments. It does **not** prove that the architecture is correct, feasible or secure. That is your job.

## 6. Expected output
A findings report (e.g. `docs/reviews/PHASE_3_FINDINGS.md`, or PR review comments) with: ID, severity (blocker/major/minor), area (from §3), evidence (file:section), the problem, a counterexample where applicable, and recommended resolution. Add an overall assessment per area. **Do not modify the architecture documents yourself unless asked. Do not approve or merge.**
