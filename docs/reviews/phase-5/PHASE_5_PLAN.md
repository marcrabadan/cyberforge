# Project Phase 5: production implementation plan

**Date:** 2026-12-12 · **Status:** proposed by the executor; scope and sequence need the owner's agreement.

## What Project Phase 5 is

The repository defines Project Phase 5 as the start of production implementation, "where the repository's
Increments 0–8 and Track O sequence work" ([ROADMAP_REVIEW](../phase-3/ROADMAP_REVIEW.md)). There is no
separate Project Phase 5 specification with its own exit gate. The work and its acceptance criteria are those of the
[implementation roadmap](../../roadmap/IMPLEMENTATION_ROADMAP.md) and
[ACCEPTANCE_CRITERIA](../../testing/ACCEPTANCE_CRITERIA.md). The roadmap estimates about 90 weeks of increment
work for a team of 3–4 engineers, 40 of them for the MVP (Increments 0–3). These are planning estimates, not
commitments.

## Sequence and what each step waits for

| Step | Content | Can start | Waits for |
|---|---|---|---|
| Increment 0 | Trust baseline: AC-0.1 – AC-0.8 | **Now** (D-02 approved) | – |
| Increment 0, release N+1 | 410 for retired routes, code deletion, controller and Helm removal | After release N ships | A release of the deprecation build (MIGRATION_STRATEGY §5) |
| Increment 1 | Unified model, change core, simulation core, Workbench (AC-1.1 – AC-1.54) | After Increment 0 | D-04 (TypeScript SPA) becomes effective only after E08, whose two human role trials are still open; D-13 after AC-1.54 |
| Track O-1, O-2 | RLS, keyed redaction, key custody | In parallel with Increment 1 | D-12 rights definition (AC-O.15) |
| Increment 2 | Network F2 (Batfish) and L2 domains | After Increment 1 | **D-09** (accept Batfish) and **D-03** (vendor set) for the Batfish tasks; O-1 and O-2 before any customer configuration |
| Increment 3 | Coupling, fleet, multi-change; MVP end | After Increment 2 | Track O gates O-1 – O-4 for the MVP release review |
| Increments 4 – 8 | Resilience, L2 control plane, cyber defence, training, emulation | After their dependencies | Per increment (roadmap) |

The open Project Phase 4 items (E08 human trials, independent acceptance review, D-09, D-03) do not block
Increment 0. E08 affects the Increment 1 UI decision (D-04). D-09 and D-03 block the Batfish-dependent tasks of
Increment 2.

## Delivered so far

- Increment 0, release N: [INCREMENT_0_RESULTS](INCREMENT_0_RESULTS.md) (merged, PR 14).
- Increment 1, in slices: [INCREMENT_1_RESULTS](INCREMENT_1_RESULTS.md).

## Increment 1 slices

1. Versioned model store: manifests, change sets, no-op rule, CAS heads, immutable revisions, workspace RLS.
2. F1 engine v2 (k-of-n, three-valued), engine contract and registry, aggregation.
3. Jobs, runs, generation fencing, result envelope, engine cache.
4. Legacy project to workspace migration, with equivalence checks.
5. Temporal kernel and scenarios.
6. API v2, audit, risk acceptance and approvals.

The Workbench, change editor and report UI (AC-1.23, 1.30, 1.39, 1.42) wait for D-04, which waits for the E08 human
trials. Track O-2 (keyed redaction) runs alongside.
