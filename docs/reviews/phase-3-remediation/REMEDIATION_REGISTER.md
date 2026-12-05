# Project Phase 3.1 remediation register

**Scope.** One entry per finding in the authoritative Project Phase 3 register
([ARCHITECTURAL_FINDINGS](../phase-3/ARCHITECTURAL_FINDINGS.md), reviewed at `c8352e1`). The Project
Phase 3 reports are unchanged and remain the historical record. Every status below is the
**author's claim**. None is an independent closure. "Experimentally verified" means verified on a
diagnostic reference model with hand-written oracles (`diagnostics/phase3_1/`). It never means
verified on product code, which does not yet implement these contracts.

Status vocabulary: CORRECTED — READY FOR INDEPENDENT REVIEW · CONDITIONALLY CORRECTED · DEFERRED WITH
EXPLICIT GATE · BLOCKED · DISPUTED WITH EVIDENCE.

## Implementation following Phase 3.2 acceptance

The [independent acceptance review](https://github.com/marcrabadan/cyberforge/pull/10) requested
changes on `75660875`. This branch now binds coverage and exemptions to the sealed question plan
(ACC-01/02), validates cached answers and provider quorum (ACC-03/04), preserves job and artifact
ownership across retries (ACC-05), and qualifies paginated removal proposals (ACC-06).
The application and lab install a shared tested dependency resolution (ACC-07).
The statuses below record the earlier remediation submission. Independent verification of the
new revision controls entry to the integrated synthetic proof of concept.

## Summary

| ID | Original severity | Status | Gates Project Phase 4? |
|---|---|---|---|
| ENG-01 | P1 | CORRECTED — READY FOR INDEPENDENT REVIEW | Yes (checkpoint 1) |
| SIM-01 | P1 | CORRECTED — READY FOR INDEPENDENT REVIEW | Yes |
| NET-01 | P1 | CORRECTED — READY FOR INDEPENDENT REVIEW | Yes |
| DATA-01 | P1 | CORRECTED — READY FOR INDEPENDENT REVIEW (destructive GC disabled) | Yes (resolved by disabling destructive GC) |
| DATA-02 | P1 | CORRECTED — READY FOR INDEPENDENT REVIEW | Yes |
| DATA-03 | P1 | DEFERRED WITH EXPLICIT GATE | No (synthetic data only) |
| DOM-01 | P1 | CORRECTED — READY FOR INDEPENDENT REVIEW | Yes |
| DOM-02 | P1 | CORRECTED — READY FOR INDEPENDENT REVIEW | Yes |
| DOM-03 | P1 | CORRECTED — READY FOR INDEPENDENT REVIEW | Yes, for the kernel-upgrade claim |
| SEC-01 | P1 | CORRECTED — READY FOR INDEPENDENT REVIEW | Yes, for any shared job, cache or data path |
| SEC-02 | P1 | CONDITIONALLY CORRECTED | No (customer deletion and DR claims only) |
| SEC-03 | P2 | CONDITIONALLY CORRECTED | No (evidence-integrity claim only) |
| SEC-04 | P3 | CORRECTED — READY FOR INDEPENDENT REVIEW | No (stable ingest format only) |
| REL-01 | P1 | CORRECTED — READY FOR INDEPENDENT REVIEW (SQLite removed from the image; scan green on one image ID) | No (image publication and release) |
| GOV-01 | P2 | CORRECTED — READY FOR INDEPENDENT REVIEW | No (owner decisions remain open) |

**Project Phase 3.2 corrections (2026-12-03, `b8f22ec`).** The Codex review of PR #9 found three
defects in the DATA-02 / ENG-01 reference model `diagnostics/phase3_1/fencing.py`. They are
corrected; see "Project Phase 3.2: Codex review corrections" below. ENG-01 and DATA-02 keep the
status CORRECTED — READY FOR INDEPENDENT REVIEW. These corrections are the author's claim and are
not independently verified.

No finding is disputed. Commits on `architecture/phase-3-remediation`: `000833a` (CI image evidence),
`0ce04f1` (diagnostic fixtures), `16c0180` (specification corrections), `a1e8009` (decision
statuses), `1dbc0c3` (checker anchors), `f1113a2` (GOV-01 checker rule), `d696fe6` (this directory), `593a3d0` and later evidence commits,
and `6d67909` (REL-01: SQLite removed from the production image).


## Project Phase 3.2: Codex review corrections (`b8f22ec`)

Review comments on PR #9 at `02d38db`, all on `diagnostics/phase3_1/fencing.py`. Each defect was
reproduced on the unfixed model before the fix ([VERIFICATION_EVIDENCE](VERIFICATION_EVIDENCE.md)
§2a).

| Codex finding | Root cause | Correction | Regression tests (`tests/test_p31_fencing_regressions.py`) |
|---|---|---|---|
| Bind the fencing check to the job's actual run (ENG-01, DATA-02) | `_fenced()` and the worker seal checked the attempt but never `jobs.run_id`. Both runs' workers held attempt 1, so job A's token published into run B and sealed it `PASS`. | Every worker operation (result, event, outbox effect, worker-initiated seal) requires an existing job and run and `job.run_id = run`. Missing job or run, mismatch, stale attempt and an invalid token are refused with no side effect. | `SqliteBindingTest`, `PostgresBindingTest`: six cases across two independent runs, each asserting an unchanged snapshot of every table |
| Acquire job and run locks in a consistent order (DATA-02) | Publication locked job → run; the seal locked run → jobs. On PostgreSQL the two could deadlock, and neither retried. | One order everywhere: run row, then job rows by id. Applied to claim, lease expiry, publication, events, effects, cancellation, finalization and settlement. | `SqliteLockOrderTest`, `PostgresLockOrderTest`: controlled interleavings, with the first transaction held at `run-locked`, `job-locked` or `before-commit` and the second confirmed waiting (`pg_blocking_pids`). Covers publication vs cancellation and finalization (both orders), events, effects, claim vs seal (both orders), lease expiry vs publication. `test_superseded_lock_order_deadlocks` shows that the old order deadlocks. |
| Reject unknown verdicts before storing SQL results (ENG-01) | SQL `publish_result` did not check `QUESTION_VERDICTS`; `check_verdict()` fell through to `PASS`. `TYPO` sealed COMPLETED / PASS / exit 0. | Validation before storage (exact strings only), aligned with `Run.publish`. Defensive aggregation: an invalid stored verdict or a witness-less stored `FAIL` counts as `NOT_EVALUATED`, and an unknown run state as `ERROR`. SQL publication now takes `coverage`, as the in-memory model does. | `SqliteVerdictTest`, `PostgresVerdictTest`, `InMemoryVerdictTest`: 14 malformed values (incl. `TYPO`, null, lower-case, padded, non-strings), corrupted rows written behind the API, SQL / in-memory agreement on 8 hand-stated sequences |

**Analogous defects found in the narrow review** (same commit; `AnalogousDefectTest` and the cases above):
- An outbox effect ID could be reused by another run's worker; now refused (`rejected:effect-of-another-run`).
- `seal()` raised on a missing job; now refused.
- `claim()` could claim a job of a terminal run; now refused (normally unreachable because the seal settles jobs).
- `kernel.py` settled malformed engine answers (`TYPO` gave `UP`); now rejected as `malformed`, so the epoch is `NOT_EVALUATED`.
- `authz.py` let a job of another workspace take over an existing artifact ID, and raised on unknown jobs; both are now `DENY`.

**Contracts changed:** TARGET_ARCHITECTURE §6.2 (binding; new "Lock order" row), SIMULATION_FIDELITY §5.2
(malformed verdicts, defensive aggregation), AC-1.45 and AC-1.46 (extended). No ADR changed.

**Remaining limitations:**
- These are reference models, not product code.
- The interleavings cover the listed pairs at three lock points, not every possible schedule.
- On SQLite, "waiting" is inferred: the second transaction has not passed `BEGIN IMMEDIATE`.
- Worker identity (which worker holds the lease) is not modelled; "unauthorized" means a request without a valid job, run and attempt token.

**Independent verification required:**
- Re-derive the expected outcomes from the contract text.
- Re-run the PostgreSQL interleavings.
- Confirm that no other operation acquires locks in another order.

---

## ENG-01 · A cancelled validation can have two technical verdicts

- **Root cause.** The aggregate was a function of check verdicts only. It ignored the run's terminal
  state, the planned check set and missing results. Cancellation, finalization and system error were
  separate transitions with no shared seal, so each surface could compute its own verdict.
- **Revised decision.** A sealed check plan. One terminal record written by a compare-and-set from
  `RUNNING` in the transaction that computes the aggregate. A 7-rule total order (`ERROR`, gating
  `FAIL` with witness, cancelled, missing/partial/conflicting, `UNKNOWN`, nothing gating evaluated,
  `PASS`). Every surface projects the record. Approvals bind to it.
- **Changed files.** `docs/architecture/SIMULATION_FIDELITY.md` §5.2 – §5.2.3 and §5.4;
  `CHANGE_VALIDATION.md` §1.2, §4.4; `SIMULATION_ENGINE.md` §11.
- **ADRs.** ADR-0003, ADR-0014 (revised; still Proposed).
- **Requirements and ACs.** FR-062, FR-063, FR-120, FR-133 → AC-1.45, AC-1.54.
- **Diagnostic evidence.** `verdict_truth_table.json` (T01 – T22, hand-written). Every
  permutation of result arrival order. 25 concurrent cancel/finalize races on SQLite and on
  PostgreSQL 16, each with exactly one terminal record. Parity across API, CLI, report, export and
  webhook. The Project Phase 2 rule, run by a recomputing surface, differs in nine cases. Six are false
  `PASS` (T05, T07, T12, T13, T20, T21), and three are wrong non-`PASS` answers (T17, T18, T19).
  `SupersededRuleTest` checks this against hand-derived old outputs.
- **Remaining limitations.** The product aggregator does not exist yet. The races run on a reference
  store, not on the product schema.
- **Implementation impact.** `analysis_runs` gains the sealed plan, attempt and terminal record. One
  aggregation function lives in the validation module. The CLI maps run `ERROR` to exit code 10.
- **Independent verification required.** Re-derive T01 – T22 and the transit-only regression from
  the contract text. Then run E07 and E11 on the product code.

## SIM-01 · Two operating states can share the same engine result identity

- **Root cause.** Result identity and the cache key were the manifest. The simulated overlay (link
  down, failover) was not part of the identity, so results from before a failure stayed valid after
  it. F2 was re-requested only on an active-configuration change.
- **Revised decision.**
  - Fact ownership: one producer per fact kind.
  - Effective-state digest: `sha256{manifest, overlay, assumptions}`.
  - Result identity: (question, digest, engine generation).
  - Dependency identities recorded on derived facts.
  - Same-instant events applied as one tick in content-key order.
  - An epoch barrier makes missing answers `NOT_EVALUATED`.
  - Stale and late results are rejected.
  - Replay equivalence across cold, warm-cache, checkpoint/resume and permuted-input runs.
- **Changed files.** `SIMULATION_ENGINE.md` §5, §5.2; `SIMULATION_FIDELITY.md` §4, §5.2.2;
  `TARGET_ARCHITECTURE.md` §6, §6.3.
- **ADRs.** ADR-0003, ADR-0005, ADR-0014.
- **Requirements and ACs.** FR-036 → AC-1.48, AC-1.49.
- **Diagnostic evidence.** `simulation_timelines.json`.
  - Single-path link cut: `DOWN` for [10, 20).
  - Withheld answer: `NOT_EVALUATED` for [10, 20).
  - Alternate path: `UP` throughout.
  - The manifest-keyed cache reproduces the false `UP` for [0, 30).
  - Replay variants are byte-identical, and resume is refused on an engine or manifest mismatch.
  - A non-owner write is refused.
- **Remaining limitations.** The reference L3 model is a toy reachability function, not Batfish.
  The kernel model is synchronous. Asynchronous delivery is simulated by the barrier.
- **Implementation impact.**
  - The engine request/response types gain the digest.
  - The cache key changes.
  - The kernel needs a barrier step.
- **Independent verification required.** Re-derive the interval tables. Run E03 and E06 with an
  independent recalculation.

## NET-01 · A transit change can omit an affected required flow

- **Root cause.** Flow checks were scoped by endpoint or provider membership in the impact set. A
  transit firewall or router is on the path but is neither an endpoint nor a provider.
- **Revised decision.** The question universe is every declared required and prohibited flow, in
  baseline and candidate, with direction and quantifier. Pruning needs an engine-produced superset
  proof at the same effective state. No pruning proof is accepted in Project Phase 4.
- **Changed files.** `CHANGE_VALIDATION.md` §4.2, §4.4.
- **ADRs.** ADR-0003 (scope via SIMULATION_FIDELITY), ADR-0014.
- **Requirements and ACs.** FR-063 → AC-1.47.
- **Diagnostic evidence.** `flow_scope_cases.json`, cases N1 – N4:
  - N1: a transit-only policy edit on FW1, with neither endpoint of F1 changed
  - N2: a new link that opens a prohibited path bypassing FW1
  - N3: a transit link failure with no configuration change
  - N4: a one-step search budget, which yields `INCOMPLETE`, never `PASS`

  The Project Phase 2 selector omits the failing flow F1 in N3. A route withdrawal and an interface
  change are covered by the contract but not by a dedicated fixture case.
- **Remaining limitations.** Full-universe evaluation costs more F2 queries on large estates. The
  budget behaviour (`NOT_EVALUATED (partial)`) is specified but not measured (E12).
- **Implementation impact.** The scoping function becomes trivial for flow checks. The budget and
  coverage are reported.
- **Independent verification required.** Re-derive N1 – N4. Run E04 and E07 with a transit-only
  change.

## DATA-01 · A workspace lock does not serialize collection of tenant-shared blobs

- **Root cause.** Objects were deduplicated per tenant, but collection was serialized per
  workspace. Two workspaces could bind and sweep the same object under different locks.
- **Revised decision.**
  - Storage is workspace-scoped: `(workspace_id, content_hash)`.
  - Cross-workspace deduplication is deferred.
  - Destructive GC is disabled for Project Phase 4 (report-only).
  - Enabling it later requires the same per-workspace lock for bind and sweep, a final re-check of
    references inside the sweep transaction, and AC-1.53.
- **Changed files.** `TARGET_ARCHITECTURE.md` §6, §6.1, §6.3, §6.4.
- **ADRs.** ADR-0002, ADR-0001.
- **Requirements and ACs.** FR-131 → AC-1.53.
- **Diagnostic evidence.**
  - The review counterexample reproduces on the tenant-shared design.
  - On the workspace-scoped design, cross-workspace binding is impossible.
  - With GC disabled, nothing is deleted.
  - The gated safe sweep keeps a rebound object.
  - Concurrent binders plus a collector leave every pin readable.
  - Deleting one workspace leaves another's identical object intact.
- **Remaining limitations.**
  - Storage grows without collection until a later release.
  - Object-store semantics (S3 listing consistency) are not modelled.
- **Implementation impact.**
  - Primary keys change from tenant to workspace.
  - The GC job ships in report-only mode.
- **Independent verification required.** Run E02 on PostgreSQL with object storage, GC report-only.

## DATA-02 · Lease fencing stops at job settlement

- **Root cause.** Only settlement checked the lease token. Results, events and external effects were
  committed in separate batches without a fence, so a worker that had lost its lease could still
  publish.
- **Revised decision.**
  - Claim increments the attempt.
  - Every published effect requires, in one locked transaction, the caller's attempt, a claimed job
    and a running run. "Every published effect" covers results, events, intermediate artifacts,
    cache writes, external engine results, outbox rows and the seal.
  - Each effect has a logical identity: identical replays are idempotent, and conflicts are
    recorded.
  - External effects go through an outbox.
- **Changed files.** `TARGET_ARCHITECTURE.md` §6 (jobs, outbox), §6.2.
- **ADRs.** ADR-0006, ADR-0014.
- **Requirements and ACs.** FR-120, FR-131 → AC-1.46.
- **Diagnostic evidence.** `fencing.py` on SQLite and PostgreSQL 16:
  - an expired-lease writer is rejected for results, events, outbox rows and the seal
  - duplicate results are idempotent
  - a conflicting result becomes `NOT_EVALUATED (conflict)`
  - no write is accepted after the seal
  - the outbox yields one effect per ID
- **Remaining limitations.**
  - Delivery from the outbox to a non-idempotent external recipient is at-least-once.
  - Recipients must deduplicate by effect ID; this is stated, not tested.
- **Implementation impact.**
  - Every write path in the worker goes through one fenced helper.
  - The outbox table is added.
- **Independent verification required.** Run E11 with a paused worker across lease replacement and
  cancellation.

## DATA-03 · Project migration can freeze a stale source or discard later edits on rollback

- **Root cause.**
  - There was no source-generation check between capture and cutover.
  - Rollback deleted the new workspace, which discarded acknowledged v2 writes.
- **Revised decision.**
  - Capture records the legacy generation and digest.
  - Cutover is fenced: on mismatch it restarts.
  - Verification compares aliases, counts and digests.
  - A reverse journal records acknowledged v2 writes.
  - Rollback after cutover replays the journal and never deletes the workspace.
  - Schema migrations follow expand → backfill → verify → contract.
  - **Gate:** no legacy or customer migration ships until AC-O.17 passes and the owner approves.
- **Changed files.** `docs/roadmap/MIGRATION_STRATEGY.md` §3.1, §7.
- **ADRs.** ADR-0002.
- **Requirements and ACs.** FR-004 → AC-O.17.
- **Diagnostic evidence.** None. The contract is specified but not experimentally verified.
- **Remaining limitations.** No fixture exercises interleaved v1 edits, interruption or rollback.
- **Implementation impact.** Adds `legacy_projects.generation` and `migration_journal`. No
  `migrate-project` in any release before the gate opens.
- **Independent verification required.** Run the review's interleaving test (source edit,
  interrupted import, v2 edit, rollback) before Project Phase 5 migration work.

