# ADR-0013: Scope focus: remove misleading features, freeze authored training, keep a path for every valuable capability

**Status:** Proposed · **Date:** 2026-12-02 · **Revised:** corrective review · **Owner:** Product · **Requires:** D-02, D-11

## Context
The product grew through 19 increments without user validation. The audit classified several features as SUPERFICIAL, MOCKED or UNNECESSARY. The corrective review reaffirmed the product identity and required that valuable capabilities not be dropped merely because they are outside the MVP.

## Problem statement
Which existing features mislead or add no value and should be removed, which should be frozen until rebuilt, and how is every valuable capability kept on a credible path?

## Decision
- **Remove:** quick drills and their Job; the synthetic recovery runtime, connected range, hostname-based fixtures and controller; the AI mentor; email/file/behaviour triage; compliance framework views; the composite score.
- **Freeze until rebuilt:** the authored incident catalogue, sectors and missions. Professional training is rebuilt in Increment 7, reusing teams, learning paths and competency records.
- **Off by default:** AI provider registry (D-06).
- **Keep as test fixtures:** protocol Compose exercise.
- Every capability in MASTER_SPEC_RECONCILIATION has a disposition; only §5.1 there is permanently out of scope.

## Alternatives considered
Keep everything (maintenance and attack-surface cost; misleading results); remove training entirely (contradicts the product vision).

## Technical justification
The removed features either re-express other computations (the Kubernetes fixtures) or present unsupported claims (composite score, fixed-increment metrics).

## Consequences
+ Smaller attack and maintenance surface.
− Users of removed features lose them (export path per MIGRATION_STRATEGY §5); marketing copy must change.

## Dependencies
MIGRATION_STRATEGY §5.

## Risks
Undiscovered users of removed features (mitigated by a deprecation release before removal).

## Limitations
Training users wait until Increment 7 for new investment.

## Verification criteria
AC-0.6 – AC-0.8, AC-7.4.

## Reconsideration triggers
Pilot evidence of demand for a removed feature; D-02 or D-11 rejected.
