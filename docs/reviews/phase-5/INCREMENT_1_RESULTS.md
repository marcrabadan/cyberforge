# Increment 1 (unified model, change core, simulation core): results record

**Status:** in progress, delivered in slices. Each slice lists the criteria it covers and the tests that show them.
This record states the author's claims; the tests are the evidence.

## Slice 1: versioned model store (`cyberforge/model/`)

ADR-0002 on PostgreSQL 16 with workspace-scoped row-level security (ADR-0011, Track O-1 for this store).

| AC | Result | Evidence (`tests/test_inc1_model.py`) |
|---|---|---|
| AC-1.1 | **PASS.** A change set that yields the base manifest is recorded as `empty-change-set` and creates no revision and no manifest. Layout is not part of the model. | `test_ac_1_1_no_op_rule` |
| AC-1.2 | **PASS.** 50 concurrent commits against one head: exactly one succeeds, 49 get `HeadMoved` (HTTP 409 at the API), and the winner's parent is the old head. | `test_ac_1_2_concurrent_updates_one_winner` |
| AC-1.3 | **PASS for the store.** Database triggers refuse any model write outside change-set materialization, even for the application role. Routing every product entry point through change sets is slice 4 (migration) and slice 6 (API v2). | `test_ac_1_3_no_model_write_outside_materialization` |
| AC-1.11 | **PASS.** A → B → A gives three revisions and two manifests, `r3.manifest_id == r1.manifest_id`, `r3.parent == r2`, acyclic ancestry, equal content, an entity-level diff. | `test_ac_1_11_a_b_a` |
| AC-1.12 | **PASS.** The application role cannot UPDATE or DELETE revisions, content or change sets (permission error). A superuser edit of a revision is detected by the digest chain. | `test_ac_1_12_immutable_and_tamper_evident` |
| AC-1.31 | **PASS (content part).** Identical content in two workspaces gives one row per workspace; under one workspace's binding the other's rows are invisible, and a foreign revision is indistinguishable from a missing one. | `test_ac_1_31_workspace_scoped_content` |

Also tested: the whole-revision validator rejects a prospective model with entity-level errors and changes nothing
(the audit's D1 case on the new store); an idempotency key makes a retried commit return the first outcome; one edit in a
2,000-entity model writes one new manifest page, not the whole model (Phase 4 E12 observation 1).

**Design notes.** A manifest is a two-level tree: entity keys hash into 256 buckets, each bucket is a content-addressed
page, and the manifest lists the pages. Destructive garbage collection is not implemented (report-only stays the rule
until AC-1.33 with the gated sweep is re-run on this store).