## DOM-01 · Source identity, display names and hardware replacement are conflated

- **Root cause.** The natural key was "hostname (fallback serial)", so a display name was used as
  identity and replacement was implicit.
- **Revised decision.** Four separate identities:
  - logical asset
  - source identity (system, instance, native id)
  - display name as an interval attribute
  - physical incarnation

  Replacement is an explicit operation with a complete port map. A serial change without that
  operation is queued for review.
- **Changed files.** `INFRASTRUCTURE_DOMAIN_MODEL.md` §1, §3.0, §3.1.
- **ADRs.** ADR-0002.
- **Requirements and ACs.** FR-011, FR-019 → AC-1.50.
- **Diagnostic evidence.** `inventory_cases.json` (identity and lifecycle):
  - same-named devices from two NetBox instances stay distinct, and so do same-named Kubernetes
    services from two clusters
  - a CSV record with no native id is queued for review
  - re-import is idempotent
  - rename and replacement keep `asset_id`, re-pointed links and evidence on the old serial
  - an incomplete port map is refused
- **Remaining limitations.**
  - Overlapping VRFs and mixed-source conflicts are not in the fixture.
  - The Kubernetes analogue in the current importer (`cyberforge/iac.py`) is unchanged code.
- **Implementation impact.**
  - Asset, source-identity and incarnation tables.
  - Importers emit source identities.
