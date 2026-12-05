# ADR-0006: PostgreSQL-backed job queue with tenant-bound jobs; no message broker

**Status:** Proposed · **Date:** 2026-12-02 · **Revised:** Project Phase 2 finalization (F-11 job tenant binding), Project Phase 3.1 (DATA-02, SEC-01) · **Owner:** Architecture + Platform

## Context
Imports, analysis, scenarios, reports, webhooks, GC and retention must run asynchronously with retries. The current scheduler writes every project on idle cycles (D6) and performs Kubernetes I/O inside row locks (A10). The audit found no requirement for a broker.

## Problem statement
How are background jobs queued, claimed, retried and bound to the correct tenant, without adding a stateful dependency to every self-hosted installation?

## Decision
A `jobs` table (`queue`, `state`, `run_after`, `attempts`, `lease_owner`, `lease_expires`, `idempotency_key`, immutable `tenant_id`). Workers claim with `SELECT … FOR UPDATE SKIP LOCKED` in a short transaction, execute outside transactions, and settle conditionally on the lease token. `LISTEN/NOTIFY` wakes workers, with polling as fallback. Handlers are idempotent. The worker sets the tenant context from the job row before any query. Maintenance jobs iterate tenants and set each one. Recurring work is enqueued only when its inputs have changed.

**Project Phase 3.1 revision.** Claim increments the job's attempt (the fencing generation). Every published effect (results, events, intermediate artifacts, cache writes, external engine results, outbox rows and the terminal seal) is written in one transaction that locks the job and run rows and requires the caller's attempt, a claimed job and a running run; each effect carries a logical identity, so replays are idempotent and conflicts are recorded (TARGET_ARCHITECTURE §6.2). Jobs bind `(tenant, workspace, actor, purpose, authorization epoch)`; the grant is re-checked at claim and at publication (SECURITY_AND_ISOLATION §3.1).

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

Project Phase 3.1: Fencing makes a stale write impossible to publish; it does not stop a stale worker from consuming engine time until its next fenced write.

## Verification criteria
AC-1.9, AC-1.34, AC-O.11.

Project Phase 3.1: AC-1.46, AC-O.14; SQL races in `tests/test_p31_verdict_and_fencing.py` run on PostgreSQL.

## Reconsideration triggers
Measured sustained throughput near the limit; a need for cross-installation event streaming.
