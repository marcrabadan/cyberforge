# ADR-0002: Revision history separated from tenant-scoped content manifests; change sets as the only write path

**Status:** Proposed · **Date:** 2026-12-02 · **Revised:** corrective review (Codex CX-2), Project Phase 2 finalization (F-01, F-04, F-05), Project Phase 3.1 (DATA-01, DOM-01, DOM-02, DATA-03) · **Owner:** Architecture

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

**Project Phase 3.1 revision.** (1) Content-addressed rows and blobs are **workspace-scoped**, `(workspace_id, content_hash)`; cross-workspace deduplication is deferred (DATA-01, TARGET_ARCHITECTURE §6.1). (2) Destructive GC is disabled for Project Phase 4; the collector reports only (TARGET_ARCHITECTURE §6.4). (3) Imported assets are matched by source identity, never by display name; hardware replacement is an explicit operation (DOM-01, INFRASTRUCTURE_DOMAIN_MODEL §3.0). (4) An import never deletes; deletions are proposed only from complete scoped collections or explicit tombstones (DOM-02, CHANGE_VALIDATION §3). (5) Legacy migration uses a fenced cutover and preserves acknowledged writes on rollback (DATA-03, MIGRATION_STRATEGY §3.1).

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

Project Phase 3.1: Workspace-scoped storage costs more storage than tenant-scoped deduplication; the cost is accepted for Project Phase 4.

## Verification criteria
AC-1.1, AC-1.2, AC-1.5, AC-1.11 – AC-1.13, AC-1.31, AC-1.33, AC-1.34.

Project Phase 3.1: AC-1.50, AC-1.51, AC-1.53, AC-O.17.

## Spike results (Project Phase 4, 2026-12-11)

Spike R1 passed on PostgreSQL 16: RLS p95 overhead of 0.9 % (point lookup) and 3.7 % (1,000-row
manifest read) on 1M entity versions, tenant-scoped identical inserts without cross-tenant waits
(AC-1.31), and a GC race with zero dangling references where the unlocked negative control left
some (AC-1.33). E12 shows that whole-state revision blobs are too coarse at 50,000 entities (1.6 s
per edit), which supports the per-entity manifests decided here. Evidence:
[results record](../../reviews/phase-4/PHASE_4_RESULTS.md). Independent review pending; the status
stays Proposed.

## Reconsideration triggers
Manifest sizes beyond the envelope; storage growth showing the need for cross-workspace dedup within a tenant; a requirement for cross-workspace merges.
