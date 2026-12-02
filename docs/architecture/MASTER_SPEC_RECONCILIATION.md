# Master specification reconciliation

**Status:** Proposed. Part of the corrective architectural review of PR #7. **Owner:** Product + Architecture.

## 1. Evidence available to this reconciliation

| Source | Available? | Notes |
|---|---|---|
| Original CyberForge master product specification (full text) | **No** | It was not attached to the corrective-review request, and was not found in the repository (`main`, `docs/technical-audit`, this branch) or in the review session's filesystem. |
| Product requirements stated in the corrective-review brief | Yes | Positioning ("Enterprise Infrastructure Simulation, Architecture Validation and Cyber Defence Platform"), the statement that infrastructure simulation is fundamental and change validation is a primary commercial workflow, and the list of 15 capabilities to reassess. |
| `docs/product-strategy.md`, `docs/roadmap.md`, `README.md`, `docs/audit/*` | Yes | Earlier product intent and audit evidence. |

**Consequence.** This document reconciles the architecture against the requirements the brief states explicitly. It is **not** a line-by-line reconciliation of the master specification. Decision **D-01 stays open** until the specification text is supplied and every requirement in it is mapped in [REQUIREMENTS_TRACEABILITY](REQUIREMENTS_TRACEABILITY.md) §1 (a mechanical step; the matrix has a column reserved for master-spec IDs). The earlier statement in PR #7 that "this specification set is the target product definition" (D-01 marked approved) is withdrawn.

## 2. What the first draft of PR #7 got wrong

| # | Drift in the first draft | Why it is a problem | Correction |
|---|---|---|---|
| R1 | The product was defined as "a self-hostable change-validation platform". Simulation and cyber defence were secondary. | It narrows CyberForge to a CI-style interface around one engine (Batfish). Infrastructure simulation is a fundamental capability, not a means to an end. | Identity restated (§3). Simulation is a first-class workflow with its own workbench (§4). |
| R2 | The temporal simulation kernel arrived only in Phase 4, so the first 30+ weeks delivered no time-based simulation. | Simulation would be absent from everything built first. | The kernel and the custom scenario engine move to **Phase 1** (they are small, per ADR-0005). |
| R3 | Several capabilities were "out of scope" or "not evaluated" without a path: spanning tree, MAC learning, congestion, latency, IDS/IPS, endpoints, application compatibility, capacity, cost, professional training. | Valuable capabilities were permanently excluded because they did not fit the MVP. | Each is reclassified with a justified path (§5). Only claims that cannot be made credibly are permanently out of scope. |
| R4 | Professional training was frozen with "no further investment". | Practical professional training is part of the product vision. | Reinstated as a **post-MVP product capability** rebuilt on the scenario engine (Phase 7). The authored, topology-independent catalogue stays frozen. |
| R5 | Emulation was an optional add-on (ADR-0007), with no engine contract guaranteeing that higher-fidelity engines plug into the same model. | Future fidelity could require model rewrites. | An engine contract and capability registry ([ADR-0014](adr/0014-engine-contract-and-capability-registry.md)) are delivered in Phase 1. A lab runner contract unifies emulation and real isolated execution (revised [ADR-0007](adr/0007-emulation-and-isolated-execution-tier.md)). |
| R6 | Batfish was effectively the network simulator. | It limits network simulation to Batfish's scope (L3 steady state) and creates single-engine dependency risk. | Batfish is one engine among several: an in-house L2 engine ([ADR-0015](adr/0015-in-house-layer2-engine.md)), a flow-level capacity engine, service-configuration engines, the temporal kernel and the lab runner. |

## 3. Product identity (restated)

**CyberForge is an Enterprise Infrastructure Simulation, Architecture Validation and Cyber Defence Platform.** It builds one unified, versioned model of an organization's infrastructure: network, compute, platforms, services, security controls and business services. It simulates that model's behaviour under failures, changes and attacks at explicitly stated fidelity, and it uses the same model and engines for three outcomes:

