# ADR-0015: In-house Layer 2 engine (broadcast domains in the MVP, steady-state STP post-MVP)

**Status:** Proposed · **Date:** 2026-12-02 · **Owner:** Architecture + Network engineering · **Depends on:** spike S3

## Context
VLAN configuration, L2 reachability, spanning tree and loop detection are needed for switch and VLAN migrations (UC-03) and are part of the product vision. Batfish uses VLAN configuration with an L1 topology for L3 adjacency, but it does not answer STP, loop or broadcast-domain questions.

## Problem statement
How can L2 behaviour be analysed credibly for steady-state questions without a packet-level L2 simulator?

## Decision
A deterministic in-house engine behind the contract:
- **Increment 2:** per-VLAN broadcast domains over L1 links and LAGs, plus trunk, native-VLAN, SVI and domain-split checks. Learning is assumed (`A-L2-LEARNED`).
- **Increment 5:** steady-state STP (802.1D, RSTP, MSTP, PVST+) from configured priorities and costs, plus loop detection with STP-failure variants.

The engine is calibrated against Linux bridge and mstpd in the lab harness. Convergence timing, MAC learning and storms are not computed.

## Alternatives considered
Batfish only (no STP or loop answers); F4 only (too heavy for routine validation); a packet-level L2 simulator (unneeded for steady-state questions).

## Technical justification
Root election and port-role computation are well-defined deterministic algorithms, and broadcast-domain computation is graph reachability. Both are cheap and testable against real implementations.

## Consequences
+ VLAN migration in the MVP; STP and loops on a credible path.
− In-house code; per-vendor L2 config extraction (depends on spike S3).

## Dependencies
Spike S3, ADR-0007 (calibration harness), ADR-0014.

## Risks
Vendor STP deviations (PVST+ details, pathcost defaults) can make results wrong where calibration is impossible without licensed images.

## Limitations
No convergence timing, TCN dynamics, MAC table limits or storm magnitude.

## Verification criteria
AC-2.16, AC-3.4, AC-5.1 – AC-5.3.

## Reconsideration triggers
Spike S3 showing L2 structures unavailable (fallback: profile-specific extractors); customer demand for transient L2 behaviour.
