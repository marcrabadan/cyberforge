# ADR-0002: Revision history separated from content-addressed manifests; change sets as the only write path

**Status:** Proposed (revised in the corrective review) · **Date:** 2026-12-02

## Context
Today each project is one JSON document holding topology, history, exercises and runs, rewritten on every mutation (`store.change`). Snapshots copy the whole model, are capped at 25 (D3), and cannot be diffed at entity level. There is no representation of an intended change. Writers validate inconsistently (D1), and imports cannot delete (D5).

The first draft of this ADR made the revision ID equal to the SHA-256 of its content manifest while also giving revisions parents, author and time. The Codex review showed this is inconsistent. For a history A → B → A, the third revision has the same content hash as the first but a different parent, author and time. One immutable row cannot represent both occurrences: reusing it loses the history edge, and updating its parents breaks immutability and can create a cycle. The migration strategy (linear chain plus deduplication) inherited the same contradiction.

## Decision
1. **Manifests (content identity).** `manifest_id = sha256(canonical manifest)`, where a manifest maps `entity_id → entity_version content hash`. Manifests and entity versions are immutable and deduplicated. Identical content always shares one manifest.
2. **Revisions (history identity).** A revision is a history node: `revision_id` (ULID, opaque, unique), `manifest_id`, `parent_revision_ids` (0 for root, 1 linear, 2 merge), `change_set_id`, `author`, `created_at`, and `revision_digest = sha256(manifest_id ‖ sorted parent revision_digests ‖ change_set_id ‖ author ‖ created_at)`. The digest chains ancestry (tamper-evident). Revisions are immutable. Parents are always earlier revisions, so the history is acyclic by construction.
3. **No-op rule.** Materializing a change set whose resulting manifest equals the base revision's manifest creates **no** revision; the change set is reported as empty. Saving an unchanged model or moving layout creates nothing.
4. **Return to earlier content** (A → B → A, rollback, revert) creates a **new revision** that references the earlier manifest, with the current head as parent.
5. **Branches** are mutable pointers to revision IDs, updated by compare-and-swap on the expected head revision.
6. **Runs** reference `revision_id` (what was analysed) and record `manifest_id`. Engine result caches (e.g. Batfish snapshots, F1 sweeps) are keyed by `manifest_id + engine version + parameters`, because computation depends only on content.
7. **Change sets are the only write path** for model data, from every entry point.
8. Exercise data stays in the legacy document table (frozen) and is outside manifests.

## Alternatives
- *Revision ID = content hash (first draft):* rejected (above).
- *Revision ID = hash including ancestry (Git-commit style), with no separate manifest table:* works for history, but loses cheap content-equality queries and cache reuse. The chosen design keeps both properties, and `revision_digest` provides the Git-style integrity anyway.
- *Keep the document and split histories into tables (audit recommendation):* fixes contention, but not entity-level diff, branching or change semantics.
- *Event-sourced model:* harder to query; change sets already form an operation log.

## Consequences
+ A → B → A is representable without mutation; history stays acyclic; content deduplication and cache reuse are preserved.
+ Migration builds a linear chain of revisions while sharing manifests (MIGRATION_STRATEGY §3).
− Two identifiers appear in APIs and envelopes. Documentation and UI must explain revision vs content.
− Garbage collection of unreferenced manifests and entity versions is needed (only after no revision references them).

## Verification
AC-1.1, AC-1.2, AC-1.11, AC-1.12, AC-1.13 (ACCEPTANCE_CRITERIA).
