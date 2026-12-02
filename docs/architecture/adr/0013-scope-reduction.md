# ADR-0013: Scope focus: remove misleading features, freeze authored training, keep a path for every valuable capability

**Status:** Proposed (revised in the corrective review) · **Date:** 2026-12-02

## Context
The product grew through 19 increments without user validation. The audit classified several features as SUPERFICIAL, MOCKED or UNNECESSARY. The corrective review reaffirmed the product identity (Enterprise Infrastructure Simulation, Architecture Validation and Cyber Defence Platform) and required that valuable capabilities not be excluded merely because they are not in the MVP (MASTER_SPEC_RECONCILIATION §5).

## Decision
- **Remove** (misleading or no value, no replacement planned in this form): quick drills and their Kubernetes Job; the synthetic recovery runtime, connected range, hostname-based service fixtures and controller (replaced by the lab runner, ADR-0007); the AI mentor; email/file/behaviour triage; compliance framework views; the composite resilience score.
- **Freeze until rebuilt** (kept working, no investment, excluded from product claims): the authored incident catalogue, sectors and missions. **Professional training is a post-MVP product capability** (Phase 7), rebuilt on the scenario engine. Teams, learning paths, competency and the investigation workspace are reused there.
- **Keep off by default:** AI provider registry (D-06).
- **Keep as test fixtures:** protocol Compose exercise.
- Every capability listed in MASTER_SPEC_RECONCILIATION §5 has a class and a path. Only the items in §5.1 there are permanently out of scope.

## Consequences
+ Smaller attack and maintenance surface without narrowing the product vision. − Users of removed features lose them (export path, MIGRATION_STRATEGY §5). − Training users wait for Phase 7 for new investment.
