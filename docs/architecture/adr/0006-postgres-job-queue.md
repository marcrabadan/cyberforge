# ADR-0006: PostgreSQL-backed job queue with tenant-bound jobs; no message broker

**Status:** Proposed · **Date:** 2026-12-02 · **Revised:** Project Phase 2 finalization (F-11 job tenant binding) · **Owner:** Architecture + Platform

## Context
Imports, analysis, scenarios, reports, webhooks, GC and retention must run asynchronously with retries. The current scheduler writes every project on idle cycles (D6) and performs Kubernetes I/O inside row locks (A10). The audit found no requirement for a broker.

## Problem statement
How are background jobs queued, claimed, retried and bound to the correct tenant, without adding a stateful dependency to every self-hosted installation?

## Decision
A `jobs` table (`queue`, `state`, `run_after`, `attempts`, `lease_owner`, `lease_expires`, `idempotency_key`, immutable `tenant_id`). Workers claim with `SELECT … FOR UPDATE SKIP LOCKED` in a short transaction, execute outside transactions, and settle conditionally on the lease token. `LISTEN/NOTIFY` wakes workers, with polling as fallback. Handlers are idempotent. The worker sets the tenant context from the job row before any query. Maintenance jobs iterate tenants and set each one. Recurring work is enqueued only when its inputs have changed.

## Alternatives considered
Redis/RQ, Celery + RabbitMQ, Kafka: an extra stateful component per installation with no throughput need at target scale (tens of jobs per minute).

## Technical justification
Transactional enqueue with model writes avoids dual-write inconsistency. `SKIP LOCKED` is a well-established PostgreSQL queue pattern. Tenant binding at the job row closes the worker-side leakage path.

## Consequences
+ One stateful dependency; transactional enqueue.
− Queue load on the primary DB; SQLite developer mode needs a simplified in-process runner.

## Dependencies
ADR-0011 (RLS), ADR-0001 (worker role).

## Risks
Queue table bloat (mitigated by retention and indices); lease-expiry tuning; long jobs holding leases (mitigated by heartbeats).

## Limitations
Not suitable beyond roughly 100 jobs/s sustained (estimate, unmeasured).

## Verification criteria
AC-1.9, AC-1.34, AC-O.11.

## Reconsideration triggers
Measured sustained throughput near the limit; a need for cross-installation event streaming.
