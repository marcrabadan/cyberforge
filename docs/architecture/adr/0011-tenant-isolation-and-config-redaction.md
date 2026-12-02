# ADR-0011: Database-enforced tenancy, keyed configuration redaction and shared-resource isolation

**Status:** Proposed · **Date:** 2026-12-02 · **Revised:** corrective review (Codex CX-3), Project Phase 2 finalization (F-01 – F-03, F-11 – F-15) · **Owner:** Security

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

## Verification criteria
AC-1.31, AC-1.32, AC-2.7, AC-2.8, AC-2.11 – AC-2.15, AC-2.22 – AC-2.24, AC-O.1, AC-O.2, AC-O.11 – AC-O.13.

## Reconsideration triggers
A customer requiring database-per-tenant; a KMS unavailable in a target deployment; any confirmed cross-tenant finding.
