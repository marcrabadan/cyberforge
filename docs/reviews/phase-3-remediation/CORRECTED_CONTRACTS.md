# Corrected contracts (Project Phase 3.1)

This is an index. The normative text lives in the specifications listed in the second column and is
not repeated here. The third column gives each contract in one line so that a reviewer can derive
expected outcomes without reading the models first.

Verification state:
- **MODEL-VERIFIED** means the contract was executed on a diagnostic reference model against
  hand-written or externally computed oracles (`diagnostics/phase3_1/`, `tests/test_p31_*.py`).
- **PROPOSED** means the contract is specified only.

No contract is verified on product code. Product verification is the Project Phase 4 experiment
named in the last column.

| # | Contract | Normative location | One-line statement | State | Product verification |
|---|---|---|---|---|---|
| C1 | Total verdict function | SIMULATION_FIDELITY §5.2 | First match wins: ERROR › gating FAIL with witness › cancelled › gating NOT_EVALUATED, missing, partial or conflicting › gating UNKNOWN › nothing gating evaluated › PASS | MODEL-VERIFIED (T01 – T22, permutations) | E07 |
| C2 | Single terminal seal | SIMULATION_FIDELITY §5.2.3, SIMULATION_ENGINE §11 | One compare-and-set from RUNNING, in the transaction that computes the aggregate; every surface projects it | MODEL-VERIFIED (SQLite, PostgreSQL 16, 25 races) | E07, E11 |
| C3 | Approval binding | CHANGE_VALIDATION §1.2 | Approval binds to the sealed record's tuple; any change makes it stale | PROPOSED | E02, E07 |
| C4 | Generation fencing of every published effect | TARGET_ARCHITECTURE §6.2 | Each visible write requires the caller's attempt, a claimed job and a running run, under row locks; logical identity makes replays idempotent; outbox for external effects | MODEL-VERIFIED (SQLite, PostgreSQL 16) | E11 |
| C5 | Conservative flow universe | CHANGE_VALIDATION §4.2 | All declared required and prohibited flows, in baseline and candidate, with direction and quantifier; no pruning without a superset proof, and none accepted in Project Phase 4 | MODEL-VERIFIED (N1 – N4) | E04, E07 |
| C6 | Effective-state binding | SIMULATION_ENGINE §5.2, SIMULATION_FIDELITY §5.2.2 | Result identity = (question, sha256{manifest, overlay, assumptions}, engine generation); caches keyed by workspace plus that identity | MODEL-VERIFIED | E03, E06 |
| C7 | Fact ownership and ordering | SIMULATION_ENGINE §5.2 | One writer per fact kind; same-instant events form one tick ordered by (time, priority, kind, target) | MODEL-VERIFIED | E03 |
| C8 | Epoch barrier and stale rejection | SIMULATION_ENGINE §5.2 | Missing answers at the deadline are NOT_EVALUATED for the interval; late or mismatched answers are rejected | MODEL-VERIFIED | E03, E07 |
| C9 | Replay equivalence | SIMULATION_ENGINE §5.2 | Cold, warm-cache, checkpoint/resume and permuted-input runs give an identical canonical log; resume refused on engine or manifest mismatch | MODEL-VERIFIED | E03 |
| C10 | Asset identity | INFRASTRUCTURE_DOMAIN_MODEL §3.0 | Logical asset, source identity, display name (interval) and physical incarnation are distinct; replacement is explicit with a complete port map | MODEL-VERIFIED | E01 |
| C11 | Authority versus completeness | CHANGE_VALIDATION §3 | Deletion is proposed only from a complete scoped collection by an authoritative source, or an explicit tombstone; partial gives `unobserved`; imports never delete | MODEL-VERIFIED (I1 – I6) | E01 |
| C12 | Software state | INFRASTRUCTURE_DOMAIN_MODEL §3.2.1 | Installed, boot target, active, health and rollback are separate; exposure uses active; no observation after reboot gives UNKNOWN | MODEL-VERIFIED (H1 – H4) | Kernel workflow trace |
| C13 | Workspace-scoped authorization | SECURITY_AND_ISOLATION §3.1 | (principal, workspace, action) checked at API, claim, publication and access; jobs bind workspace and actor; caches and storage workspace-keyed | MODEL-VERIFIED (31-op matrix) | E09 |
| C14 | Workspace-scoped storage; GC disabled | TARGET_ARCHITECTURE §6.1, §6.4 | No cross-workspace binding; collector report-only; gated sweep re-checks inside its transaction | MODEL-VERIFIED | E02 |
| C15 | Canonical redaction token | SECURITY_AND_ISOLATION §4.1 | `<<redacted:v1:{kind}:k{epoch}:{tag}>>`, tag = unpadded base32 of HMAC-SHA256[0:16] over `cf-redact-v1‖0‖kind‖0‖secret`; strict parser | MODEL-VERIFIED (OpenSSL vectors, two implementations) | E10 |
| C16 | Truthful deletion | SECURITY_AND_ISOLATION §4.3 | Report DELETED_FROM_LIVE_SYSTEM with backup expiry; cryptographic erasure only with KMS custody outside backups; deletion ledger applied on restore | PROPOSED | Restore drill (AC-O.15) |
| C17 | Audit anchor | SECURITY_AND_ISOLATION §5.1 | Checkpoints MAC'd outside the writer and backup boundary; verification reports VERIFIED, TRUNCATED, FORKED, INVALID_CHECKPOINT or UNANCHORED | MODEL-VERIFIED (logic only; custody not built) | AC-O.16 |
| C18 | Migration write preservation | MIGRATION_STRATEGY §3.1, §7 | Fenced cutover on source generation; reverse journal; rollback never deletes the workspace; gate closed | PROPOSED | AC-O.17 (Project Phase 5) |
| C19 | Decision status source of truth | adr/README decision register, PRODUCT_OWNER_DECISIONS §3 | APPROVED only from an owner record; checker rule 11 enforces it | MODEL-VERIFIED (checker mutation tests) | Reviewer audit |

## Brief contracts 1 – 13 → fixtures

The thirteen contracts listed in the Project Phase 3.1 brief map to fixtures as follows. The full
table, including oracle sources, is in [`diagnostics/phase3_1/README.md`](../../../diagnostics/phase3_1/README.md).

| Brief # | Contract | Rows above |
|---|---|---|
| 1 | Cancellation cannot produce two terminal verdicts | C1, C2 |
| 2 | Missing gating results cannot produce PASS | C1 |
| 3 | A transit-only change includes all relevant required flows | C5 |
| 4 | A simulated link failure invalidates outdated connectivity results | C6, C8 |
| 5 | A late worker result cannot overwrite a newer authoritative result | C4, C8 |
| 6 | Replay produces equivalent causal results | C9 |
| 7 | A partial import cannot automatically delete infrastructure | C11 |
| 8 | Identical device names from different sources remain distinguishable | C10 |
| 9 | Hardware replacement preserves logical and historical identity | C10 |
| 10 | Installed kernel versions are distinguished from active kernel versions | C12 |
| 11 | Unauthorized workspace operations cannot disclose or publish foreign results | C13 |
| 12 | Concurrent storage operations cannot invalidate pinned artifacts | C14 |
| 13 | Redaction implementations produce consistent canonical tokens | C15 |

## What the models are not

The models are about 1,100 lines of Python, written to falsify the contracts. They are not the
product implementation, not the Project Phase 4 proof of concept and not a simulator. They do not
model:
- Batfish semantics
- PostgreSQL row-level security with real roles
- object-store consistency
- KMS behaviour
- asynchronous engines (beyond a barrier and deadline)
- vendor syntax
