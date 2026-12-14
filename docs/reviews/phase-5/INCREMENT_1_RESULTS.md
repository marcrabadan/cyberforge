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

Review follow-up (PR 16): `service.impact` sweeps every candidate asset, so a provider that the change adds is checked
too (a provider absent from the baseline had no baseline impact). An engine timeout returns at the deadline without
waiting for the engine. Both have regression tests that fail on the earlier code.

## Slice 3: validation runs as fenced jobs, engine cache, pinning, cancellation (`cyberforge/validation/jobs.py`)

Runs and jobs use the Phase 4 fenced worker (`cyberforge/twin/worker.py`): sealed plan, attempt fencing under row locks,
one terminal compare-and-set, workspace row-level security. Slice 3 adds the run envelope and an engine cache whose
entries are written inside the same fenced publication, and it connects the worker to the model store and the engine
registry.

| AC | Result | Evidence (`tests/test_inc1_jobs.py`, PostgreSQL 16) |
|---|---|---|
| AC-1.9 | **PASS.** A worker killed after answering and before publishing leaves its job claimed; after lease expiry a second worker re-claims it (attempt 2) and each question has exactly one result. Five idle cycles leave every run, job, result, event, cache and conflict row unchanged. | `test_ac_1_9_…` |
| AC-1.13 | **PASS.** Two revisions with the same manifest: the second run's five checks are cache hits (the engine is not called), each envelope carries its own `revision_id` and the shared `manifest_id`, and the results are equal. | `test_ac_1_13_…` |
| AC-1.32 | **PASS.** Identical manifests in two tenants give no cross-tenant hit. Within a tenant, a changed vendor-profile version, assumption override, seed or engine version misses, and an unchanged input set hits (`envelope.cache_hits`). | `test_ac_1_32_…` |
| AC-1.34 | **PASS.** A crash after content is written, mid-transaction (revision inserted, branch not moved) or just before commit leaves no revision and no content. The retry with the same idempotency key creates exactly one revision, and a further retry, standing in for a job that died before settling, returns the same revision ID. The branch CAS is in the revision's transaction. | `test_ac_1_34_…` |
| AC-1.35 | **PASS.** With a budget of 60 over 100 assets and no violation, `spof.delta` reads `NOT_EVALUATED (partial 60/100)` and the aggregate is `INCOMPLETE`. A violation at the 11th asset is `FAIL` with a witness naming it. | `test_ac_1_35_…` |
| AC-1.36 | **PASS (validation part).** Cancelling after two answered checks keeps them, marks the other three `NOT_EVALUATED (cancelled)`, seals `CANCELLED` with `INCOMPLETE`, and a later worker publishes nothing. With a gating FAIL already stored, the cancelled run is `FAIL`. The scenario checkpoint clause comes with the temporal kernel (slice 5). | `test_ac_1_36_…` |
| AC-1.37 | **PASS.** Registering a newer engine version during a run does not change the version the run uses (every result names the pinned version, and the new engine is never called). A run planned afterwards pins the new version. A process that no longer has the pinned version answers `NOT_EVALUATED (pinned engine version unavailable)`. | `test_ac_1_37_…` |
| AC-1.45 | **PASS (product runs).** 25 races between finishing and cancelling a run each leave exactly one terminal record, and the report equals the seal. The truth table T01 – T22 is covered by the Phase 4 suites on the same aggregator. API, CLI and webhook projections come with slice 6. | `test_ac_1_45_…` |
| AC-1.46 | **PASS (cache part added).** An attempt whose lease expired and was re-claimed is refused and writes no result and no cache entry. The other fencing cases are covered by the Phase 4 worker suites on the same tables. | `test_ac_1_46_…` |

Engine failures are never cached, so a later run tries again. A NOT_APPLICABLE answer whose scope proof differs from
the plan is stored as `NOT_EVALUATED`.

Review follow-up (PR 17): a run whose last result committed but whose worker died before sealing is sealed by the
next idle cycle (which otherwise still writes nothing). An empty planned scope with its proof is stored as
`NOT_APPLICABLE`, and an engine answer the verdict layer refuses (for example FAIL without a witness) settles as
`NOT_EVALUATED (result rejected: …)` instead of being retried forever. The SPOF sweep computes each failure state once
per swept asset.

