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

## Slice 2: logical engine v2, engine contract, aggregation (`cyberforge/engines/`, `cyberforge/validation/`)

| AC | Result | Evidence (`tests/test_inc1_engine.py`) |
|---|---|---|
| AC-1.6 | **PASS.** A 2-of-3 group stays up after one loss and goes down after two. | `test_ac_1_6_two_of_three` |
| AC-1.7 | **PASS.** Removing the second member of a redundancy group makes `service.impact` and `spof.delta` FAIL with a witness naming the new single point of failure; the inverse change passes. | `test_ac_1_7_…` |
| AC-1.8 | **PASS.** `service_survives(pay, any_single)` fails with a single mandatory provider and passes with a redundant one. | `test_ac_1_8_invariant` |
| AC-1.14 | **PASS.** Every multiset of the five verdicts over 1–6 gating and 0–3 non-gating checks (more than 10,000 plans) gives exactly the §5.2 aggregate; PASS only when every gating check is PASS or NOT_APPLICABLE and one is PASS. Order does not matter. | `Aggregation` |
| AC-1.21 | **PASS.** A fake engine registered for a new capability answers a check in a profile without any model or route change; the conformance kit is green for it and for the logical engine; unregistered, preflight names the missing capability. | `test_ac_1_21_…` |
| AC-1.38 | **PASS.** Crash, out-of-memory, timeout, unavailable and malformed answers all give `NOT_EVALUATED (engine-failure: …)` and an `INCOMPLETE` aggregate, never PASS or UNKNOWN. | `test_ac_1_38_…` |
| AC-1.43 | **PASS.** Two domain controllers as a 1-of-2 requirement: losing one keeps every dependent up; losing both takes down every application that needs the directory. | `test_ac_1_43_…` |
| AC-1.44 | **PASS.** VMs spread over three hypervisors as a `runs_on` group: one host failure keeps the service up; a declared anti-affinity violation is reported by the `lint.anti_affinity` check. | `test_ac_1_44_…` |

Also: the engine is three-valued (UNKNOWN inputs give UNKNOWN only where they could change the answer), and without
UNKNOWN inputs it matches the F1 oracle; a partial sweep under a budget is `NOT_EVALUATED (partial: x/y)`; the
`network-change@1` profile fails preflight with the missing `reachability.declared_flows` capability and, with
`allow_incomplete`, aggregates to `INCOMPLETE` with exit code 3 (the API and CLI parts of AC-1.15/1.16 come with slice 6).
The aggregate is computed by the Phase 4 total verdict function (`cyberforge/twin/verdict.py`, frozen truth table
T01 – T22).
