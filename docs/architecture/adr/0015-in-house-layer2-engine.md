# ADR-0015: In-house Layer 2 engine (broadcast domains in the MVP, steady-state STP post-MVP)

**Status:** Proposed (new in the corrective review) · **Date:** 2026-12-02

## Context
VLAN configuration, L2 reachability, spanning tree and loop detection are needed for switch and VLAN migrations (UC-03) and are part of the product vision. Batfish uses switchport/VLAN configuration with a layer-1 topology to infer L3 adjacency, but it does not compute spanning-tree state, loops or L2 broadcast domains as answers. Packet-level L2 simulation (MAC learning, flooding) is unnecessary for steady-state questions.

## Decision
Build a small, deterministic in-house L2 engine behind the engine contract (ADR-0014):

1. **MVP (Phase 2):** extract per-interface L2 config (mode, access VLAN, allowed and native VLANs, LAG membership, admin state) from Batfish's parsed configuration structures and from NetBox/declared data. Compute **per-VLAN broadcast domains** over L1 links (LAGs as single logical links). Run consistency checks (VLAN not allowed on a trunk on the path, native mismatch, SVI without members). Forwarding is **assumed learned** (assumption `A-L2-LEARNED`).
2. **Post-MVP (Phase 5):** **steady-state spanning tree.** Extract STP mode, bridge priority, port cost and port priority. Compute root bridge and port roles and states for 802.1D/RSTP (single instance), MSTP (per instance and region) and PVST+ (per VLAN), using the standard algorithm (lowest bridge ID; lowest root path cost; tie-breaks by sender bridge ID and port ID). Then compute **loop detection**: a cycle in a VLAN's active topology after STP and LAG, including "what if STP is disabled or fails on node X" variants.
3. **Calibration:** reference cases from Linux bridge (802.1D) and `mstpd` (RSTP/MSTP) in network namespaces (lab harness, ADR-0007). PVST+ and vendor deviations (e.g. pathcost method defaults) come from vendor documentation. A vendor profile may claim F2 STP only after its cases pass.
4. **Not modelled:** convergence timing (declared F3 parameter or F4 observation), BPDU guard and root guard dynamics beyond configuration lint, MAC learning and aging, storm magnitude.

## Alternatives
- *Rely on Batfish only:* no STP or loop answers.
- *F4 emulation only:* needs images and labs for every question; too heavy for routine validation.
- *Packet-level L2 simulator:* unnecessary for steady-state questions, and costly.

## Consequences
+ VLAN migration in the MVP; STP and loops on a credible path. − In-house code to maintain; vendor STP config extraction depends on Batfish exposing the structures, or on profile-specific extractors (verified in the Phase 2 spike, task S3).
