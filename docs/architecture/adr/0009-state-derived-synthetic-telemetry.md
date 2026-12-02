# ADR-0009: State-derived synthetic security telemetry in OCSF

**Status:** Proposed · **Date:** 2026-12-02 · **Owner:** Architecture + Security

## Context
Incident exercises insert authored events regardless of topology, which produced a contradiction (audit A14), and their metrics are fixed increments (A15). UC-07, incident response and training need telemetry that is faithful to the modelled estate.

## Problem statement
How can security events be generated so that they never contradict the simulated state, and remain useful for investigation and detection testing?

## Decision
Events are generated only by the security engine, from simulation state: an adversary step's computed success (reachability, credentials, controls), together with a telemetry-source capability on the observing entity. The schema is OCSF (pinned version), and every event carries simulation labels and a causal link. Background noise comes from host roles with a seeded RNG. Authored text may prompt users but never asserts facts.

## Alternatives considered
ECS (viable; offered as an optional export mapping); replaying real datasets (licensing and privacy problems, and not tied to the customer topology); authored timelines (contradictions, audit A14).

## Technical justification
Deriving events from state makes contradictions impossible by construction, and makes detection-coverage results meaningful at the level of rule logic.

## Consequences
+ Investigation and detection exercises are faithful to topology and controls.
− Generators per telemetry source type are real work.

## Dependencies
ADR-0005 (kernel), ADR-0008 (reachability), ADR-0014 (engine contract).

## Risks
Users may over-interpret synthetic detection results as production efficacy (mitigated by labelling and SIMULATION_FIDELITY §8).

## Limitations
Realism is limited to schema and causality. No real malware or EDR behaviour.

## Verification criteria
AC-6.1 – AC-6.9.

## Reconsideration triggers
Customer demand for a different schema; OCSF version changes that break compatibility.
