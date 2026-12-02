# ADR-0005: In-house deterministic discrete-event kernel, delivered in Increment 1

**Status:** Proposed · **Date:** 2026-12-02 · **Revised:** corrective review (moved to Increment 1), Project Phase 2 finalization (cancellation, replay) · **Owner:** Architecture

## Context
Infrastructure simulation is a fundamental product capability. Custom scenarios, HA failover, maintenance, firmware failure, DR, adversary progression, incident response and training all need state over simulated time.

## Problem statement
Which time-based simulation runtime gives determinism, serializable checkpoints (branching and rollback), causal logging, cooperative cancellation and coordination of other engines, at small cost?

## Decision
A small in-house kernel: integer-ms clock; queue ordered by `(time, priority, sequence)`; plain-data state; pure, versioned handlers; seeded PCG64 in state; checkpoints at event boundaries; cooperative cancellation at event boundaries; replay from pinned inputs (refused if a pinned engine version is unavailable). It is delivered in Increment 1 with the Simulation Workbench. Other engines are invoked through the engine contract on state changes, using precomputed variants where possible. Wall-clock co-simulation with F4 labs is **not** designed.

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

## Verification criteria
AC-1.18 – AC-1.20, AC-1.36, AC-1.40.

## Reconsideration triggers
A requirement for real-time co-simulation with labs; measured performance below needs at the declared envelope; a maintained library emerging that supports serializable process state.
