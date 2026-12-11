# ADR-0001: Modular monolith with API and worker roles

**Status:** Proposed · **Date:** 2026-12-02 · **Revised:** Project Phase 2 finalization, Project Phase 3.1 (simplifications for Project Phase 4) · **Owner:** Architecture

## Context
CyberForge is ~4,200 lines of Python in one FastAPI application. The audit found no workload that justifies separate services ("route count alone does not justify splitting deployments", ARCHITECTURE_ASSESSMENT). The target adds long-running engine work (Batfish questions, temporal runs, imports) that must not block requests or run inside database transactions (audit A10).

## Problem statement
How should the product be partitioned into deployable units so that long-running analysis scales independently, without taking on the cost of distributed systems a small team cannot operate?

## Decision
One codebase and one image with two roles: `serve` (API) and `worker` (jobs, per-queue concurrency). Package boundaries per bounded context (`platform`, `model`, `ingest`, `changes`, `engines/*`, `vuln`, `validation`, `scenarios`, `training`, `jobs`, `reports`, `api`), enforced by an import-linter contract in CI. Separate containers exist only for external products: Batfish, and later the lab runner.

**Project Phase 3.1 revision (simplification).** For Project Phase 4 the modular application has one worker role, PostgreSQL as the only stateful dependency, a static capability registry and no plugin loading (IMPLEMENTATION_ROADMAP, Project Phase 4 scope). This narrows, and does not change, the decision.

## Alternatives considered
- **Microservices per domain:** rejected. Network contracts, distributed transactions and operational load with no scaling evidence.
- **Single process with background threads:** rejected. Long jobs and crashes would affect API latency, and workers could not scale independently.
- **Serverless functions for engines:** rejected. Incompatible with air-gapped self-hosting and long JVM-backed jobs.

## Technical justification
Engine work is CPU/memory-bound and bursty, while API work is latency-bound. Separating them by *role* gives independent scaling with one artifact. PostgreSQL already serializes the state transitions that matter. Module boundaries give most of the maintainability benefit of services at a fraction of the cost.

## Consequences
+ One build, one test suite, shared types; independent API/worker scaling.
− Module discipline must be enforced mechanically. A defect in shared code affects both roles.

## Dependencies
ADR-0006 (job queue), ADR-0014 (engine contract).

## Risks
Module boundaries erode over time (mitigated by the import-linter gate). A single language runtime limits CPU-heavy in-process engines (mitigated: heavy L3 analysis is delegated to Batfish).

## Limitations
No independent release cadence per domain. Horizontal scaling of workers is bounded by PostgreSQL queue throughput (ADR-0006).

## Verification criteria
Import-linter contract green in CI; AC-1.9 (worker crash and retry); Track O-5 performance envelope with separate API and worker scaling.

Project Phase 4 simplifications are checked by AC-1.53 (no destructive GC) and the static registry in ADR-0014.

## Reconsideration triggers
A component needs a different language runtime or security boundary not served by a separate container; measured contention between roles that role separation cannot fix; team growth to several independently releasing teams.