- **Independent verification required.** Run E01 with the review's ambiguous-key case.

## DOM-02 · Source authority is treated as evidence of collection completeness

- **Root cause.** An absence from an authoritative source was treated as a deletion, without
  evidence that the collection was complete.
- **Revised decision.**
  - Authority and completeness are separate facts.
  - Completeness is derived per scope from three things: all pages received, a terminal marker, and
    a count equal to the declared total.
  - Deletion is proposed only from a complete scoped collection or an explicit tombstone.
  - Partial batches produce `unobserved`.
  - Imports never delete directly.
- **Changed files.** `CHANGE_VALIDATION.md` §3.
- **ADRs.** ADR-0002.
- **Requirements and ACs.** FR-003, FR-019 → AC-1.51.
- **Diagnostic evidence.** `inventory_cases.json`, batches I1 – I6:
  - two partial batches propose zero deletions
  - a complete scoped batch proposes exactly R2
  - a tombstone proposes R4
  - a non-authoritative absence is a warning only
- **Remaining limitations.**
  - Completeness evidence depends on each adapter reporting pages and totals.
  - Adapters without them are always `PARTIAL`, so they never delete.
- **Implementation impact.**
  - Import batches store completeness evidence.
  - The change-set UI shows it with each proposed deletion.
- **Independent verification required.** Run E01 with partial and then authoritative removal.

