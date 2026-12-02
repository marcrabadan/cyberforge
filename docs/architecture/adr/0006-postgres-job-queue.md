# ADR-0006: PostgreSQL-backed job queue, no message broker

**Status:** Accepted (2026-12-02) · **Date:** 2026-12-02

## Context
Analysis, imports, reports, webhooks and retention must run asynchronously with retries. The current scheduler writes every project on idle cycles (D6) and runs Kubernetes I/O inside row locks (A10). The audit found no requirement for an external broker.

## Decision
A `jobs` table with `state`, `queue`, `run_after`, `attempts`, `lease_owner`, `lease_expires`, `idempotency_key`, `tenant_id`. Workers claim with `SELECT … FOR UPDATE SKIP LOCKED` in a short transaction, execute outside any transaction, and settle by lease. `LISTEN/NOTIFY` wakes workers, and polling is the fallback. Handlers are idempotent (results keyed by job ID). Recurring work is enqueued by a single leader (advisory lock), and only when inputs changed.

## Alternatives
Redis/RQ, Celery+RabbitMQ, Kafka: an extra stateful component in every self-hosted install, with no throughput need at the target scale (tens of jobs per minute). Rejected. Revisit if sustained throughput exceeds ~100 jobs/s.

## Consequences
+ Transactional enqueue together with model writes. + One stateful dependency. − Queue load on the primary DB; mitigated by job-table indices and retention. − SQLite developer mode uses a simplified in-process runner.
