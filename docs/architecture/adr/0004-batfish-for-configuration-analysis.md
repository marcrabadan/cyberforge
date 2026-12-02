# ADR-0004: Batfish as the L3 configuration-analysis engine (one engine among several)

**Status:** Proposed. **Pending the Phase 2 spike, which has NOT been performed.** · **Date:** 2026-12-02

## Context
UC-02/03/04 require routing, ACL/firewall, NAT and reachability computed from real vendor configurations, plus differential analysis between baseline and candidate. CyberForge has no network model (audit A2). Building multi-vendor configuration parsers and a data-plane model is a multi-year effort.

The corrective review requires that CyberForge not become "a change-validation interface built around Batfish". Batfish must be a replaceable engine within a broader simulation architecture.

## Decision
Use **Batfish** (Apache 2.0) as the **L3 configuration-analysis engine** (F2), integrated **only** through the engine contract (ADR-0014). The adapter:
- builds snapshots from redacted configurations and a layer-1 topology, keyed by `manifest_id`;
- enforces a parse-coverage gate (unrecognized relevant stanzas → `UNKNOWN`);
- answers a defined set of question kinds (reachability, differential reachability, filter search, session status, routes, undefined references, failure forks), exposed as registry capabilities;
- returns normalized result types only.

Batfish does **not** own: L2 broadcast domains or STP (ADR-0015), service semantics (DNS/DHCP engines), capacity (capacity engine), time (ADR-0005), or real behaviour (lab runner, ADR-0007). Each of those is a separate engine on the same model.

## Spike (go/no-go), Phase 2 tasks S1–S4, not yet performed
- S1: pinned image; reference topologies for Cisco IOS, Arista EOS, PAN-OS and FRR; ACL diff, reachability, BGP sessions and fork deactivation produce the expected results (compared with the FRR/namespace calibration harness where applicable).
- S2: measured memory and time on a 300-device synthetic topology, recorded as a baseline.
- S3: availability of the parsed L2/STP configuration structures needed by ADR-0015, per profile.
- S4: project maintenance evidence: release cadence, open critical issues and responsiveness over the preceding 12 months, recorded with links.

**Until S1–S4 have recorded results linked from this ADR, no document may describe Batfish suitability as verified.** If the spike fails, the fallback is to narrow the initial vendor set, or to evaluate an alternative L3 engine behind the same contract. Phases 0–1 do not depend on Batfish.

## Alternatives
Proprietary parsers and simulator (cost, accuracy risk); containerlab-only emulation (licensing, resources, no header-space differential queries; kept as the F4 tier); commercial verification platforms (Forward, IP Fabric: licensing and self-hosting constraints); ns-3/OMNeT++ (packet-level performance, a different question).

## Risks
Maintenance cadence after the 2022 acquisition of Intentionet by AWS (to be assessed in S4); uneven vendor coverage; no support for App-ID and similar features; JVM memory footprint; no authentication on the service.

## Consequences
+ Credible L3 F2 without building parsers. + Replaceable behind the contract. − External dependency to pin, size and isolate.