| Pillar | Outcome | Commercial role |
|---|---|---|
| **Simulate** | Understand how the estate behaves: failures, maintenance, recovery, attack progression, over time and across layers | Foundation for every workflow; standalone use in architecture and resilience work |
| **Validate** | Check architectures and proposed changes before execution, with a verdict and evidence | **Primary commercial workflow** (change validation, architecture comparison) |
| **Defend** | Exposure analysis, security regressions, attack scenarios, synthetic telemetry, detection coverage, professional training | Differentiating capability built on the same model |

The honesty constraints of [SIMULATION_FIDELITY](SIMULATION_FIDELITY.md) still apply. CyberForge still does not call itself a "digital twin" or claim behaviour it does not compute. Simulation is fundamental, and every simulated result states what it rests on.

## 4. Simulation as a first-class workflow

The first draft exposed engines only through change-validation checks. The corrected architecture adds a **Simulation Workbench**: interactive and scripted scenario runs on any revision. It is delivered in Phase 1 (logical and temporal) and grows with each engine:

- inject failures, changes, maintenance or adversary steps on a timeline;
- watch state transitions, service availability and (from Phase 2) network reachability evolve;
- pause, checkpoint, branch "what if" alternatives, and compare runs;
- export the event log and evidence.

Change validation *uses* the same scenario engine (a change plan is a scenario), and training (Phase 7) is a mode of the same engine. One engine stack serves three pillars ([TARGET_ARCHITECTURE §3](TARGET_ARCHITECTURE.md)).

## 5. Capability classification

Classes: **CORE MVP** (MVP = Phases 0–3, see [IMPLEMENTATION_ROADMAP](../roadmap/IMPLEMENTATION_ROADMAP.md)) · **POST-MVP** (planned product phase) · **ADVANCED OPTIONAL** (planned, opt-in, heavier infrastructure, typically the F4 lab tier) · **EXTERNAL INTEGRATION** (CyberForge consumes or delegates to an external tool) · **PERMANENTLY OUT OF SCOPE** (only claims that cannot be made credibly or safely).

A capability may have parts in different classes. The **primary class** is the first listed.