## DOM-03 · Installed kernel packages do not establish the running or restored kernel

- **Root cause.** `ComputeHost.kernel` was a single attribute derived from installed packages.
- **Revised decision.** Separate facts: installed, staged/boot target, booted/active (observed after
  the latest reboot), health, and rollback. Exposure uses `active`; without an observation it is
  `UNKNOWN`. Quorum counts only `OK` health.
- **Changed files.** `INFRASTRUCTURE_DOMAIN_MODEL.md` §3.2, §3.2.1.
- **ADRs.** ADR-0005 (kernel events), ADR-0010 (version semantics, unchanged text).
- **Requirements and ACs.** FR-050 → AC-1.52.
- **Diagnostic evidence.** `inventory_cases.json`, hosts H1 – H4:
  - identical package lists give different exposure for H1 (staged only, not rebooted), H2
    (rebooted into the fix), H3 (failed boot, fell back) and H4 (rebooted, nothing observed since)
  - a quorum of 3 is `UP` and a quorum of 4 is `UNKNOWN`
  - the Project Phase 2 package view reports `REMEDIATED` for a host that is still vulnerable
- **Remaining limitations.**
  - Livepatch is not modelled.
  - Distribution backports (a fixed package with an old upstream version) are not modelled.
  - Both remain `UNKNOWN` unless evidence is supplied.
