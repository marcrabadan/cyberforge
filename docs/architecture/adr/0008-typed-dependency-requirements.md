# ADR-0008: Typed dependency requirements coupling logical and network layers

**Status:** Accepted (2026-12-02) · **Date:** 2026-12-02

## Context
Current relations (`depends_on`, `runs_on`, `attached_to` propagate; `connects_to`, `hosts` do not), with any-of groups. Quorum (2-of-3) cannot be expressed (audit P1), and a network change cannot affect a business service because dependencies carry no traffic semantics (AUDIT_REVIEW §3).

## Decision
Replace relations with **requirements**: `RunsOn`, `AttachedTo`, `Requires(k)`, `FlowRequirement(proto, ports, k)` and `ContextLink`. The logical engine computes the greatest fixpoint of "up" with k-of-n, in three-valued logic. For `FlowRequirement`, each provider edge is also gated by the F2 flow verdict (`edge_ok`). If F2 is absent, the edge is assumed OK with a recorded assumption; if F2 is `UNKNOWN`, the edge is `UNKNOWN`.

## Alternatives
- *Keep groups (any-of) only:* insufficient for quorum and LB pools.
- *Model all dependencies as flows:* too demanding for users. Many dependencies (host placement) are not network flows.
- *Probabilistic availability:* inputs (failure rates) are unavailable and would give false precision.

## Consequences
+ Network and security changes produce business-service consequences (the brief's core requirement). + Legacy semantics map exactly (MIGRATION_STRATEGY §3). − Users must declare flows to get flow coupling; mitigated by zone-level invariants and suggestions from observed evidence.
