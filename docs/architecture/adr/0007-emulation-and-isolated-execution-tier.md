# ADR-0007: Remove synthetic Kubernetes workloads; lab runner for emulation and isolated execution

**Status:** Proposed (revised in the corrective review) · **Date:** 2026-12-02

## Context
The current controller creates one Deployment per modelled asset running a fixture (HTTP/sqlite/deque/dict), choosing the profile by hostname substring. Desired replicas (0/1) come from the logical failure set, so readiness re-observes the graph's answer (audit A18).

The first draft deferred emulation as an optional add-on with no contract. The corrective review requires that higher-fidelity engines plug in without replacing the unified model, and that infrastructure emulation remain a planned (advanced optional) capability.

## Decision
1. Remove `recovery_runtime.py`, `range_runtime.py`, `service_lab.py`, `controller.py` and their Helm resources (Phase 0).
2. Define a **lab runner** behind the engine contract (ADR-0014), which takes a `LabSpec` and returns observations:
   - `LabSpec` = bounded subgraph of a revision (≤ 20 nodes by default), node backends, links, configs, probes, TTL.
   - **Node backends:** `nos-container` (containerlab: SR Linux, cEOS, SONiC-VS, customer-licensed images); `frr` (FRRouting in a container or namespace, also used as stub neighbours); `linux-ns` (network namespace with veth and Linux bridge, for L2 and STP via the kernel bridge or `mstpd`); `linux-service` (real BIND/Unbound/Kea/nginx/PostgreSQL/Suricata in a namespace or container); `microvm` (Firecracker or QEMU microvm, for kernel-level behaviour, OS images and endpoint images).
   - **Outputs:** observations (`F4`, provenance `emulated:<lab>`), probe results, collected state (RIB, STP roles, resolver answers), never model mutations.
3. **Phasing:** a minimal FRR + `linux-ns` harness runs in CI from **Phase 2** to calibrate F2 reference cases (internal). The customer-facing opt-in tier with all backends arrives in **Phase 8** (ADVANCED OPTIONAL).
4. **Isolation:** a dedicated host or cluster; no route to platform networks, customer networks or the internet; hard TTL; operator-approved image registry; verified cleanup (SECURITY_AND_ISOLATION §6).

## Alternatives
Keep the controller as a "future boundary" (audit position): rejected, because it produces misleading readiness signals. KNE instead of containerlab: equivalent; re-evaluate if the lab tier must run on Kubernetes. GNS3/EVE-NG: GUI-oriented, heavy, EVE-NG Pro licensing.

## Consequences
+ One contract for all real-software execution; the model is unchanged when backends are added. + F2 calibrated against real software from Phase 2.
− A lab host is required for the customer tier. Vendor image licensing is the customer's responsibility. Emulation timing is indicative only.
