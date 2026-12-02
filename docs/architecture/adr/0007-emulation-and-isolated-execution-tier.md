# ADR-0007: Remove synthetic Kubernetes workloads; lab runner for emulation and isolated execution

**Status:** Proposed · **Date:** 2026-12-02 · **Revised:** corrective review, Project Phase 2 finalization · **Owner:** Architecture + Security

## Context
The current controller creates one Deployment per modelled asset running a fixture, selecting the profile by hostname substring. Replica counts come from the logical failure set, so readiness re-observes the graph (audit A18). The product vision requires a credible path to emulation and real isolated execution without replacing the model.

## Problem statement
How can real software (network OS images, FRR, Linux bridges, real services, VM images) be executed in isolation for calibration and opt-in high-fidelity checks, without misleading results and without unsafe execution of customer artifacts?

## Decision
1. Remove `recovery_runtime.py`, `range_runtime.py`, `service_lab.py` and `controller.py` (Increment 0).
2. A **lab runner** behind the engine contract: `LabSpec` (bounded subgraph, ≤ 20 nodes by default, node backends, links, redacted configs, probes, TTL) → observations (`emulated:` provenance), never model mutations. Backends: `nos-container` (containerlab), `frr`, `linux-ns` (namespaces, veth, Linux bridge, mstpd), `linux-service` (BIND/Unbound/Kea/nginx/PostgreSQL/Suricata), `microvm` (Firecracker/QEMU microvm).
3. An FRR + `linux-ns` calibration harness runs in CI from Increment 2 (fixture data only). The customer-facing opt-in tier arrives in Increment 8.
4. Dedicated host or cluster, no route to platform, customer or internet networks, hard TTL, approved registry, verified teardown.

## Alternatives considered
Keep the controller as a future boundary (audit position): it produces misleading readiness signals. KNE (equivalent; re-evaluate if Kubernetes hosting is required). GNS3/EVE-NG (GUI-oriented, heavy, licensing).

## Technical justification
One contract for all real-software execution keeps the model unchanged as backends are added. Calibrating F2 against real software early makes F2 claims evidence-based.

## Consequences
+ Honest F4 results; calibration evidence from Increment 2.
− A dedicated lab host for the customer tier; customer-supplied licensed images.

## Dependencies
ADR-0014, ADR-0011 (isolation, redaction), Track O-8/O-9.

## Risks
Escape from lab isolation when running customer images (mitigated by microVMs for untrusted images, network isolation, TTL); GPL distribution obligations (Track O-9); resource exhaustion on the lab host.

## Limitations
Timing is indicative; behaviour is that of the emulated software, not the customer's hardware; bounded subgraphs only.

## Verification criteria
AC-2.17, AC-8.1 – AC-8.6, AC-O.8, AC-O.9.

## Reconsideration triggers
Customer demand for larger labs; availability of vendor-supported emulation images; a security incident in the lab tier.
