# ADR-0003: Multi-fidelity engines and mandatory result envelope

**Status:** Accepted (2026-12-02) · **Date:** 2026-12-02

## Context
The audit's main product finding: results were credible for their actual question (logical dependency), but the UI, reports and positioning implied more (network, timing, recovery). Mixed-revision rendering (A12) and a mixed-unit score (A13) made it worse.

## Decision
- Engines are organized by fidelity level F0–F5 (SIMULATION_FIDELITY). Each check declares its level.
- Every analytical response is wrapped in a **result envelope** with revisions, engine versions, fidelity per check, assumptions, unknowns, coverage and not-evaluated behaviors.
- Verdicts are four-valued (`PASS/FAIL/UNKNOWN/NOT_EVALUATED`). Uninterpretable input yields `UNKNOWN`; a missing model yields `NOT_EVALUATED`; neither ever yields `PASS`.
- UI renders only from the envelope's revisions.

## Alternatives
- *Single high-fidelity engine:* not achievable credibly and too costly (see NETWORK_SIMULATION §2).
- *Disclaimers in documentation only:* proven insufficient by the audit.

## Consequences
+ Results are safe to use in approvals within stated limits. + Engines can be added independently. − More verbose API and UI. − Product messaging must accept visible `UNKNOWN`s.
