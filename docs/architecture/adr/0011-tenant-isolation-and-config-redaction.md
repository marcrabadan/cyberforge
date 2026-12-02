# ADR-0011: Database-enforced tenancy and configuration redaction

**Status:** Accepted (2026-12-02) · **Date:** 2026-12-02

## Context
Tenancy is enforced only in application code (audit A23). The current IaC importer deliberately discards raw content, but F2 analysis requires device configurations, which contain secrets and sensitive topology.

## Decision
- PostgreSQL **row-level security** on every tenant table, separate migrator/runtime/worker roles, and tenant set per transaction. A cross-tenant test matrix is a release gate.
- **Redaction before persistence** with vendor-profile patterns plus entropy detection. Tokens are equality-preserving and parse-compatible. Original secrets are never stored.
- Per-workspace envelope encryption of blobs.
- Batfish reachable only from workers; optional per-tenant Batfish.

## Alternatives
Database-per-tenant (stronger, but operationally heavy for self-hosted installs; possible as a deployment option later). Storing original secrets in a vault for "secret consistency" checks: rejected, because equality-preserving tokens provide the needed checks without the risk.

## Consequences
+ Defense in depth for highly sensitive data. − RLS adds query discipline and test burden. − Redaction patterns must be maintained per vendor, with canary tests (AC-2.7).
