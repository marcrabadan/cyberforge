# ADR-0004: Batfish as the L3 configuration-analysis engine (one engine among several)

**Status:** Proposed. **Conditional on spike S1–S5, which has NOT been performed.** · **Date:** 2026-12-02 · **Revised:** Project Phase 2 finalization (verified project-activity facts; spike specification) · **Owner:** Architecture + Network engineering

## Context
UC-02/03/04 require routing, ACL/firewall, NAT and reachability computed from vendor configurations, plus base-vs-candidate differential analysis. CyberForge has no network model (audit A2). The corrective review required that CyberForge not become "a frontend around Batfish".

## Problem statement
Which engine should compute steady-state L3 behaviour from multi-vendor configurations, and how is it integrated so that it stays replaceable?

## Decision
Use Batfish (Apache 2.0) as the **L3 configuration-analysis engine**, only through the engine contract (ADR-0014) and normalized result types. Snapshots are per tenant and manifest, coverage-gated (unrecognized relevant stanzas → `UNKNOWN`), with a fixed question set. Batfish does not own L2/STP (ADR-0015), services, capacity, time (ADR-0005) or real behaviour (ADR-0007).

## Alternatives considered
- Proprietary parsers and data-plane model: multi-year cost, high accuracy risk.
- Containerlab-only emulation: licences, resources, no header-space differential queries (kept as F4).
- Commercial verification platforms (Forward Networks, IP Fabric): licensing and self-hosting constraints.
- ns-3/OMNeT++: a different question (packet-level performance).

## Technical justification
Batfish implements multi-vendor parsing and header-space reachability, including differential and failure-fork analysis, without devices or licences. Verified on 2026-12-02 from primary sources:
- PyPI `pybatfish` releases 2026.8.19.3660 and 2026.9.17.3748;
- Docker Hub `batfish/allinone`: `latest` updated 2026-08-27 (digest `sha256:54cb0ed94fd9a3c1…`), release tag `2025.07.07.2423`, and daily `test-` builds (latest 2026-12-02).

The project is active. GitHub "Releases" are not its current release channel, and newer client versions have no same-named image tag, which complicates version pairing.

## Consequences
+ Credible L3 F2 without building parsers; replaceable behind the contract.
− An external JVM service to size, pin by digest, isolate and upgrade deliberately.

## Dependencies
ADR-0014, ADR-0011 (redacted configs only, tenant-scoped snapshots), the spike (TECHNICAL_FEASIBILITY_PLAN).

## Risks
Irregular release tagging and client/server version pairing; uneven vendor coverage; App-ID and similar features unsupported; memory footprint; no authentication on the service; cloud (AWS) support assumed from documentation only.

## Limitations
Steady state only (no timing); no L2/STP answers; parse coverage varies by vendor and feature.

## Verification criteria
Spike go/no-go (TECHNICAL_FEASIBILITY_PLAN §2); AC-2.1 – AC-2.6, AC-2.8, AC-2.17, AC-2.18, AC-2.22; AC-5.7 (cloud, conditional).

## Reconsideration triggers
Spike failure on any mandatory criterion; no release-tagged or digest-pinnable image for 12 months; a critical unpatched security issue in the service; vendor coverage below the D-03 set; a viable alternative engine implementing the same normalized types.
