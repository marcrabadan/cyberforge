# Migration strategy

**Status:** Proposed. Revised in the corrective review (revision/manifest separation, training migration in Increment 7, key setup). **Related:** [FEATURE_DECISIONS](../product/FEATURE_DECISIONS.md), [INFRASTRUCTURE_DOMAIN_MODEL §6](../architecture/INFRASTRUCTURE_DOMAIN_MODEL.md), [IMPLEMENTATION_ROADMAP](IMPLEMENTATION_ROADMAP.md).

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
| Project migration | Delete the workspace; un-mark the legacy project (legacy data untouched) |
| v1 freeze (S3) | Feature flag `CYBERFORGE_V1_WRITES=enabled` for one release |
| RLS enforcement | Policy mode back to permissive (logged) |

## 8. Communication

Release notes for each stage list: removed or frozen features, the export path, behavioral changes (envelope fields, no composite score), and the fidelity labels users will now see.
