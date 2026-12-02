# ADR-0007: Remove synthetic Kubernetes workloads; optional containerlab emulation tier

**Status:** Accepted (2026-12-02) · **Date:** 2026-12-02

## Context
The controller creates one Deployment per modeled asset running a fixture (HTTP/sqlite/deque/dict), with the profile chosen by hostname substring. The replica count (0/1) is derived from the logical failure set, so readiness re-observes the graph's answer (audit A18). It costs cluster resources, RBAC and operational complexity for no added fidelity.

## Decision
- Remove `recovery_runtime.py`, `range_runtime.py`, `service_lab.py` and `controller.py`, together with their Helm resources (Phase 0).
- Introduce, in Phase 7 and optionally, an **emulation runner** using **containerlab** (BSD-3) on a dedicated host to run real NOS images for bounded subgraphs, first for F2 calibration (reference cases), then optionally for customer validation (D-07).
- KNE is the alternative if emulation must run on Kubernetes. Re-evaluate in Phase 7.

## Alternatives
Keep the controller as a "boundary for future work" (the audit's position): rejected, because keeping code that produces misleading readiness signals has negative value, and the pattern is easy to recreate. GNS3/EVE-NG: GUI-oriented, heavy, licensing (EVE-NG Pro).

## Consequences
+ Smaller attack surface and chart; honest results. − Loss of the "live lab" demo; replaced by F2/F3 results that answer real questions.
