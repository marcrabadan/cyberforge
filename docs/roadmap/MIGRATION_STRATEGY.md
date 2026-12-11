# Migration strategy

**Status:** Proposed. Revised in the corrective review (revision/manifest separation, training migration in Increment 7, key setup) and in Project Phase 3.1 (DATA-03: capture fencing, write preservation on rollback, explicit gate; §3.1, §7). **Related:** [FEATURE_DECISIONS](../product/FEATURE_DECISIONS.md), [INFRASTRUCTURE_DOMAIN_MODEL §6](../architecture/INFRASTRUCTURE_DOMAIN_MODEL.md), [IMPLEMENTATION_ROADMAP](IMPLEMENTATION_ROADMAP.md).

## 1. Principles

1. **No big-bang rewrite.** The codebase is small (~4,200 lines of Python), and its tested core (propagation, validation rules, parsers, identity) is retained. New modules grow beside it (strangler pattern).
2. **No silent semantic change.** Every migrated workspace must produce identical F1 results to its legacy project on the same inputs, verified automatically before cut-over.
3. **Reversible until confirmed.** Legacy data stays read-only and intact until the operator confirms the migration of each project.
4. **Removal with export.** Removed features keep an export path for one release.

## 2. Stages

| Stage | Increment | State of legacy | State of new |
|---|---|---|---|
| S0 Stabilize | 0 | Fully active; defects fixed; removed features return 410 after a deprecation release | – |
| S1 Coexist | 1 | Projects active; v1 API active | Workspaces available; on-demand migration per project |
| S2 Prefer new | 1→2 | Migrated projects become read-only in v1; un-migrated projects remain editable | v2 API and new UI default; legacy console linked as "classic" |
| S3 Freeze | 2 | v1 model-editing routes disabled for all; exercise routes (frozen features) remain | All model work in v2 |
| S4 Retire | after Increment 7 | v1 read-only for one release, then removed; frozen `exercises` data migrated into professional training (Increment 7) | – |

## 3. Data migration: project → workspace

Tool: `cyberforge migrate-project --project <id> [--dry-run]` (worker job). Steps:

1. Read the legacy project document under its existing row lock.
2. Map entities and relations per INFRASTRUCTURE_DOMAIN_MODEL §6. Provenance `inferred:legacy-migration` for synthesized structures (synthetic interfaces).
3. Create one **revision** per legacy snapshot, in creation order, as a linear parent chain, plus a head revision from the current model **only if its manifest differs from the last snapshot's** (no-op rule). Each revision references a **manifest**. Snapshots with identical content share one manifest, but each keeps its own revision (history is preserved and acyclic; [ADR-0002](../architecture/adr/0002-revision-history-and-content-manifests.md)). The legacy snapshot ID is kept as an alias of its revision ID. The migration records each revision's `revision_digest` so that `verify_history` covers migrated history.
4. Map simulations to analysis runs with engine `legacy-logical-1` and the original result body, marked `historical`.
5. Map components → `Package`, advisories → `Advisory` (literal versions become exact `vers:`; unconvertible entries are listed in the migration report), controls → `SecurityControl`.
6. **Equivalence verification** (blocking): for each revision, run the legacy `core.impact` and the new F1 engine for every single-entity failure (bounded by NFR-03) and compare affected sets after ID mapping. Any mismatch aborts the migration for that project with a report.
6a. **Tenant scoping and data preservation (Project Phase 2 finalization):** all migrated entity versions, manifests and revisions are written under the legacy project's tenant (`(tenant_id, hash)` keys, TARGET_ARCHITECTURE §6.1). The migration runs as a materialization transaction per revision (§6.2). GC is suspended for the workspace until the migration report is accepted. The legacy document is never modified except for the `migrated_to` marker, so customer data stays recoverable from the legacy table at every step.
7. Record the migration report (counts per entity kind, unmapped fields, advisory conversions, equivalence results) as an artifact.
8. Mark the legacy project `migrated_to=<workspace>` and read-only for model routes.

**Not migrated into the model:** labs, missions, incidents, recovery runs, learning data and regression plans. They stay in `legacy_projects`, served by the frozen `exercises` module, until Increment 7 migrates teams, learning paths, competency records and exercise history into professional training (AC-7.4). Regression plans are converted into **invariant suggestions** (`service_survives` for each plan failure) that the user can accept.

### 3.1 Capture, cutover and write-preservation contract (Project Phase 3.1: DATA-03)

The Project Phase 3 review (DATA-03) found that a v1 edit made between capture and cutover, or a
v2-only edit made after cutover, could disappear: there was no source-generation check, and the
documented rollback deleted the new workspace. The corrected contract:

1. **Capture with a source generation.** Step 1 records the legacy document's version counter
   (`legacy_projects.generation`, incremented by every v1 write) and the document digest.