## Slice 4: legacy migration, source identity, import completeness (`cyberforge/model/legacy.py`, `cyberforge/model/inventory.py`)

| AC | Result | Evidence (`tests/test_inc1_migration.py`) |
|---|---|---|
| AC-1.4 | **PASS.** Re-importing the example Compose file without one `depends_on` gives one `remove_requirement` proposal that names the authoritative source and needs approval; approved, it removes the requirement. From a non-authoritative source it is only a warning. Requirements from other sources are untouched. | `ComposeReimport` |
| AC-1.5 | **PASS.** For the ten examples and the 48 F1 reference graphs, the F1 engine on the migrated entities and the legacy engine agree on the affected set of every single failure (zero mismatches; a deliberately dropped requirement is detected). Legacy snapshots replay as one linear chain: an identical snapshot maps to the same revision, identical content shares one manifest, the chain verifies, and re-running the migration replays without a new revision. A branch that already holds other content is refused. | `Equivalence`, `test_ac_1_5_…` |
| AC-1.50 | **PASS (model part).** With the Phase 3.1 fixture: identical names from different sources stay four distinct assets and are reported as collisions; the record without a native ID is queued for review; re-importing the same records yields no operation and, on PostgreSQL, no revision. A rename and an explicit hardware replacement keep the asset ID, links and evidence history; the state at instants 4, 7 and 9 is reconstructed; a serial change without an operation is queued, and a replacement with an unmapped linked interface is refused. | `Identity`, `test_ac_1_50_…` |
| AC-1.51 | **PASS.** Batches I1 – I6 give the fixture's expected completeness, proposals, unobserved entities and warnings on model entities. An import's own operations only mark entities `unobserved`; a deletion is a `delete_entity` proposal that needs approval. Five repeated partial batches never become a deletion, and tombstones bind to source, ID and authorized scope. | `Completeness` |

Identity, names, incarnations, interface links and evidence live in entity provenance, so they are revisioned with the
entity. The review queue is returned to the caller; storing it is part of the API work (slice 6).

Review follow-up (PR 18): IaC entity IDs are qualified by the source instance, so identically named resources of
two Compose sources stay distinct and one source's re-import never proposes removing the other's requirement. An
observation older than the latest one folded into an asset is queued for review (`stale-observation`) and changes
nothing; replaying an already recorded observation is a no-op.
## Slice 5: temporal kernel over model revisions (`cyberforge/temporal/kernel.py`)

The Phase 4 kernel (`cyberforge/twin/kernel.py`) stays the evidence for effective-state binding and causal replay on
network estates (AC-1.48, AC-1.49, suites `test_p4_twin` and `test_p31_network_and_simulation`). This slice adds the
kernel the change core uses: it runs on a model revision's entities with the F1 logical engine.

| AC | Result | Evidence (`tests/test_inc1_temporal.py`) |
|---|---|---|
| AC-1.18 | **PASS.** The same scenario and seed give a byte-identical canonical log, whatever the input order. With seeds 7, 8 and 9 the unseeded events are identical and only the seeded failures differ. | `Determinism` |
| AC-1.19 | **PASS.** A checkpoint at t = 0, 100, 129, 130 and 500, restored in a fresh kernel, continues to the same log as an uninterrupted run. A branch from a checkpoint records its parent (scenario identity, checkpoint digest, sequence number). Exceeding `max_events` ends `INCOMPLETE` with coverage. | `Checkpoints` |
| AC-1.20 | **PASS.** HA pair, firmware upgrade on member A with an injected `boot_loop`: the service is DOWN for [100, 130), which is the declared 30 s failover timer, then DEGRADED until the rollback completes at 700, then UP. Every interval after t = 0 has a causal chain back to the injection. Without the injection, the degraded interval ends with the upgrade; a standby failure causes no failover. | `UC06` |
| AC-1.36 | **PASS (scenario part).** A cancelled scenario ends `CANCELLED` / `INCOMPLETE` and returns a final checkpoint, which resumes to completion. | `test_ac_1_36_…` |
| AC-1.40 | **PASS.** Replaying a completed scenario with its pinned inputs gives a byte-identical log. When the pinned engine version is not installed, replay is refused with that reason. Restore is refused for another manifest, scenario or engine version. | `Replay`, `test_restore_refuses_…` |

