# ADR-0005: In-house deterministic discrete-event kernel, delivered in Phase 1

**Status:** Proposed (revised: moved from Phase 4 to Phase 1) · **Date:** 2026-12-02

## Context
Infrastructure simulation is a fundamental product capability (MASTER_SPEC_RECONCILIATION §3–4). Custom scenarios, HA failover, maintenance, firmware failure, DR, adversary progression and training all need state over simulated time. Requirements: determinism, serializable state for checkpoints, branching and rollback; causal logging; incremental integration with the F1 solver; and a clock that coordinates other engines (it is the scenario "conductor").

## Decision
Implement a small kernel: integer-ms clock; priority queue ordered by `(time, priority, sequence)`; plain-data state; pure, versioned handlers returning new events and log records; seeded PCG64 RNG held in state; checkpoints at event boundaries. It is delivered in **Phase 1** with the Simulation Workbench and the custom-scenario DSL. Other engines (F2 network, L2, services, capacity) are invoked through the engine contract (ADR-0014) when a transition affects them, using precomputed variants where possible.

**Not designed:** live co-simulation with real-time emulation. F4 observations enter F3 runs only as recorded observations or calibrated parameters, never as a wall-clock-coupled feed. Revisit only with a concrete use case.

## Alternatives
SimPy (MIT): mature, but processes are Python generators that cannot be serialized, so checkpoint, branch and rollback of simulation state are impossible without replay. salabim, ns-3, OMNeT++: process- or packet-oriented, heavier, with the same serialization or scope issues. Workflow engines (Temporal.io): real-time orchestration, not simulation.

## Consequences
+ Simulation exists from Phase 1. + Full control of determinism and snapshots. − We own the correctness of a core component; mitigated by analytic reference timelines and property tests (AC-1.18 – AC-1.20).
