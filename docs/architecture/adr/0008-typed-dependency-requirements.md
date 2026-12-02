# ADR-0008: Typed dependency requirements (k-of-n, flow) coupling logical and network layers

**Status:** Proposed · **Date:** 2026-12-02 · **Owner:** Architecture

## Context
Current relations (`depends_on`, `runs_on`, `attached_to` propagate; `connects_to`, `hosts` do not) support any-of groups only. Quorum cannot be expressed (audit P1), and a network change cannot affect a business service because dependencies carry no traffic semantics.

## Problem statement
How should dependencies be modelled so that failures, quorums and network reachability all affect service availability, with legacy semantics preserved?

## Decision
Requirements `RunsOn(k)`, `AttachedTo`, `Requires(k)`, `FlowRequirement(proto, ports, k)` and `ContextLink`. The logical engine computes the greatest fixpoint of "up" in three-valued logic. `FlowRequirement` edges are gated by F2 `FlowVerdict`s: assumed OK (with a recorded assumption) when F2 is absent, and `UNKNOWN` when F2 is `UNKNOWN`.

## Alternatives considered
Groups (any-of) only: insufficient for quorums and pools. All dependencies as flows: too demanding for users, and placement is not a flow. Probabilistic availability: failure-rate inputs are unavailable and would give false precision.

## Technical justification
k-of-n generalizes both mandatory and any-of semantics. Three-valued evaluation propagates uncertainty instead of hiding it. The legacy mapping is exact, verified by the audit's oracle (AC-1.5).

## Consequences
+ Network and security changes produce business-service consequences.
− Users must declare flows to get coupling (mitigated by zone invariants and flow suggestions from evidence).

## Dependencies
ADR-0004/0015 (flow verdicts), ADR-0003 (three-valued propagation into verdicts).

## Risks
Incomplete flow inventories understate impact; the envelope lists `A-LOG-FLOW-UNVERIFIED` where applicable.

## Limitations
No capacity semantics in F1 (capacity engine, Increment 4); no partial degradation beyond `degraded-if-missing` criticality.

## Verification criteria
AC-1.5 – AC-1.8, AC-3.1, AC-3.2.

## Reconsideration triggers
Pilot evidence that a weighted or capacity-based requirement is commonly needed at F1.