**PR 19 review follow-up.** Three kernel findings were real and are fixed, each with a regression test shown failing first (`ReviewFollowUps` in `tests/test_inc1_temporal.py`): a recovered interval now names the event in the tick that restored the asset rather than the tick's last event; a failover completion whose takeover was superseded by a newer one is logged `stale` and no longer ends the newer takeover; and takeovers start when the active member becomes effectively DOWN in the F1 engine, so a failure through a mandatory dependency gets the same failover timer as a direct failure.

## Slice 6: change lifecycle, API v2, CLI, audit, approvals (`cyberforge/changes.py`, `cyberforge/api_v2.py`, `cyberforge/cli.py`)

A change is a branch forked from the base head plus one change set. `/api/v2/workspaces/{ws}/changes` proposes,
validates (fenced run of slice 3), approves, accepts risk and records. Workspaces are tenant-scoped (another tenant's
workspace is a 404). The CLI exits with the sealed aggregate's code.

| AC | Result | Evidence (`tests/test_inc1_changes.py`, PostgreSQL 16) |
|---|---|---|
| AC-1.15 | **PASS.** `network-change@1` with `allow_incomplete`: aggregate `INCOMPLETE`, `reachability.declared_flows` is `NOT_EVALUATED (engine not available)`, and the CLI exits 3. PASS exits 0 and FAIL exits 1. | `test_ac_1_15_…`, `test_cli_exit_codes_…` |
| AC-1.16 | **PASS.** Without `allow_incomplete`: `422 profile-not-runnable` listing the missing capability, and no job is enqueued. The CLI exits 4. | `test_ac_1_16_…` |
| AC-1.17 | **PASS (API, run report, CLI).** Needs `change:accept-risk` (an editor gets 403, audited). The verdict stays `INCOMPLETE` in the change and the run report. A FAIL on a critical invariant is refused (422). An expired acceptance no longer counts and recording is refused. A past expiry is refused. The acceptance is audited with request and run IDs. Export and webhook projections of v2 runs do not exist yet. | `test_ac_1_17_…` |
| AC-1.27 | **PASS.** Proposal, validation, decisions and denied actions write audit rows with request ID (the server's `X-Request-ID`), actor, tenant, change set, revision and run. The runtime role gets a permission error on UPDATE or DELETE of audit rows and decisions. Workspace erasure removes them through the migration identity. | `test_ac_1_27_…` |
| AC-1.28 | **PASS.** Moving the base branch head after approval makes the change `stale`. Recording and re-approval are refused (409) until rebase and revalidation. | `test_ac_1_28_…` |
| AC-1.29 | **PASS.** A change set over 5,000 operations or with an operation over 64 KiB is refused with the named limit before anything is written (no branch, change set or revision). The whole change set is capped at the 4 MiB HTTP body limit, and a model at 100,000 entities. | `test_ac_1_29_…` |
| AC-1.54 | **PASS.** Approval is refused before validation and while the run is not sealed. Once sealed it records the binding tuple `{change_set_revision, base_manifest_id, candidate_manifest_id, run_id, sealed_aggregate, profile, engine_set_digest}`. Any change of the tuple or of either branch head makes the change `stale`. | `test_ac_1_54_…`, `test_ac_1_28_…` |

The Workbench UI parts of these criteria wait for D-04 (E08 human trials).

**PR 20 review follow-up.** Four findings were real and are fixed, each with a regression test shown failing first: every `/api/v2` change route now requires a workspace grant (none or revoked answers 404, and a viewer grant caps the caller at viewer), matching `twin.authz` and the worker's C13 checks; read-only callers are refused per action in `Changes`, not by the shared dependency, so every denied change action is audited; a malformed or zone-less `expires_at` is a 422 refusal, not a 500; and `record` now holds the base and change branch writer locks (`ModelStore.hold`) and the change row lock while it checks that the latest decision's binding equals the current one and writes the record, so no head can move between the freshness check and the record.

## Track O-2: keyed redaction with key custody (`cyberforge/redaction_keys.py`)

Phase 4 delivered the token format and redaction rules (`cyberforge/twin/redaction.py`, E10). Its keys were derived
from one master key, so a deleted workspace's keys could always be derived again. O-2 replaces that derivation with
custody: each (workspace, epoch) gets a random key, stored only wrapped (AES-256-GCM, with workspace and epoch as
associated data) under a redaction KEK that only the ingest worker mounts.

| AC | Result | Evidence (`tests/test_track_o2.py`, PostgreSQL 16) |
|---|---|---|
| AC-2.7 | **PASS (stored, logged and queued data).** After ingesting the Phase 4 canary configurations into blobs and a job payload, no canary appears in any row of any workspace-scoped table or in the captured logs. Redacted configs keep their line count and redact exactly the canary lines. Batfish snapshot files come with Increment 2. | `test_ac_2_7_…` |
| AC-2.11 | **PASS.** With every row of the workspace but no KEK, an attacker who has the true secrets cannot match any token. The attempts use SHA-256, prefixed SHA-256 and HMAC keyed with every value in the dump. With the unwrapped key the same attacker matches every token (positive control). | `test_ac_2_11_…` |
| AC-2.12 | **PASS.** The same secret in one workspace and epoch gives identical tokens, a different secret gives a different token, and another workspace gives a different token. | `test_ac_2_12_…` |
| AC-2.13 | **PASS (static check and runtime probe).** The API modules neither import the custody module nor name the KEK variable. Custody refuses to start without the KEK file or with a KEK equal to the data KEK. The runtime role cannot update wrapped keys. Each unwrap writes an audit row with workspace, epoch and job. | `test_ac_2_13_…` |
| AC-2.14 | **PASS.** After rotation new imports use epoch 2, and comparing tokens across epochs answers `UNKNOWN (different redaction epochs)`. | `test_ac_2_14_…` |
| AC-2.15 | **PASS (database part).** Workspace deletion erases every wrapped key and nonce, and no key can be unwrapped for any of its epochs afterwards. Making a restored pre-deletion backup undecryptable needs KEK versioning in a KMS (AC-O.15), which is deployment work. | `test_ac_2_15_…` |

**PR 21 review follow-up.** Two findings were real and are fixed, each with a regression test shown failing first. A raw 32-byte KEK file is now used exactly as read: whitespace bytes are valid key material, and only the hex form is trimmed. A malformed hex KEK is refused as `KeyUnavailable`. The first use of a workspace now creates epoch 1 only if, under the workspace lock, there is still no epoch. Two concurrent first redactions therefore share epoch 1, and neither one advances the epoch.

## Track O-1: tenant isolation (RLS, role separation, cross-tenant matrix)

The versioned model (`model.*`) and the twin (`twin.*`) already ran under separate runtime roles (no BYPASSRLS, not
owner) with workspace-scoped, forced row-level security on every content table. O-1 closes the remaining gaps and
adds the AC-O.1 matrix.

- **Directory tables scoped.** `twin.workspace`, `twin.grants` and `model.workspace` were readable by the runtime roles
  without a workspace setting, which disclosed workspace ids, tenants and grantees. They now have read policies
  bound to `cf.workspace`. `authz.role_of` runs inside the workspace transaction like every other runtime query.
- **No cross-tenant bypass in v2.** A principal-file administrator is a legacy global administrator. Under
  `/api/v2` it could reach another tenant's workspace when a grant row for it existed. The v2 tenant check is now
  strict: another tenant's workspace answers exactly like a missing one, whatever grant rows exist.

| AC | Result | Evidence (`tests/test_track_o1.py`, PostgreSQL 16) |
|---|---|---|
| AC-O.1 | **PASS (v2 routes, job types, runtime roles).** Two tenants × {admin, editor, viewer, project-restricted (no workspace grant), deprovisioned} × every `/api/v2` route. A test checks that the matrix lists every served route. Another tenant, or no grant, gets the same 404 as a missing workspace and leaves no audit row. Deprovisioned identities get 403. Read-only callers are refused per action, and each refusal is audited. Workers bound to one workspace never claim or report the validation or ingest jobs of another, even when they name its runs. Without a workspace setting, both runtime roles read zero rows from every table they can select. Bound to one workspace, they see none of another's rows and cannot write them. Both fixes were shown failing first: a cross-tenant 201, and 23 grant rows visible without a setting. | `test_ac_o_1_…`, `test_every_v2_route_is_in_the_matrix` |

The legacy `/api` routes keep their project ACL model (Phase 2, `organization.role`) and are not customer-data paths
under ADR-0013. Deprovisioning in the matrix is simulated at the provisioning check; the SCIM lifecycle itself is
covered by the Phase 2 SCIM tests.

## Slice 7: conservative scoping of network-scoped checks (`cyberforge/validation/scoping.py`)

A network-scoped check (`reachability.*`) is `NOT_APPLICABLE` only when the planner proves that the change cannot touch
the network. That holds when every changed entity is an existing, non-network asset whose changed attributes are all
host-local (installed software, ownership, criticality), or an invariant or constraint. Any of these makes the check
applicable:

- an added or removed asset;
- any change to a network-layer asset;
- a change to a host's type, zone, addresses or VLAN;
- any relationship change other than a `depends_on` between two non-network assets.

The proof names what the change touched and is the check's listed reason, in the in-process runner and in the sealed
run report. A planned empty scope is `NOT_APPLICABLE` even while the check's engine is not installed, because there is
nothing to evaluate.

| AC | Result | Evidence (`tests/test_inc1_scoping.py`) |
|---|---|---|
| AC-1.22 | **PASS (F1 model).** A host package change (`software_version`) makes `reachability.declared_flows` `NOT_APPLICABLE`, with the reason naming the entity and attribute, on both the runner and the job path. A firewall config change, or a host's zone, address or VLAN change, makes it applicable. So do a new segment, a removed host, a new link and a dependency on a network asset. A profile whose gating checks are all `NOT_APPLICABLE` aggregates to `INCOMPLETE` (exit 3). The negative control without the planner change fails three tests. | `AC_1_22`, `AC_1_22_Jobs` |

The F2 entity kinds (`Interface`, `Vlan`, `Zone`, device configuration) arrive in Increment 2. Until then, the network
assets and the network attributes of hosts stand in for them, and AC-1.47 (a broken transit flow is `FAIL`, never
`NOT_APPLICABLE`) needs the F2 engine.

**PR 23 review follow-up.** One finding was real and is fixed, with a regression test shown failing first. Preflight now runs after scoping, in both the runner and the job path. It asks for engines only for applicable gating checks (CHANGE_VALIDATION §4.3). As a result, a host package change validates under `network-change` without `allow_incomplete`, with `reachability.declared_flows` `NOT_APPLICABLE`, and a firewall change is still refused with `422 profile-not-runnable`.

## Slice 8: retention and pinned storage on the model store (`cyberforge/model/retention.py`)

These revisions are pinned:

- a branch head;
- the base of a change set;
- a candidate or baseline that a validation run names;
- the base or candidate of a recorded change;
- every ancestor of a pinned revision.

A manifest is pinned when a pinned revision or a run envelope names it, a page when a pinned manifest lists it, and an
entity version when a pinned page maps to it. Anything not pinned is collectable.

`plan` only reports. `sweep` deletes only when the gate `CYBERFORGE_MODEL_GC_SWEEP=1` is open (a test or operator
build). It runs through the migration identity in one transaction that holds the workspace's collector lock
exclusively, and computes its plan under that lock. Every binder (`commit`, `fork`) now holds that lock shared, so a
materialization that deduplicates onto collectable content cannot lose it. `retire_branch` removes a branch pointer
(never `main`), and `delete_workspace` erases one workspace's model rows.

| AC | Result | Evidence (`tests/test_inc1_retention.py`, PostgreSQL 16) |
|---|---|---|
| AC-1.25 | **PASS.** The plan collects only a retired branch's tip, its manifest and its one unique entity version. The base and a retired branch whose revision a run names stay readable with their content. A recorded change pins its candidate, and `main` cannot be retired. No page or manifest entry dangles after the sweep. | `test_ac_1_25_…` |
| AC-1.53 | **PASS.** With the gate closed, the sweep is refused and nothing is deleted, while the plan still reports. A sweep that starts while a commit is deduplicating onto collectable content waits for that commit and keeps the content. Fifteen rounds of concurrent commits, forks, retirements and sweeps leave no dangling reference, and every head stays readable. The negative control, without the binders' shared lock, fails both tests, with a dangling entity version. Identical content in two workspaces is two rows. One workspace can neither read nor fork from another's revision, and deleting one workspace leaves the other's identical object readable. | `test_ac_1_53_…` |

**PR 24 review follow-up.** Two findings were real and are fixed. Each has a regression test that was shown failing first.

- **Idempotent retries after a sweep.** A committed change set now records its resulting revision (`model.change_set.revision`). An idempotent retry therefore returns the original revision, marked `collected`, after a sweep has removed it. Before the fix it fell back to the base revision.
- **Runs submitted during a sweep.** `jobs.submit` now holds the collector lock shared (`ModelStore.pinning`) from reading the revisions until the run envelope that pins them is published. A sweep that starts in between waits and then keeps the revisions.

## Slice 9: change report, reproduction and run comparison (`cyberforge/report.py`, `cyberforge/temporal/compare.py`)

**Report page 1.** `GET /api/v2/workspaces/{ws}/changes/{id}/report` shows the aggregate verdict and the approval or
risk state as separate fields. It also lists fidelity per check, the engines' declared assumptions, unknowns and
not-evaluated items, each with its reason. The rest of the report gives the per-check verdicts with witnesses, the
baseline and candidate `revision_id` and `manifest_id`, the profile, the pinned engines, risk acceptances and the
reproduction command.

**Reproduction.** The *verdict body* is the part of the report that the run's pinned inputs determine. Its digest is
in the report. `POST …/runs/{run}/reproduce` (and `python -m cyberforge.cli reproduce`) validates the same inputs
again with the run's engine versions, bypassing the engine cache. It compares the bodies, and the CLI exits 0 when
they are identical and 6 when they differ.

**Run comparison.** `temporal.compare` compares two runs of one scenario on two revisions only when their
denominators match: the same events, horizon, seed, bounds and failover timers, and both runs complete. Otherwise
it answers `not comparable` with the reasons. For a comparable pair it reports, per asset, the intervals that
differ, the downtime delta and the causing entity changes, meaning the changed entities among the asset and its
transitive prerequisites in either model.

| AC | Result | Evidence |
|---|---|---|
| AC-1.10 | **PASS (API and CLI; the Workbench page waits for D-04).** A PASS change that was approved shows `PASS` next to `approved`, with F1 fidelity, the logical engine's assumptions, the revision and manifest ids, and a reproduction command that names the run. An INCOMPLETE change that was risk-accepted lists `reachability.declared_flows: engine not available` under not-evaluated, gives no fidelity for that check, and shows the acceptance. Reproducing a FAIL gives the identical body digest from a new run with no cache hits. When an engine answers differently the reproduction reports `identical: false` and the CLI exits 6. Without the cache bypass, the reproduction is served from the cache, and the negative control fails. Viewers can read the report but cannot reproduce. | `tests/test_inc1_report.py` |
| AC-1.41 | **PASS (backend; the UI view waits for D-04).** On the revision without the standby firewall, the boot-loop scenario keeps `svc` DOWN from 100 to 700 instead of 100 to 130. The comparison reports this with a downtime delta of 570 s and names the removed standby and its relationship as causes. An unrelated new asset is not listed as a cause. The same revision compares as `same`. A different horizon, or a run that stopped at its event bound, gives `not comparable` with the reason and no delta. | `tests/test_inc1_compare.py` |

The O-1 cross-tenant matrix includes the two new routes.

**Review follow-ups (slice 9).** The run report now includes the witness stored with each check result, so a
reproduction whose verdict is unchanged but whose witness differs reports `identical: false` and exits 6
(`test_a_reproduction_with_a_different_witness_differs`). A run without a horizon that leaves an asset DOWN at the end
now reports its downtime delta as undefined (`null`). Before this fix the open interval was counted as negative time
(`test_without_a_horizon_open_downtime_is_undefined_not_negative`). Both tests fail when the fix is removed.

## Slice 10: per-attribute-group provenance and signed webhooks (AC-1.24, AC-1.26)

**Provenance.** `model.provenance` puts each asset attribute into one group: identity, placement, network,
platform, software or ownership. Other entity kinds have one group, `definition`. A group's provenance at a revision
comes from the change set in that revision's ancestry that last changed the group's values. It records the committed
author, the adapter that the operation declared in `via` (`<system>/<instance>`, checked before anything is written),
the change set, the revision and the time. The store derives this from history and does not write it into entity
bodies. Content addressing is therefore unchanged: equal content shares one manifest whoever wrote it (AC-1.11, 1.31,
1.53 still pass). An operation cannot forge provenance, because the author always comes from the committed change set.
`ModelStore.provenance`, `diff(..., groups=True)` and `export` expose it. The API serves it at
`GET …/diff?base=&candidate=` and `GET …/revisions/{rid}/export`. Any workspace grant can read these, and every export
is audited.

**Webhooks.** `twin.outbox` is a workspace-scoped table with row-level security. Each event is written in the same
transaction as the state change it reports:
- `validation.completed` is written when a run is sealed.
- `invariant.violated` is written when a sealed run's `invariants` check fails, and carries the witness.
- `change.state_changed` is written when a change becomes materialized, validating, approved, risk-accepted or recorded.

Every event carries the run, revision and manifest ids, and the baseline revision and manifest ids. Events are only
queued for a tenant that has an endpoint in `CYBERFORGE_WEBHOOKS_JSON`. Delivery is at least once:
- A deliverer claims the oldest due event with `SKIP LOCKED` and holds a lease with an expiry.
- An expired lease can be taken over by another deliverer.
- Settlement is fenced by the lease token, so a deliverer whose lease was taken over cannot settle the event.
- Failed deliveries retry with exponential backoff (1, 2, 4 … minutes, capped at 4 h) up to 6 attempts, then the
  event is marked `failed`.
- Each attempt is signed with HMAC-SHA256 over `<timestamp>.<body>`. `outbox.verify` is the receiver's check,
  including a replay window.

| AC | Result | Evidence |
|---|---|---|
| AC-1.24 | **PASS (backend).** A CMDB adapter imports an asset and a scanner adapter adds software and OS. A user then edits criticality. Each group names its writer and adapter: identity and placement show the CMDB, software and platform show the scanner, ownership shows the user. Network has no value, so it has no provenance. Earlier revisions keep their own provenance. A change set proposed through the API restamps only the group it changed: the candidate's placement shows the editor, and every other group keeps its adapter. The API diff lists the changed group, its old and new values, and its provenance before and after. Exports are byte-identical when repeated, carry the per-group provenance, are audited, and re-import to the same manifest. An operation that tries to forge `author` or `provenance.groups` gets the committing author. An invalid `via` is refused with 422 and nothing is written. A-B-A edits keep one manifest while the provenance moves to the last writer. When every group is stamped on every change, the negative control fails 3 tests. | `tests/test_inc1_provenance.py` |
| AC-1.26 | **PASS (backend).** A real HTTPS receiver with a self-signed certificate checks every signature. The validate, approve and record lifecycle delivers 5 signed events in sequence order. The ids in `validation.completed` match the run envelope. A critical invariant FAIL delivers `invariant.violated` with its witness. Retry: answers of 500 then 503 are retried after 1 and then 2 minutes, with nothing sent before each is due, and the third attempt succeeds. All 3 attempts use one event id and one body. After 6 failures the event is marked `failed` and never sent again. Lease: a second deliverer gets nothing while the first deliverer's lease is live, and takes over once it expires. A stalled deliverer cannot settle over the current lease. Signatures fail on a tampered body, the wrong secret, a timestamp outside the window, or missing headers. A rolled-back transaction or a refused approval writes no event. A tenant without an endpoint gets no events, and RLS hides another workspace's events. Negative controls: removing the lease fence, the expiry takeover or the seal events each makes tests fail. | `tests/test_inc1_webhooks.py` |

The O-1 cross-tenant matrix includes the export and diff routes.

**Review follow-ups (slice 10).**
- **Webhooks are now delivered in production.** `cyberforge.scheduler.cycle`, the Helm scheduler job, now also runs
  `outbox.deliver_due`. It takes the workspaces with due events from `twin.outbox_due`, a `SECURITY DEFINER` function
  that returns workspace ids only. The function checks each workspace under that workspace's own row-level security
  setting. Delivery then happens inside each workspace's RLS-scoped transaction. Evidence:
  `test_the_scheduler_delivers_due_events_across_workspaces`.
- **The adapter label is now resolved per attribute group.** Before, one label was applied to the whole entity. Now
  the change set's operations on an entity are replayed in order, and each group takes the `via` of the last operation
  that changed it. A CMDB operation and a scanner operation in one change set therefore keep their own groups.
  Evidence: `test_several_adapters_in_one_change_set_keep_their_own_groups`.
- Both tests fail when their fix is removed.

## Slice 11: running versus installed software on the versioned model (AC-1.52)

`model.inventory` now includes the Project Phase 3.1 DOM-03 reference model.

**Recording observations.** `observe_software` folds an asset's lifecycle observations into
`provenance.software`: install, staging, reboot, boot, failed boot, fallback and health. Observations are
deduplicated and ordered by time. A malformed observation is queued for review and changes nothing. Re-observing the
same events changes nothing.

**Reading the state.** `software_state` takes the *active* version from what was booted, or fallen back to, after the
latest reboot. It ignores what is installed or staged. If nothing has been observed since the reboot, the active
version and the health are both `UNKNOWN`. A fallback records `rollback` and the version that was active before the
reboot. The asset's `os_version` follows the active version, so its platform-group provenance names the agent that
observed it.

**Exposure and quorum.** `exposure` compares the active version with the fixed version. It uses an explicit version
order when one is given, otherwise numeric parts. A version outside a given order is `UNKNOWN`. `quorum` counts only
`OK` health as up.

**API.** The route is `GET …/revisions/{rid}/exposure?fixed_version=&order=&asset=`. Any workspace grant can read it.

| AC | Result | Evidence |
|---|---|---|
| AC-1.52 | **PASS (backend).** The results for hosts H1 to H4 in `inventory_cases.json` match the hand-written expectations. H1 has the fix staged but not rebooted, so it is `VULNERABLE`. H2 rebooted into the fix, so it is `REMEDIATED`. H3's boot of the fix failed and it fell back, so it is `VULNERABLE` with `rollback` recorded and previous active `5.15.0-100`. H4 rebooted and nothing has been observed since, so it is `UNKNOWN`. The counts are 2 / 1 / 1. Quorum is `UP` at k=3 and `UNKNOWN` at k=4. The naive "fixed package installed" reading would have called all four remediated. The API returns the same counts on a committed revision. Two negative controls each make tests fail: counting a staged boot target as active, and ignoring the latest reboot. | `tests/test_inc1_software.py` |

AC-1.47 still waits for the F2 model, because it needs interfaces, ACLs and routes, and the reachability engine. That work is in Increment 2, which is gated on spikes S1 to S5 and on decision D-03.

**Review follow-up (slice 11).** A list or object in any field of an observation is now checked before set
membership and queued for review. Before, it raised `TypeError` and the whole batch was lost. Each observation keeps
only the fields its kind uses: a reboot that arrives with a stray `version` loses that field. The valid observations in
a mixed batch still apply. The test is in `test_reobserving_changes_nothing_and_bad_observations_are_reviewed`. It
fails without the fix.