- **Implementation impact.** The software-state entity carries per-fact provenance.
- **Independent verification required.** Run the 200-server kernel trace from the review's
  enterprise workflow validation against AC-1.52.

## SEC-01 · Tenant context alone cannot authorize an asynchronous workspace operation

- **Root cause.** Authorization stopped at the API and the tenant boundary. Jobs, caches, blobs and
  exports did not re-check workspace grants.
- **Revised decision.**
  - Every stage checks (principal, workspace, action) at that moment.
  - Jobs bind tenant, workspace, actor, purpose and authorization epoch.
  - Grants are re-checked at claim, at publication and at download.
  - RLS covers both tenant and workspace.
  - Caches are workspace-keyed.
  - Export links are short-lived, bound and single-use.
- **Changed files.** `SECURITY_AND_ISOLATION.md` §3, §3.1; `TARGET_ARCHITECTURE.md` §6.
- **ADRs.** ADR-0006, ADR-0011.
- **Requirements and ACs.** FR-130, FR-137 → AC-O.14.
- **Diagnostic evidence.** `authorization_matrix.json`, 31 operations across two restricted sibling
  workspaces and a second tenant. It covers revocation before claim (job `REVOKED`), during
  execution (nothing published), and before download or link use. No forbidden effect is recorded.
- **Remaining limitations.**
  - The matrix runs on an in-memory model, not on PostgreSQL roles with RLS.
  - Key-unwrap privileges and no-egress are not in the fixture.