| # | Capability | Classification | Decision and justification | Phase | Fidelity |
|---|---|---|---|---|---|
| 1 | **Spanning tree and Layer 2 behaviour** | **POST-MVP** (steady-state STP). L2 domain basics are **CORE MVP**. Convergence dynamics are **ADVANCED OPTIONAL**. | Broadcast-domain computation from VLAN/trunk config plus L1 links is required for VLAN migration in the MVP. Steady-state STP (root election, port roles for 802.1D/RSTP/MSTP and PVST+, from configured priorities and costs) is a deterministic algorithm, implemented in-house ([ADR-0015](adr/0015-in-house-layer2-engine.md)) and calibrated against Linux bridge / `mstpd` behaviour in the lab tier. It is post-MVP because it needs per-vendor STP config extraction and calibration. Convergence timing is observable only in emulation. | 2 (domains), 5 (STP), 8 (dynamics) | F2 / F4 |
| 2 | **MAC learning and switching** | **ADVANCED OPTIONAL** | Steady-state questions ("can A reach B at L2?") are answered by broadcast-domain computation, assuming learned forwarding (CORE MVP via #1). Frame-by-frame learning, aging and flooding matter for transient behaviour only. They are observed in the lab tier (Linux bridges in namespaces), not re-implemented as a packet simulator. | 2 (assumption), 8 | F2 assumption / F4 |
| 3 | **VLAN configuration** | **CORE MVP** | Extraction (access/trunk/native/allowed VLANs, SVIs), consistency checks, broadcast-domain computation, and VLAN-aware L3 adjacency through Batfish. Required by UC-03. | 2–3 | F0 / F2 |
| 4 | **Network loops and broadcast storms** | **POST-MVP** (loop detection). **ADVANCED OPTIONAL** (storm observation). **PERMANENTLY OUT OF SCOPE**: quantitative prediction of storm impact on real hardware. | Loop detection follows from the L2 engine: a VLAN cycle not broken by STP, LACP or a disabled port is reported with a witness, including "loop if STP fails". Storm behaviour can be observed qualitatively in an emulated L2 domain. Predicting CPU, buffer or forwarding-plane exhaustion of specific hardware is not credible without hardware models. | 5, 8 | F2 / F4 |
| 5 | **DNS and DHCP service behaviour** | **CORE MVP** (as dependencies plus reachability, including DHCP relay paths). **POST-MVP** (configuration-derived resolution and scope simulation). **ADVANCED OPTIONAL** (real service execution). | MVP: DNS/DHCP as infrastructure services with k-of-n requirements and F2-verified UDP/53 and DHCP relay (helper-address) reachability. Post-MVP: name resolution simulated from imported zone data and resolver/forwarder configuration (which names resolve, through which servers, under which failures), and DHCP scope capacity against endpoint populations. Lab tier: real BIND/Unbound/Kea in network namespaces for calibration and high-fidelity checks. | 3, 5, 8 | F1 / F2 / F4 |
| 6 | **Network congestion, latency and packet loss** | **POST-MVP** (flow-level capacity and static path latency). **EXTERNAL INTEGRATION** (packet-level simulation, measured network performance). **PERMANENTLY OUT OF SCOPE**: presenting packet-level loss or jitter as computed without a calibrated traffic model. | Flow-level analysis is credible with declared inputs: route declared traffic demands over F2-computed paths (including after failures) and report link utilization, oversubscription and failure-induced congestion. Path latency is the sum of declared link and device latencies. Packet-level queueing, loss and jitter require traffic models customers rarely have. Delegated to external tools (ns-3 as a separate process, NPM/flow telemetry as F5 evidence) behind the engine contract. | 4 | F2 (declared demand) / F5 |
| 7 | **IDS/IPS configuration and detection** | **POST-MVP** | Sensor placement coverage (which flows and zone pairs traverse an inspection point, from F2 paths), IPS policy presence, and detection-logic coverage using Sigma rules over synthetic telemetry (Phase 6). IDS/IPS rules on firewalls (App-ID, IPS profiles) remain `UNKNOWN` for reachability verdicts. Real Suricata rule execution against generated traffic is **ADVANCED OPTIONAL** (Phase 8). Vendor signature efficacy against real attacks is **out of scope** (it cannot be credibly simulated). | 6, 8 | F2 / F3 synthetic / F4 |
| 8 | **Server operating systems, kernels, applications and services** | **CORE MVP** (inventory, placement, packages, lifecycle). **POST-MVP** (service listeners and host firewall behaviour). **ADVANCED OPTIONAL** (real execution in microVMs). | MVP: OS, kernel and package inventory; vulnerability applicability; reboot and update lifecycle in the temporal engine; fleet waves (UC-05). Post-MVP: declared or imported listeners and host firewall rules (iptables/nftables through Batfish host modelling where supported) feeding reachability. Real execution of customer OS images (kernel update canaries) in lightweight VMs is opt-in. | 1–3, 5, 8 | F0–F3 / F4 |
| 9 | **Endpoint simulation** | **POST-MVP** | Endpoints are modelled as **endpoint groups** (count, OS profile, controls, telemetry sources, network placement) so 10,000-seat estates stay tractable. They are used by security scenarios (foothold, lateral movement, synthetic telemetry), DHCP scope analysis and training. Individual endpoint OS emulation is **ADVANCED OPTIONAL** (microVM). Real malware is **permanently out of scope**. | 6, 8 | F1–F3 / F4 |
| 10 | **Firmware and hardware replacement** | **CORE MVP** | `replace_device` (with interface and zone maps) and `firmware_upgrade` lifecycle simulation (including failure modes and HA failover) are MVP. Hardware profile checks (port counts, interface speeds, optics compatibility from declared hardware profiles) are post-MVP refinements in Phase 3. Predicting vendor firmware defects is out of scope. | 1–3 | F0 / F2 / F3 |
| 11 | **Application compatibility validation** | **EXTERNAL INTEGRATION** (customer test results as F5 evidence). **POST-MVP** (declared compatibility constraints). **ADVANCED OPTIONAL** (customer test suites in isolated microVMs). | CyberForge cannot infer whether an application works on a new kernel or library from a model. It can: evaluate declared constraints (e.g. app requires kernel ≥ 5.15, client library range); ingest results of the customer's own test pipelines; and, opt-in, run customer-supplied images and test suites in isolated lightweight VMs. The result is labelled with exactly that basis. | 4, 8 | F0 / F4 / F5 |
| 12 | **Capacity and infrastructure cost analysis** | **POST-MVP** | Capacity: link utilization (#6), compute N+1 (can surviving hosts absorb VMs/pods after a host or site failure, from declared CPU/RAM), DHCP scope and IP pool exhaustion. Cost: aggregation and comparison of declared cost attributes across architecture branches (UC-10). It is labelled declared and never presented as a TCO model. Financial planning tools are external. | 4 | F1 / F2 declared |
| 13 | **Custom infrastructure scenarios** | **CORE MVP** | The scenario DSL plus the temporal kernel are the core of the Simulate pillar (§4). Delivered in Phase 1 for failures, restores, maintenance, HA and firmware lifecycle. Extended per phase with network, DR, capacity and adversary steps. | 1 | F1–F3 |
| 14 | **Practical professional training** | **POST-MVP** | Instructor-led and self-paced exercises run on the scenario engine against customer or template models. Objectives are evaluated against simulation state (not authored answers), with roles, injects, debrief from the event log, competency records, and lab-tier hands-on tasks where available. Existing teams, learning paths and investigation workspace are reused. The authored catalogue stays frozen until rebuilt. | 7 (8 for hands-on lab tasks) | F1–F3 / F4 |
| 15 | **Infrastructure emulation** | **ADVANCED OPTIONAL** (customer-facing). Internal calibration use is **CORE MVP**. | The lab runner (containerlab, FRR, network namespaces, real Linux services, lightweight VMs) is delivered as an opt-in tier in Phase 8. Before that, a small FRR/namespace harness runs in CI from Phase 2 to produce reference cases that calibrate F2 claims. That improves MVP credibility without exposing an emulation product. | 2 (calibration), 8 | F4 |

### 5.1 Permanently out of scope (complete list)

Only these are excluded permanently, each because the claim cannot be made credibly or safely:

1. Executing real malware or exploits, in any tier.
2. Pushing configuration to, or actively scanning, customer production systems. CyberForge validates and simulates; customer automation executes.
3. Presenting packet-level loss, jitter or queueing, or hardware resource exhaustion, as computed predictions without a calibrated model and stated inputs.
4. Claiming vendor firmware defect behaviour, IPS signature efficacy or production detection efficacy from simulation.
5. Certification-style compliance claims.
6. Calling the model a live digital twin.

## 6. Impact on the MVP boundary

**MVP = Phases 0–3** (≈ 40 weeks; estimate only). It delivers all three pillars at MVP depth:

| Pillar | MVP content |
|---|---|
| Simulate | Unified model; F1 dependency simulation (k-of-n); temporal kernel; custom scenarios; HA, reboot and firmware lifecycle; F2 network state (Batfish L3 plus in-house L2 domains); flow-coupled service impact; Simulation Workbench |
| Validate | Change sets, invariants, verdicts with honest aggregation; firewall and router replacement; VLAN migration; fleet patching waves; simultaneous changes; architecture comparison; SPOF (logical plus network) |
| Defend | Vulnerability applicability with correct version semantics; reachability-aware exposure and exposure deltas; security policy regression (newly permitted flows); security invariants |

**Explicitly post-MVP:** DR validation (Phase 4), capacity and cost (Phase 4), STP/loops and DNS/DHCP behaviour (Phase 5), adversary scenarios and synthetic telemetry (Phase 6), professional training (Phase 7), the lab tier (Phase 8).

**Trade-off for the product owner (D-10):** DR validation (UC-08) is a regulatory driver (DORA) and could be pulled into the MVP at roughly +6 weeks, because it depends only on the Phase 1 kernel. This review recommends keeping it post-MVP to protect the network-validation slice, but the product owner must decide.

## 7. Open items from this reconciliation

| ID | Item |
|---|---|
| D-01 | **Open.** Supply the master specification text. Map each of its requirements into REQUIREMENTS_TRACEABILITY §1 (column "Master spec ref"). Resolve conflicts by ADR. |
| D-10 | MVP boundary: Phases 0–3 (recommended), or include DR (Phase 4 subset). |
| D-11 | Reinstate professional training as a post-MVP product capability (recommended). |
