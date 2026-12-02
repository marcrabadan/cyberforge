# ADR-0009: State-derived synthetic security telemetry in OCSF

**Status:** Accepted (2026-12-02) · **Date:** 2026-12-02

## Context
Incident exercises insert authored events at fixed revisions regardless of topology, which produced a contradiction (audit A14), and metrics are fixed increments (A15). UC-07 needs telemetry that is faithful to the modeled estate.

## Decision
- Security events are generated only by the security engine from simulation state: an adversary step's success (reachability, credentials, controls), together with the existence of a telemetry source capability on the observing entity.
- Schema: OCSF (pinned version). Every event carries simulation labels and a causal link to the step that produced it.
- Background noise is generated from host roles with a seeded RNG.
- Authored scenario text may prompt users but cannot assert facts about the simulated estate.

## Alternatives
ECS (Elastic Common Schema): viable, but OCSF is vendor-neutral and broadly adopted for security data exchange; keep an ECS export mapping as optional. Replay of real datasets: licensing and privacy issues, and not tied to the customer topology.

## Consequences
+ No contradictions by construction; detection testing becomes meaningful at the logic level. − Generators per source type are real work. − Realism is limited, and the documentation must say so.
