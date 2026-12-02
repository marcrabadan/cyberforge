# ADR-0002: Revision history separated from tenant-scoped content manifests; change sets as the only write path

**Status:** Proposed · **Date:** 2026-12-02 · **Revised:** corrective review (Codex CX-2), Project Phase 2 finalization (F-01, F-04, F-05) · **Owner:** Architecture

## Context
Today each project is one JSON document holding topology, history, exercises and runs, rewritten on every mutation (`store.change`). Snapshots are capped at 25 (D3). There is no representation of an intended change, writers validate inconsistently (D1), and imports cannot delete (D5). The first draft of this ADR conflated content identity with history (Codex CX-2). Project Phase 2 finalization found that globally deduplicated content rows are incompatible with per-tenant RLS and leak existence across tenants (F-01), and that GC and transaction boundaries were unspecified (F-04, F-05).

## Problem statement
How should the model be stored so that history is immutable and acyclic, identical content is cheap, changes are explicit and validated, concurrent edits are safe, and tenants cannot observe each other's content?

## Decision
1. **Entity versions** and **manifests** are immutable and content-addressed (`sha256` of canonical form), with primary keys `(tenant_id, hash)`. They are deduplicated **within a tenant only**.
2. **Revisions** are immutable history nodes: ULID `revision_id`, `(tenant_id, manifest_id)`, parents (earlier revisions in the same workspace), change set, author, time, and `revision_digest` chaining ancestry. A → B → A gives three revisions and two manifests.
3. **No-op rule:** a change set yielding the base manifest creates no revision.
4. **Branches** are pointers, updated by compare-and-swap on the expected head.
5. **Change sets** are the only write path. Materialization is one transaction (entity versions, manifest, revision, branch CAS), keyed by an idempotency key; blobs are uploaded before it.
6. **Runs** reference revisions and record manifests. Caches use tenant-scoped, complete input keys (TARGET_ARCHITECTURE §6.3).
7. **GC** is per-tenant mark-and-sweep with a grace period and an advisory lock shared with materialization. Revisions are never collected.

## Alternatives considered
- Revision ID = content hash (first draft): cannot represent A → B → A.
- Git-style commit hash without separate manifests: loses cheap content equality and cache reuse.
- Global (cross-tenant) content dedup: larger savings, but it breaks RLS and creates an existence oracle.
- Keep the document and split histories into tables (audit): no entity-level diff or branching.
- Event-sourced model: harder to query; change sets already form an operation log.

## Technical justification
Separating content from history keeps both invariants (immutability, acyclicity) without mutation. Tenant scoping makes every row RLS-assignable and removes cross-tenant timing and conflict channels. Single-transaction materialization with CAS gives serializable branch semantics on PostgreSQL without long locks.

## Consequences
+ Reproducible analysis, cheap branches, explicit changes, safe concurrency, no cross-tenant channel.
− Two identifiers in APIs; less storage saving than global dedup; GC and retention jobs to operate.

## Dependencies
ADR-0006 (jobs for materialization and GC), ADR-0011 (RLS), ADR-0003 (envelope carries both IDs).

## Risks
GC bugs could delete referenced content (mitigated by grace period, lock and AC-1.33). Large manifests could make materialization slow (mitigated by entry-level dedup and an NFR-03 envelope measurement).

## Limitations
No cross-workspace merge semantics beyond branch merges within a workspace. Model size bounded by NFR-03 (unmeasured).

## Verification criteria
AC-1.1, AC-1.2, AC-1.5, AC-1.11 – AC-1.13, AC-1.31, AC-1.33, AC-1.34.

## Reconsideration triggers
Manifest sizes beyond the envelope; storage growth showing the need for cross-workspace dedup within a tenant; a requirement for cross-workspace merges.
