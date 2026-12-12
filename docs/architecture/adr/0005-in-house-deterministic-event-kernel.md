# ADR-0005: In-house deterministic discrete-event kernel, delivered in Increment 1

**Status:** Proposed · **Date:** 2026-12-02 · **Revised:** corrective review (moved to Increment 1), Project Phase 2 finalization (cancellation, replay), Project Phase 3.1 (SIM-01) · **Owner:** Architecture

## Context
Infrastructure simulation is a fundamental product capability. Custom scenarios, HA failover, maintenance, firmware failure, DR, adversary progression, incident response and training all need state over simulated time.

## Problem statement
Which time-based simulation runtime gives determinism, serializable checkpoints (branching and rollback), causal logging, cooperative cancellation and coordination of other engines, at small cost?

## Decision
A small in-house kernel: integer-ms clock; queue ordered by `(time, priority, sequence)`; plain-data state; pure, versioned handlers; seeded PCG64 in state; checkpoints at event boundaries; cooperative cancellation at event boundaries; replay from pinned inputs (refused if a pinned engine version is unavailable). It is delivered in Increment 1 with the Simulation Workbench. Other engines are invoked through the engine contract on state changes, using precomputed variants where possible. Wall-clock co-simulation with F4 labs is **not** designed.

**Project Phase 3.1 revision.** The kernel owns `link_state` and `node_state`; each other fact has one owning engine. Every engine request and result carries the effective-state digest; same-instant events are applied as one tick in content-key order; an epoch barrier turns missing answers into `NOT_EVALUATED`; stale and late answers are rejected; replay, warm-cache, checkpoint/resume and permuted-input runs produce the same canonical log (SIMULATION_ENGINE §5.2).

## Alternatives considered
SimPy (MIT): mature, but processes are Python generators and cannot be serialized, so no checkpoint or branch without replay. salabim, ns-3, OMNeT++: process- or packet-oriented, heavier, with the same serialization or scope problems. Workflow engines (Temporal.io): real-time orchestration, not simulation.

## Technical justification
Serializable state is the deciding requirement: rollback and "what if" branching in the Workbench and in training depend on it. The kernel's core is small enough to verify with analytic timelines and property tests.

## Consequences
+ Simulation exists from the first release; full control of determinism and snapshots.
− A core component owned in-house.

## Dependencies
ADR-0014 (engine invocation), ADR-0002 (pinned manifests), ADR-0003 (run states and verdicts).

## Risks
Subtle ordering bugs (mitigated by sequence tie-breaking and determinism tests); performance at million-event scale (bounded by run budgets).

## Limitations
All durations are declared assumptions. No live coupling to real-time emulation.

Project Phase 3.1: Project Phase 4 runs the kernel synchronously in one worker; asynchronous engine answers are modelled by the barrier and deadline only.

## Verification criteria
AC-1.18 – AC-1.20, AC-1.36, AC-1.40.

Project Phase 3.1: AC-1.48, AC-1.49; fixture `tests/fixtures/phase3_1/simulation_timelines.json`.

## Spike results (Project Phase 4, 2026-12-11)

Spike K1 met every go hypothesis on the product kernel: 83,006 – 85,927 events/s, a deterministic
log over 1M events in 3 runs, a 1.4 s checkpoint round trip at 100k events, and an incremental
F1 re-solve with p95 0.04 ms and 0 mismatches against a full solve (16,500 requirements, not the
specified 20,000). Evidence: [results record](../../reviews/phase-4/PHASE_4_RESULTS.md),
[k1.json](../../reviews/phase-4/artifacts/k1.json). Independent review pending; the status stays
Proposed.

## Reconsideration triggers
A requirement for real-time co-simulation with labs; measured performance below needs at the declared envelope; a maintained library emerging that supports serializable process state.