- **Implementation impact.** `workspace_id` is added to every RLS policy. The worker sets the
  workspace setting. Grants are checked in the fenced publication transaction.
- **Independent verification required.** Run E09 with distinct real database roles (the review
  requires that superusers do not stand in).

## SEC-02 · Deleting current wrapped keys cannot establish erasure from recoverable backups

- **Root cause.** Wrapped keys live in the backed-up database, and the KEK survives deletion, so a
  restore revives the data. The "unreadable backups" claim was stronger than the mechanism.
- **Revised decision.**
  - The claim is withdrawn.
  - Deletion states are `DELETED_FROM_LIVE_SYSTEM` (with backup expiry), `PURGED_FROM_BACKUPS`, and
    `CRYPTOGRAPHICALLY_ERASED`. The last is used only with per-workspace KEK versions in a KMS that
    are destroyed on deletion.
  - A deletion ledger outside the backups is applied before the API starts after a restore.
- **Changed files.** `SECURITY_AND_ISOLATION.md` §3 (table), §4.2, §4.3; `TARGET_ARCHITECTURE.md` §6.5.
- **ADRs.** ADR-0011.
- **Requirements and ACs.** FR-134 → AC-O.15.
- **Diagnostic evidence.** None executable. This is a claim correction plus a design.
- **Remaining limitations.**
  - The restore drill has not been run.
  - The ledger's location and protection are specified but not built.
  - The air-gapped profile cannot offer cryptographic erasure.
- **Condition for full correction.** AC-O.15, including the restore drill, passes and the owner
  approves the retention promise (D-12) before any customer deletion or DR claim.
- **Implementation impact.**
  - Deletion reporting.
  - A ledger store.
  - A restore runbook step.
- **Independent verification required.** Restore a pre-deletion database and blobs with ordinary
  recovery authority. Revoked data must stay inaccessible, and surviving data must stay intact.

## SEC-03 · Offline audit verification lacks an independent trusted head

- **Root cause.** The hash chain had no head held outside the writer and backup trust boundary.
- **Revised decision.**
  - Checkpoints (tenant, seq, head, time) MAC'd with an anchor key outside the writer, database
    owner and backup operator boundary.
  - Checkpoints are stored outside the database and its backups.
  - Taken every 15 minutes and on every approval or risk acceptance.
  - Verification outcomes: `VERIFIED`, `TRUNCATED`, `FORKED`, `INVALID_CHECKPOINT`, `UNANCHORED`.
  - Stated detection window: the checkpoint interval.
- **Changed files.** `SECURITY_AND_ISOLATION.md` §5, §5.1.
- **ADRs.** ADR-0011.
- **Requirements and ACs.** FR-135 → AC-O.16 (AC-O.13 unchanged).
- **Diagnostic evidence.** `audit.py`, `AuditCheckpointTest`:
  - a restored prefix is `UNANCHORED` without a checkpoint and `TRUNCATED` with one
  - a rewritten approval is `FORKED`
  - a forged checkpoint is `INVALID_CHECKPOINT`
- **Remaining limitations.**
  - Anchor-key custody and the external store are not built.
  - Loss inside the last interval is undetectable by design.
