# ADR-0004: Adopt Batfish for configuration-derived network analysis

**Status:** Accepted (2026-12-02), conditional on the Phase 2 spike (D-09) · **Date:** 2026-12-02

## Context
UC-02/03/04 require routing, ACL/firewall, NAT and reachability computed from real vendor configurations, plus differential analysis between baseline and candidate. CyberForge has no network model (audit A2). Building multi-vendor config parsers and a data-plane model is a multi-year effort.

## Decision
Use **Batfish** (Apache 2.0) as the F2 engine through a thin adapter (`engines/network`) that:
- builds snapshots from redacted configs plus a layer-1 topology,
- enforces a parse-coverage gate (unrecognized relevant stanzas → `UNKNOWN`),
- runs a fixed set of questions (reachability, differential reachability, filter search, session status, routes, undefined references, failure forks),
- normalizes answers into CyberForge result types so no Batfish types leak.

Batfish is pinned by image digest per release and deployed as an internal-only service.

## Alternatives
Proprietary parsers and simulator (rejected: cost, accuracy risk); containerlab-only emulation (rejected as the primary engine: licensing, resources, slow, and it cannot run differential queries over header space); commercial verification platforms (Forward, IP Fabric: licensing and integration constraints for a self-hosted product); ns-3/OMNeT++ (different question: packet-level performance).

## Risks
- **Maintenance cadence** after the 2022 acquisition of Intentionet by AWS must be verified in the spike (D-09).
- Vendor coverage varies; App-ID and similar features are unsupported.
- JVM memory footprint (GBs). No authentication on the service.

## Consequences
+ Credible F2 quickly; differential analysis built in. + Batfish's published production use for pre-change validation supports the approach. − Dependency on an external project; mitigated by the adapter boundary and pinning. − Operational component to size and isolate.
