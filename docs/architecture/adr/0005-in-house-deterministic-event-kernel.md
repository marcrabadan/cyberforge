# ADR-0005: In-house deterministic discrete-event kernel

**Status:** Accepted (2026-12-02) · **Date:** 2026-12-02

## Context
UC-02 (cutover), UC-05 (waves), UC-06 (firmware failure), UC-08 (DR) and UC-11 (overlapping changes) need state over simulated time. Requirements: determinism, serializable state for checkpoints and branching (SIMULATION_ENGINE §6), causal logging, and integration with the F1 solver at each transition. Runs involve thousands to a million events, not packet-level volumes.

## Decision
Implement a small kernel (estimated a few hundred lines): integer-ms clock; priority queue ordered by `(time, priority, sequence)`; plain-data state; pure handlers returning new events and log records; seeded PCG64 RNG in state; checkpoints at event boundaries.

## Alternatives
- *SimPy (MIT):* mature, but processes are Python generators, which cannot be serialized, so checkpoint/branch/rollback of simulation state is not possible without re-running from start. Rejected for that reason only.
- *salabim, ns-3, OMNeT++:* heavier, process-oriented or packet-level; same serialization or scope issues.
- *Workflow engines (Temporal.io etc.):* real-time orchestration, not simulation.

## Consequences
+ Full control of determinism and snapshots. + Tiny surface. − We own correctness, mitigated by analytic reference timelines and property tests (AC-4.1/4.2).
