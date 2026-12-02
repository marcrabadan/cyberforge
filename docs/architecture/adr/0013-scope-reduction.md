# ADR-0013: Scope reduction: remove and freeze off-core features

**Status:** Proposed. Requires decision D-02. · **Date:** 2026-12-02

## Context
The product grew through 19 increments without user validation (docs/product-strategy.md). The audit classified several features as SUPERFICIAL, MOCKED or UNNECESSARY. The brief prioritizes enterprise infrastructure simulation and change validation over disconnected labs.

## Decision
- **Remove:** quick drills and their Kubernetes Job; synthetic recovery runtime, connected range, service fixtures and controller; AI mentor; email/file/behavior triage; compliance framework views; composite resilience score.
- **Freeze** (kept working, no investment, excluded from product claims): incident command catalogue, sectors, missions, teams, learning paths, competency, AI provider registry (off by default).
- **Keep as test fixtures:** protocol Compose exercise.
Details and per-item justification: FEATURE_DECISIONS.

## Consequences
+ Smaller attack and maintenance surface; a clearer product. − Users of the removed features lose them (mitigated by the export path, MIGRATION_STRATEGY §5). − Website and marketing copy must change.