- **Condition for full correction.** AC-O.16 on the deployed roles before any evidence-integrity
  claim.
- **Implementation impact.**
  - A checkpoint job.
  - An external store.
  - The verification command.
- **Independent verification required.** Compare an earlier valid prefix against an independently
  retained checkpoint on the deployed profile.

## SEC-04 · Two specified redaction encodings disagree on the last character

- **Root cause.** The ADR said 128-bit truncation. The pipeline sliced 26 base32 characters from the
  full digest (130 bits). There was no version field and no test vectors.
- **Revised decision.**
  - Canonical `cf-redact-v1` grammar.
  - Tag: the first 16 HMAC bytes, base32, unpadded.
  - The final character is constrained to `AEIMQUY4`.
  - Parsing is strict.
  - No secret normalization.
  - Comparison is `INCOMPARABLE` across kinds, epochs or versions.
- **Changed files.** `SECURITY_AND_ISOLATION.md` §4, §4.1.
- **ADRs.** ADR-0011.
- **Requirements and ACs.** FR-114 → AC-2.29.
- **Diagnostic evidence.**
  - Five vectors computed outside Python with OpenSSL 3.0.13 and coreutils base32. V1 equals the
    reviewer's value `2JHZ2MMO2CDQQEETRYT66KTLAY`.
  - Two independent implementations (stdlib, and RFC 2104 plus hand-written base32) match every
    vector and 500 random inputs.
  - Seven non-canonical tokens are rejected, including the Project Phase 2 encoding
    `…KTLAZ`.
- **Remaining limitations.** Vendor rendering of tokens into config syntax is unchanged and
  untested here.
- **Implementation impact.** The redactor and parser follow §4.1. No stored tokens exist to migrate.
- **Independent verification required.** A second adapter author reproduces the vectors.

## REL-01 · The reviewed image gate is red and D-14 lacks artifact-level disposition

**Status (2026-12-03, `6d67909`): CORRECTED — READY FOR INDEPENDENT REVIEW.** The text below the
line "Original remediation entry" is kept unchanged as the record of the earlier BLOCKED status.

- **Correction.** SQLite is removed from the production image, the option listed under
  "Blocker" below. It was implemented at the repository owner's request in the authoring session
  ("Fix all", after the author offered this option). The owner then recorded it as the D-14
  decision (PRODUCT_OWNER_DECISIONS §3, 2026-12-03), stating that they act as security owner.
  - `security/install_runtime_libs.sh` re-declares Python's apk virtual package `.python-rundeps`
    without `so:libsqlite3.so.0`, so apk purges `sqlite-libs` and the package database stays
    accurate for the SBOM and the scanner. It deletes `_sqlite3*.so` and the stdlib `sqlite3`
    package, then asserts that none of them remain.
  - `security/build_backports.sh` (the local SQLite backport) is deleted.
  - The image is PostgreSQL-only. Without `CYBERFORGE_DATABASE_URL` it refuses to start with a
    clear reason. The Helm chart requires `databaseSecret`; its SQLite PVC mode is removed.
    `scripts/run.sh` requires `CYBERFORGE_DATABASE_SECRET`.
  - Source installs keep SQLite for development and tests. `store.py` imports it lazily;
    `migrate.py` (SQLite → PostgreSQL) runs from a source install.
  - The service-continuity "database" training fixture is an in-memory round trip.
- **Gate.** Unchanged: `severity-cutoff: high`, `only-fixed: false`, `fail-build: true`. No ignore
  rule, VEX, allowlist or exception was added.
- **Evidence.** [VERIFICATION_EVIDENCE](VERIFICATION_EVIDENCE.md) §4a. Pull request run
  47207728139 and push run 47207717962: every job succeeds. Image
  `sha256:d5744925…` is the same ID in the build, runtime smoke, image evidence, scanner read and
  scan summary; no High or Critical match.
- **Tests.** `tests/test_sqlite_optional.py` (6 tests) runs the application with `sqlite3` made
  unimportable. `scripts/verify_image.sh` checks that `import sqlite3` fails in the image, that the
  image refuses to start without a database URL, and runs the HTTP smoke test against a disposable
  PostgreSQL.
- **Product impact.** Operators who ran the image with SQLite on a volume must migrate to
  PostgreSQL with `python -m cyberforge.migrate` from a source install before upgrading.
