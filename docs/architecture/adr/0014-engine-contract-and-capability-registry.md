# ADR-0014: Engine contract and capability registry

**Status:** Proposed · **Date:** 2026-12-02 · **Revised:** Project Phase 2 finalization (limits, cancellation, failure mapping, anti-speculation) · **Owner:** Architecture

## Context
The architecture must support additional engines (L2, services, capacity, security, lab, external simulators) without replacing the unified model, and without leaking engine types into the domain or API.

## Problem statement
What is the minimal contract that lets engines evolve independently, compose through shared result types, and report honestly what they could not evaluate?

## Decision
`Engine` protocol with:
- `descriptor()`: version or digest, fidelity, determinism class, capability coverage, inputs, resource and isolation class, availability.
- `plan(request, ModelView)`: pure preflight.
- `execute(plan, ctx)`: normalized results and envelope fragments; `ctx` carries budgets and cooperative cancellation; partial results report exact coverage.

`ModelView` is a read-only projection of a pinned manifest. Engines never write the model, and F4/F5 observations reach the model only via change sets. A capability registry maps `(capability, question_kind)` to engines and fidelity. Execution classes are in-process, service and lab. Every engine ships conformance tests and reference cases. **Not built:** plugin RPC, a marketplace, dynamic user code, a generic rules language.

## Alternatives considered
Direct per-engine integration (first draft: every engine touches validation and API); gRPC plugin protocol for all engines (premature).

## Technical justification
Preflight via the registry makes `NOT_EVALUATED` systematic. Normalized types decouple engines. The worked example in SIMULATION_ENGINE §12 shows that a new engine needs no identity, persistence or API change.

## Consequences
+ Engines added by registration. + Honest preflight.
− Upfront contract design; normalized types need versioned evolution.

## Dependencies
ADR-0002 (ModelView over manifests), ADR-0003 (verdict mapping).

## Risks
Contract too narrow for a future engine class (mitigated by versioned contract evolution).

## Limitations
In-process engines share the worker's fault domain (resource limits per job).

## Verification criteria
AC-1.16, AC-1.21, AC-1.37, AC-1.38; per-engine conformance suites.

## Reconsideration triggers
An engine requiring process isolation that service-class adapters cannot provide; repeated breaking changes to normalized types.