2. **Fenced cutover.** Step 8 is a single transaction that locks the legacy row, requires the
   generation and digest captured in step 1, sets `migrated_to` and read-only, and publishes the
   workspace's branch head. On mismatch, nothing is published, the staged workspace is discarded and
   the migration restarts from step 1. An edit during capture is therefore either in the migrated
   history or causes a restart; it is never lost.
3. **Completeness, not only equivalence.** Verification compares every snapshot alias → revision,
   entity counts per kind, the input digest of each revision and the latest legacy edit time, in
   addition to the single-failure F1 equivalence of step 6.
4. **Write journal after cutover.** Every v2 write to a migrated workspace is a change set and
   revision, so it is already journalled. While the migration is reversible (until the operator
   confirms it), the API also records each acknowledged v2 write in an exportable reverse journal
   (`migration_journal`: change-set ID, ops, resulting manifest).
5. **Interrupted migration.** A crash before cutover leaves the legacy project editable and the
   staged workspace unpublished; it is discarded on restart.

**Gate (explicit, closed).** Migration of customer or legacy project data is **not** part of
Project Phase 4, which uses synthetic data only. The gate opens only when all of the following hold:
AC-O.17 passes on PostgreSQL with an interleaved v1 edit during capture, an interrupted migration,
a v2 edit after cutover and a rollback; the reverse journal round-trips; and the authorized owner
approves the migration procedure. Until then `migrate-project` is not shipped in any release.

## 4. API and UI migration

- `/api/v2` is introduced in Increment 1 with an OpenAPI contract. `/api/*` (v1) responses gain `Deprecation` and `Link: <v2 equivalent>` headers in S2.
- The legacy console is frozen. The new SPA covers model, change and validation views first. Exercises keep the legacy console until Increment 7.
- Webhook event names are versioned (`v2.validation.completed`). v1 `regression.failed` is emitted until S4.

## 5. Feature removal procedure

For each feature marked **REMOVE** in FEATURE_DECISIONS:

1. Release N: feature hidden in UI, route returns data with a `Deprecation` header, and an export endpoint is available (`GET /api/projects/{pid}/export?include=<feature>`).
2. Release N+1: route returns `410 Gone` with a link to the export and release notes; code and tests deleted; Helm values removed with a chart migration note.
3. Data in project documents is retained until the project is migrated or deleted. Migration ignores it.

| Feature | Data to export | Infrastructure to remove |
|---|---|---|
| Quick drills | `labs[]` | Lab Job RBAC, quota template |
| Recovery Kubernetes runtime | `recovery[].observed`, `readiness_history` | Controller Deployment, RoleBinding, NetworkPolicies, image entrypoint |
| AI mentor | none persisted beyond responses | Provider config for mentor |
| Evidence triage | `evidence[]` | – |
| Framework views | control attestations (kept as `SecurityControl` evidence refs) | – |
| Composite score | none (computed) | – |

## 6. Database and deployment migration

- New tables are added by forward migrations (existing `migrations.py` mechanism, version 4+). The `projects` table is renamed to `legacy_projects` in S3 (a view named `projects` is kept for one release).
- RLS (Track O-1) is introduced with `tenant_id` backfilled from the project document's `tenant`. Policies are enabled in permissive mode with logging, then enforcing after the cross-tenant matrix passes.
- SQLite → PostgreSQL migration (`migrate.py`) is extended to new tables, and audit and SCIM tables are included (closes the audit's migration-boundary finding).
- Helm: chart major version bump at S3 (controller removed, worker and Batfish added).
- Keys: the Increment 2 deployment upgrade creates the redaction KEK (KMS key or file-based KEK volume) and the data KEK as **separate** keys. Workspace redaction keys are generated lazily at the first config import. No existing data is affected (no configs are stored before Increment 2).

## 7. Rollback

| Change | Rollback |
|---|---|
| Increment 0 fixes | Standard release rollback; no data shape change except added digests (ignored by older code) |
| Project migration (corrected in Project Phase 3.1) | Before cutover: discard the staged workspace. After cutover: **never delete** the workspace. Replay the reverse journal (§3.1 item 4) into the legacy document as a new legacy generation, verify that every acknowledged v2 write is present, then un-mark the legacy project. The workspace is retained read-only and exportable for one release. *(The Project Phase 2 rule "delete the workspace" discarded acknowledged v2 writes.)* |
| Schema migrations (Project Phase 3.1) | Expand → dual-write or backfill → verify → contract. Every step is reversible until the contract step; the contract step ships only in a later release than its expand step, so a rollback never loses a column that holds acknowledged writes (AC-O.17). |
| v1 freeze (S3) | Feature flag `CYBERFORGE_V1_WRITES=enabled` for one release |
| RLS enforcement | Policy mode back to permissive (logged) |

## 8. Communication

Release notes for each stage list: removed or frozen features, the export path, behavioral changes (envelope fields, no composite score), and the fidelity labels users will now see.
