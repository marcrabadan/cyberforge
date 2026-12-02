# ADR-0003: Multi-fidelity engines, mandatory result envelope, non-bypassable verdict aggregation

**Status:** Proposed · **Date:** 2026-12-02 · **Revised:** corrective review (Codex CX-1), Project Phase 2 finalization (F-07 – F-10) · **Owner:** Architecture

## Context
The audit found results credible for their actual question (logical dependency), but presented as more. The first aggregation rule let gating `NOT_EVALUATED` fall through to `PASS` (Codex CX-1). Project Phase 2 finalization found unspecified handling of partial coverage, cancellation, engine failure and cross-engine version mixing (F-07 – F-10).

## Problem statement
How can every result state exactly what it rests on, and how can approval-facing verdicts be made impossible to obtain from missing, partial or failed analysis?

## Decision
- Fidelity levels F0–F5 (SIMULATION_FIDELITY §2); every check declares its level.
- A mandatory envelope with pinned revisions/manifests, engine and profile versions, assumptions, unknowns, per-check coverage, run state and cache hits.
- Check verdicts `PASS/FAIL/UNKNOWN/NOT_EVALUATED/NOT_APPLICABLE`; aggregate `FAIL > INCOMPLETE > UNKNOWN > PASS`. `PASS` requires every gating check `PASS` or conservatively `NOT_APPLICABLE`, at least one `PASS`, and full coverage.
- Partial coverage without a violation, engine failure, timeout and cancellation → `NOT_EVALUATED`. Uninterpretable input → `UNKNOWN`.
- Runs pin all inputs; results across versions are never combined.
- Preflight rejects non-runnable profiles unless `allow_incomplete`.
- Verdicts are never edited; risk acceptance is separate and audited.

## Alternatives considered
Treating NOT_EVALUATED as UNKNOWN (conflates "could not look" with "could not understand"); waivers converting to PASS (PASS would mean different things); a single high-fidelity engine (not credible or affordable); disclaimers in documentation only (proven insufficient by the audit).

## Technical justification
An approval product's core invariant is that `PASS` has one meaning. Encoding the rule in aggregation, with a property test over the full truth table (AC-1.14), makes the invariant mechanical rather than procedural.

## Consequences
+ Small deployments and partial runs cannot approve changes. + Uniform semantics across validation, Workbench and training.
− More `INCOMPLETE` outcomes, which is honest. Profiles need careful scope selectors.

## Dependencies
ADR-0014 (registry for preflight), ADR-0002 (pinned identities).

## Risks
Users may perceive frequent `INCOMPLETE` as product weakness. Mitigated by preflight explanations and engine availability guidance.

## Limitations
`NOT_APPLICABLE` relies on conservative scoping rules (CHANGE_VALIDATION §4.2); mis-specified selectors could over-scope (safe) or, if wrong, under-scope (unsafe), so the selectors themselves need review.

## Verification criteria
AC-1.7, AC-1.14 – AC-1.17, AC-1.22, AC-1.35 – AC-1.38, AC-2.3, AC-2.9.

## Reconsideration triggers
A verdict state that users systematically misunderstand in pilots; a regulator or customer requirement for a different aggregation semantics.
