# ADR-0002: Immutable content-addressed model revisions and change sets

**Status:** Accepted (2026-12-02) · **Date:** 2026-12-02

## Context
Today each project is one JSON document holding topology, history, exercises and runs, locked and rewritten on every mutation (`store.change`). Snapshots copy the whole model, are capped at 25 (D3), omit components and advisories, and are not diffable at entity level. There is no representation of an intended change. Writers validate inconsistently (D1), and imports cannot delete (D5).

## Decision
- The model is stored as content-addressed **entity versions** plus **revision manifests** (`revision_id = sha256(canonical manifest)`). Branches are mutable pointers updated by compare-and-swap.
- Every model write is a **change set** of typed operations applied to a base revision and validated as a whole prospective revision.
- Runs reference revision IDs and are immutable.
- Exercise data stays in the legacy document table (frozen) and is not part of revisions.

## Alternatives
- *Keep the document, split histories into tables (audit recommendation):* fixes contention but not entity-level diff, branching or change semantics.
- *Event-sourced model (event log as source of truth):* more flexible but harder to query, and replay cost grows. Change sets already provide an operation log with materialized revisions.
- *Graph database:* unnecessary at the target size (≤ 50k entities/revision); computation runs in memory.

## Consequences
+ Deduplication (unchanged saves create nothing), reproducibility, cheap diffs, branches for alternatives (UC-10). + Single write path closes D1/D5 classes. − Migration of existing projects (MIGRATION_STRATEGY §3). − Garbage collection of unreferenced entity versions is needed.
