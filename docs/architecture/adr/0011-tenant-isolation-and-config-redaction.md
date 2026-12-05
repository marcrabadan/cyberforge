# ADR-0011: Database-enforced tenancy, keyed configuration redaction and shared-resource isolation

**Status:** Proposed · **Date:** 2026-12-02 · **Revised:** corrective review (Codex CX-3), Project Phase 2 finalization (F-01 – F-03, F-11 – F-15), Project Phase 3.1 (SEC-01, SEC-02, SEC-03, SEC-04) · **Owner:** Security

## Context
Tenancy is application-enforced only (audit A23). F2 requires device configurations, which contain secrets. The first draft's SHA-256-prefix tokens allowed dictionary attacks (CX-3). Project Phase 2 finalization found cross-tenant channels in shared storage, caches, Batfish, jobs, logs and exports.

## Problem statement
How are tenants isolated across every shared component, and how are secrets removed from configurations while equality checks stay possible, without creating an offline oracle?

## Decision
1. PostgreSQL RLS on every tenant table; separate migrator, runtime and worker roles; no `BYPASSRLS` runtime role; tenant set per transaction, and per job from the immutable job tenant.
2. Tenant-scoped content addressing and caches (TARGET_ARCHITECTURE §6.1, §6.3); per-tenant Batfish snapshots with no reuse.
3. Redaction tokens: `HMAC-SHA256(K_redact[workspace, epoch], "cf-redact-v1"‖0x00‖kind‖0x00‖secret)`, truncated to 128 bits. Keys are wrapped by a dedicated redaction KEK (KMS/HSM, or a file KEK mounted only into ingest workers), never available to the API, Batfish or the lab tier. Unwraps are audited; rotation is by epoch (cross-epoch equality → `UNKNOWN`); keys are destroyed on workspace deletion.
4. Logs, traces and metrics carry identifiers only; exports use short-lived tenant-bound links; a per-tenant audit hash chain.
5. Upload and engine resource limits for untrusted inputs.

**Project Phase 3.1 revision.** (1) Authorization is workspace-scoped across API, queue, worker, cache, storage, artifacts and exports, with revocation re-checked at claim, publication and download (SEC-01, SECURITY_AND_ISOLATION §3.1). (2) Redaction tokens use the canonical `cf-redact-v1` format: a 128-bit tag from the first 16 bytes of the HMAC, unpadded base32, versioned, no secret normalization, with external test vectors (SEC-04, §4.1). (3) Deletion is reported as `DELETED_FROM_LIVE_SYSTEM` with backup expiry; irreversible erasure is claimed only when key custody is outside the database backups (SEC-02, §4.3). (4) Audit chains are verified against checkpoints MAC'd with an anchor key outside the writer and backup boundary (SEC-03, §5.1).

## Alternatives considered
Plain hash tokens (dictionary attack); random tokens (lose equality checks); a vault of original secrets (larger blast radius); a global HMAC key (cross-tenant linkability); a database per tenant (stronger, but operationally heavy for self-hosted installs; possible later as a deployment option).

## Technical justification
Defence in depth: the database enforces isolation even if application code errs; keyed tokens remove the offline oracle; key custody limits exposure to one role.

## Consequences
+ No known cross-tenant channel in the specification; redacted data alone is not attackable.
− KMS integration and key operations; equality only within a workspace and epoch; RLS query discipline.

## Dependencies
D-12 (key custody), ADR-0002, ADR-0006, Track O-1/O-2.

## Risks
Residual: compromise of the ingest worker while it holds a key; misconfigured RLS policies (mitigated by the cross-tenant matrix AC-O.1).

## Limitations
Equality checks cannot span epochs; dedup savings are per tenant only.

Project Phase 3.1: The audit anchor bounds undetected loss to the checkpoint interval; it does not eliminate it. `CRYPTOGRAPHICALLY_ERASED` is unavailable in the air-gapped file-KEK profile.

## Verification criteria
AC-1.31, AC-1.32, AC-2.7, AC-2.8, AC-2.11 – AC-2.15, AC-2.22 – AC-2.24, AC-O.1, AC-O.2, AC-O.11 – AC-O.13.

Project Phase 3.1: AC-2.29, AC-O.14, AC-O.15, AC-O.16.

## Reconsideration triggers
A customer requiring database-per-tenant; a KMS unavailable in a target deployment; any confirmed cross-tenant finding.