- **Remaining limitations.**
  - Grype reports 23 matches below High (Medium or lower) in this image. They are not blocking under
    the unchanged threshold and were not triaged here; the scan artifact could not be downloaded
    from the authoring environment.
  - The OrbStack path (`scripts/run.sh`) now needs a PostgreSQL Secret and was not run locally.
- **Independent verification required.**
  - A reviewer checks the `image-evidence` and `container-scan` artifacts of run 47207728139
    against the same image ID.

### Original remediation entry (status BLOCKED, kept as history)

- **Root cause.** The Grype version match on `sqlite-libs 3.54.1-r100` blocks the gate. The
  affected code is in the SQLite CLI recovery extension. No released fix exists, and the earlier
  record lacked artifact-level evidence.
- **Revised decision.** No change to the gate, the threshold or exceptions.
  - Evidence is collected per image ID.
  - The image is not published.
  - The disposition belongs to the security owner (D-14, BLOCKED).
- **Changed files.** `.github/workflows/ci.yml` (image evidence step and artifact, image ID in the
  summary, p31 tests in the PostgreSQL step); `scripts/image_evidence.sh`;
  `docs/security-backports.md`; `IMPLEMENTATION_ROADMAP.md` (risk row).
- **ADRs.** None (ADR-0011 and ADR-0013 security baseline unchanged).
- **Requirements and ACs.** NFR-05, Track O. No new AC.
- **Diagnostic evidence.** See [VERIFICATION_EVIDENCE](VERIFICATION_EVIDENCE.md) §4. Main CI:
  - build, smoke test and SBOM pass on image `sha256:f03ab881…`
  - the scan reports the single High finding, unchanged
- **Diagnostic evidence (vendor binaries).**
  - The CLI contains all four recovery markers.
  - `libsqlite3.so.3.54.1` contains none.
  - The r100 library is linked from the amalgamation only.
  - The branch CI records the same marker scan inside the scanned image.
- **Why no backport.** A backport into the library would patch code that is not compiled in, and
  the version match would remain.
- **Remaining limitations.**
  - sqlite.org and the scan artifacts were not reachable from the authoring environment.
  - The upstream check-in was not inspected.
- **Blocker.** The security owner's decision among: wait for upstream, remove SQLite from the
  production image, or a scoped and expiring VEX. Or an upstream fixed release.
- **Implementation impact.** If SQLite is removed from the production image, `store.py` and
  `api.py` import paths change (Increment 0 task).
- **Independent verification required.** The security owner reviews the digest-bound evidence, then
  build, runtime and scan are repeated on one digest after any change.

## GOV-01 · Two feature decisions are marked approved outside the owner record

- **Root cause.** Status text was duplicated across documents without a single source, and two
  copies said "approved".
- **Revised decision.**
  - The "approved" claims for D-04 and D-06 are removed.
  - D-01 – D-14 are reclassified as PROPOSED, CONDITIONAL, BLOCKED or REQUIRES EXPERIMENTAL
    EVIDENCE.
  - APPROVED is reserved for rows recorded by the owner in PRODUCT_OWNER_DECISIONS §3, which stays
    empty.
  - The architecture checker now fails if any document shows a decision as approved without that
    record.
- **Changed files.**
  - `docs/product/FEATURE_DECISIONS.md`
  - `docs/architecture/adr/README.md`
  - `docs/reviews/PRODUCT_OWNER_DECISIONS.md`
  - `scripts/check_architecture_docs.py` (rule 11)
  - `tests/test_architecture_docs.py` (two mutation tests)
- **ADRs.** None changed (ADR-0012 and ADR-0013 stay Proposed).
- **Requirements and ACs.** No change.
- **Diagnostic evidence.** Checker mutation tests: reintroducing "D-06 (approved)", or an APPROVED
  classification for D-08, is detected.
- **Remaining limitations.** At submission every decision was undecided, D-01 was BLOCKED and D-14
  was BLOCKED. **Update 2026-12-03:** the repository owner's answers are recorded in
  PRODUCT_OWNER_DECISIONS §3. D-01 (alternative (a)), D-02, D-06, D-07, D-08, D-11 and D-14 are
  APPROVED; D-03, D-04, D-05, D-10, D-12 and D-13 are CONDITIONAL on their evidence; D-09 still
  requires spikes. The author wrote the records down from the owner's answers and decided none.
  Checker rule 10 now accepts a non-BLOCKED D-01 only with an owner record for it.
- **Implementation impact.** Increment 0 removals (D-02) may proceed once Project Phase 4 is
  authorized; conditional decisions take effect with their evidence.
- **Independent verification required.** Check that every displayed status resolves to the record.
