# ADR-0001: Modular monolith with API and worker roles

**Status:** Accepted (2026-12-02) · **Date:** 2026-12-02

## Context
CyberForge is ~4,200 lines of Python in one FastAPI application. The audit found no workload that justifies separate services (ARCHITECTURE_ASSESSMENT: "Route count alone does not justify splitting deployments"). The target adds long-running analysis (Batfish, temporal runs) that must not block API requests or run inside database transactions (audit A10).

## Decision
- One codebase and one image with two roles: `serve` (API) and `worker` (jobs). Package boundaries per bounded context (`model`, `ingest`, `changes`, `engines/*`, `vuln`, `validation`, `scenarios`, `jobs`, `reports`, `platform`, `api`), enforced by an import-linter contract.
- External engines run as separate containers only when they are separate products (Batfish; later the containerlab runner).

## Alternatives
- *Microservices per domain:* rejected. It adds network contracts, distributed transactions and operational load with no scaling evidence.
- *Single process with background threads:* rejected. Crashes and long jobs would affect API latency, and there would be no independent scaling.

## Consequences
+ Simple deployment, shared types, one test suite. + Workers scale independently. − Module discipline must be enforced in CI. − One language runtime (Python) for engines, acceptable because heavy network computation is delegated to Batfish.
