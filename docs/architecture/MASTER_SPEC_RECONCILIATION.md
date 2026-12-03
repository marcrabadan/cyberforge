# Master specification reconciliation

**Status:** Proposed. Part of the corrective architectural review of PR #7. **Owner:** Product + Architecture.

## 1. Status of D-01: APPROVED (alternative (a), 2026-12-03)

**Resolution.** On 2026-12-03 the repository owner chose alternative (a) of D-01 and recorded it in
PRODUCT_OWNER_DECISIONS §3: the brief-stated requirements PB-01 – PB-66 (§8) and this specification
set are the product baseline. No master specification is in the repository, and none was reconciled.
The owner accepted the risk that the specification contained requirements not captured here. If a
master specification is supplied later, §9 still applies. The table and consequence below are the
earlier record.

### 1.1 Earlier record (BLOCKED)

| Source | Available? | Searched |
|---|---|---|
| Original CyberForge master product specification (full text) | **No.** It was referenced as "supplied alongside" in the corrective-review brief and again in the Project Phase 2 finalization brief (both 2026-12-02), but it was not attached to either. | Message content of all three sessions; repository branches `main`, `docs/technical-audit`, `claude/beautiful-rubin-dx3ave`; session filesystem (name patterns `*master*spec*`, `*product*spec*`, `*cyberforge*spec*`) |
| Product requirements stated in the three briefs | Yes. Recorded in §8 below as `PB-01` … `PB-64`, so the reconciliation does not depend on undocumented conversation. | – |
| `docs/product-strategy.md`, `docs/roadmap.md`, `README.md`, `docs/audit/*` | Yes | – |

**Consequence.** The requirement-by-requirement reconciliation in §8 is **complete for the requirements the briefs state** and **not performed for the master specification**. D-01 is **BLOCKED**. Project Phase 2 cannot be declared complete until the specification is supplied and reconciled with the procedure in §9. Nothing in this document describes or assumes the specification's contents.

## 2. What the first draft of PR #7 got wrong

| # | Drift in the first draft | Why it is a problem | Correction |
|---|---|---|---|
| R1 | The product was defined as "a self-hostable change-validation platform". Simulation and cyber defence were secondary. | It narrows CyberForge to a CI-style interface around one engine (Batfish). Infrastructure simulation is a fundamental capability, not a means to an end. | Identity restated (§3). Simulation is a first-class workflow with its own workbench (§4). |
| R2 | The temporal simulation kernel arrived only in Increment 4, so the first 30+ weeks delivered no time-based simulation. | Simulation would be absent from everything built first. | The kernel and the custom scenario engine move to **Increment 1** (they are small, per ADR-0005). |
| R3 | Several capabilities were "out of scope" or "not evaluated" without a path: spanning tree, MAC learning, congestion, latency, IDS/IPS, endpoints, application compatibility, capacity, cost, professional training. | Valuable capabilities were permanently excluded because they did not fit the MVP. | Each is reclassified with a justified path (§5). Only claims that cannot be made credibly are permanently out of scope. |
| R4 | Professional training was frozen with "no further investment". | Practical professional training is part of the product vision. | Reinstated as a **post-MVP product capability** rebuilt on the scenario engine (Increment 7). The authored, topology-independent catalogue stays frozen. |
| R5 | Emulation was an optional add-on (ADR-0007), with no engine contract guaranteeing that higher-fidelity engines plug into the same model. | Future fidelity could require model rewrites. | An engine contract and capability registry ([ADR-0014](adr/0014-engine-contract-and-capability-registry.md)) are delivered in Increment 1. A lab runner contract unifies emulation and real isolated execution (revised [ADR-0007](adr/0007-emulation-and-isolated-execution-tier.md)). |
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

The first draft exposed engines only through change-validation checks. The corrected architecture adds a **Simulation Workbench**: interactive and scripted scenario runs on any revision. It is delivered in Increment 1 (logical and temporal) and grows with each engine:

- inject failures, changes, maintenance or adversary steps on a timeline;
- watch state transitions, service availability and (from Increment 2) network reachability evolve;
- pause, checkpoint, branch "what if" alternatives, and compare runs;
- export the event log and evidence.

Change validation *uses* the same scenario engine (a change plan is a scenario), and training (Increment 7) is a mode of the same engine. One engine stack serves three pillars ([TARGET_ARCHITECTURE §3](TARGET_ARCHITECTURE.md)).

## 5. Capability classification

Classes: **CORE MVP** (MVP = Increments 0–3, see [IMPLEMENTATION_ROADMAP](../roadmap/IMPLEMENTATION_ROADMAP.md)) · **POST-MVP** (planned product phase) · **ADVANCED OPTIONAL** (planned, opt-in, heavier infrastructure, typically the F4 lab tier) · **EXTERNAL INTEGRATION** (CyberForge consumes or delegates to an external tool) · **PERMANENTLY OUT OF SCOPE** (only claims that cannot be made credibly or safely).

A capability may have parts in different classes. The **primary class** is the first listed.

| # | Capability | Classification | Decision and justification | Increment | Fidelity |
|---|---|---|---|---|---|
| 1 | **Spanning tree and Layer 2 behaviour** | **POST-MVP** (steady-state STP). L2 domain basics are **CORE MVP**. Convergence dynamics are **ADVANCED OPTIONAL**. | Broadcast-domain computation from VLAN/trunk config plus L1 links is required for VLAN migration in the MVP. Steady-state STP (root election, port roles for 802.1D/RSTP/MSTP and PVST+, from configured priorities and costs) is a deterministic algorithm, implemented in-house ([ADR-0015](adr/0015-in-house-layer2-engine.md)) and calibrated against Linux bridge / `mstpd` behaviour in the lab tier. It is post-MVP because it needs per-vendor STP config extraction and calibration. Convergence timing is observable only in emulation. | 2 (domains), 5 (STP), 8 (dynamics) | F2 / F4 |
| 2 | **MAC learning and switching** | **ADVANCED OPTIONAL** | Steady-state questions ("can A reach B at L2?") are answered by broadcast-domain computation, assuming learned forwarding (CORE MVP via #1). Frame-by-frame learning, aging and flooding matter for transient behaviour only. They are observed in the lab tier (Linux bridges in namespaces), not re-implemented as a packet simulator. | 2 (assumption), 8 | F2 assumption / F4 |
| 3 | **VLAN configuration** | **CORE MVP** | Extraction (access/trunk/native/allowed VLANs, SVIs), consistency checks, broadcast-domain computation, and VLAN-aware L3 adjacency through Batfish. Required by UC-03. | 2–3 | F0 / F2 |
| 4 | **Network loops and broadcast storms** | **POST-MVP** (loop detection). **ADVANCED OPTIONAL** (storm observation). **PERMANENTLY OUT OF SCOPE**: quantitative prediction of storm impact on real hardware. | Loop detection follows from the L2 engine: a VLAN cycle not broken by STP, LACP or a disabled port is reported with a witness, including "loop if STP fails". Storm behaviour can be observed qualitatively in an emulated L2 domain. Predicting CPU, buffer or forwarding-plane exhaustion of specific hardware is not credible without hardware models. | 5, 8 | F2 / F4 |
| 5 | **DNS and DHCP service behaviour** | **CORE MVP** (as dependencies plus reachability, including DHCP relay paths). **POST-MVP** (configuration-derived resolution and scope simulation). **ADVANCED OPTIONAL** (real service execution). | MVP: DNS/DHCP as infrastructure services with k-of-n requirements and F2-verified UDP/53 and DHCP relay (helper-address) reachability. Post-MVP: name resolution simulated from imported zone data and resolver/forwarder configuration (which names resolve, through which servers, under which failures), and DHCP scope capacity against endpoint populations. Lab tier: real BIND/Unbound/Kea in network namespaces for calibration and high-fidelity checks. | 3, 5, 8 | F1 / F2 / F4 |
| 6 | **Network congestion, latency and packet loss** | **POST-MVP** (flow-level capacity and static path latency). **EXTERNAL INTEGRATION** (packet-level simulation, measured network performance). **PERMANENTLY OUT OF SCOPE**: presenting packet-level loss or jitter as computed without a calibrated traffic model. | Flow-level analysis is credible with declared inputs: route declared traffic demands over F2-computed paths (including after failures) and report link utilization, oversubscription and failure-induced congestion. Path latency is the sum of declared link and device latencies. Packet-level queueing, loss and jitter require traffic models customers rarely have. Delegated to external tools (ns-3 as a separate process, NPM/flow telemetry as F5 evidence) behind the engine contract. | 4 | F2 (declared demand) / F5 |
| 7 | **IDS/IPS configuration and detection** | **POST-MVP** | Sensor placement coverage (which flows and zone pairs traverse an inspection point, from F2 paths), IPS policy presence, and detection-logic coverage using Sigma rules over synthetic telemetry (Increment 6). IDS/IPS rules on firewalls (App-ID, IPS profiles) remain `UNKNOWN` for reachability verdicts. Real Suricata rule execution against generated traffic is **ADVANCED OPTIONAL** (Increment 8). Vendor signature efficacy against real attacks is **out of scope** (it cannot be credibly simulated). | 6, 8 | F2 / F3 synthetic / F4 |
| 8 | **Server operating systems, kernels, applications and services** | **CORE MVP** (inventory, placement, packages, lifecycle). **POST-MVP** (service listeners and host firewall behaviour). **ADVANCED OPTIONAL** (real execution in microVMs). | MVP: OS, kernel and package inventory; vulnerability applicability; reboot and update lifecycle in the temporal engine; fleet waves (UC-05). Post-MVP: declared or imported listeners and host firewall rules (iptables/nftables through Batfish host modelling where supported) feeding reachability. Real execution of customer OS images (kernel update canaries) in lightweight VMs is opt-in. | 1–3, 5, 8 | F0–F3 / F4 |
| 9 | **Endpoint simulation** | **POST-MVP** | Endpoints are modelled as **endpoint groups** (count, OS profile, controls, telemetry sources, network placement) so 10,000-seat estates stay tractable. They are used by security scenarios (foothold, lateral movement, synthetic telemetry), DHCP scope analysis and training. Individual endpoint OS emulation is **ADVANCED OPTIONAL** (microVM). Real malware is **permanently out of scope**. | 6, 8 | F1–F3 / F4 |
| 10 | **Firmware and hardware replacement** | **CORE MVP** | `replace_device` (with interface and zone maps) and `firmware_upgrade` lifecycle simulation (including failure modes and HA failover) are MVP. Hardware profile checks (port counts, interface speeds, optics compatibility from declared hardware profiles) are post-MVP refinements in Increment 3. Predicting vendor firmware defects is out of scope. | 1–3 | F0 / F2 / F3 |
| 11 | **Application compatibility validation** | **EXTERNAL INTEGRATION** (customer test results as F5 evidence). **POST-MVP** (declared compatibility constraints). **ADVANCED OPTIONAL** (customer test suites in isolated microVMs). | CyberForge cannot infer whether an application works on a new kernel or library from a model. It can: evaluate declared constraints (e.g. app requires kernel ≥ 5.15, client library range); ingest results of the customer's own test pipelines; and, opt-in, run customer-supplied images and test suites in isolated lightweight VMs. The result is labelled with exactly that basis. | 4, 8 | F0 / F4 / F5 |
| 12 | **Capacity and infrastructure cost analysis** | **POST-MVP** | Capacity: link utilization (#6), compute N+1 (can surviving hosts absorb VMs/pods after a host or site failure, from declared CPU/RAM), DHCP scope and IP pool exhaustion. Cost: aggregation and comparison of declared cost attributes across architecture branches (UC-10). It is labelled declared and never presented as a TCO model. Financial planning tools are external. | 4 | F1 / F2 declared |
| 13 | **Custom infrastructure scenarios** | **CORE MVP** | The scenario DSL plus the temporal kernel are the core of the Simulate pillar (§4). Delivered in Increment 1 for failures, restores, maintenance, HA and firmware lifecycle. Extended per increment with network, DR, capacity and adversary steps. | 1 | F1–F3 |
| 14 | **Practical professional training** | **POST-MVP** | Instructor-led and self-paced exercises run on the scenario engine against customer or template models. Objectives are evaluated against simulation state (not authored answers), with roles, injects, debrief from the event log, competency records, and lab-tier hands-on tasks where available. Existing teams, learning paths and investigation workspace are reused. The authored catalogue stays frozen until rebuilt. | 7 (8 for hands-on lab tasks) | F1–F3 / F4 |
| 15 | **Infrastructure emulation** | **ADVANCED OPTIONAL** (customer-facing). Internal calibration use is **CORE MVP**. | The lab runner (containerlab, FRR, network namespaces, real Linux services, lightweight VMs) is delivered as an opt-in tier in Increment 8. Before that, a small FRR/namespace harness runs in CI from Increment 2 to produce reference cases that calibrate F2 claims. That improves MVP credibility without exposing an emulation product. | 2 (calibration), 8 | F4 |

### 5.1 Permanently out of scope (complete list)

Only these are excluded permanently, each because the claim cannot be made credibly or safely:

1. Executing real malware or exploits, in any tier.
2. Pushing configuration to, or actively scanning, customer production systems. CyberForge validates and simulates; customer automation executes.
3. Presenting packet-level loss, jitter or queueing, or hardware resource exhaustion, as computed predictions without a calibrated model and stated inputs.
4. Claiming vendor firmware defect behaviour, IPS signature efficacy or production detection efficacy from simulation.
5. Certification-style compliance claims.
6. Calling the model a live digital twin.

## 6. Impact on the MVP boundary

**MVP = Increments 0–3** (≈ 40 weeks; estimate only). It delivers all three pillars at MVP depth:

| Pillar | MVP content |
|---|---|
| Simulate | Unified model; F1 dependency simulation (k-of-n); temporal kernel; custom scenarios; HA, reboot and firmware lifecycle; F2 network state (Batfish L3 plus in-house L2 domains); flow-coupled service impact; Simulation Workbench |
| Validate | Change sets, invariants, verdicts with honest aggregation; firewall and router replacement; VLAN migration; fleet patching waves; simultaneous changes; architecture comparison; SPOF (logical plus network) |
| Defend | Vulnerability applicability with correct version semantics; reachability-aware exposure and exposure deltas; security policy regression (newly permitted flows); security invariants |

**Explicitly post-MVP:** DR validation (Increment 4), capacity and cost (Increment 4), STP/loops and DNS/DHCP behaviour (Increment 5), adversary scenarios and synthetic telemetry (Increment 6), professional training (Increment 7), the lab tier (Increment 8).

**Trade-off for the product owner (D-10):** DR validation (UC-08) is a regulatory driver (DORA) and could be pulled into the MVP at roughly +6 weeks, because it depends only on the Increment 1 kernel. This review recommends keeping it post-MVP to protect the network-validation slice, but the product owner must decide.

## 7. Open items from this reconciliation

| ID | Item | Status |
|---|---|---|
| D-01 | Supply the master specification text; reconcile per §9 | **BLOCKED** |
| D-10 | MVP boundary: Increments 0–3 (recommended), or include DR | Ready for approval |
| D-11 | Professional training as an Increment 7 product capability | Ready for approval |

## 8. Requirement-by-requirement reconciliation of brief-stated requirements

**Sources** (recorded here so the reconciliation is self-contained):
- **B1**: initial architectural redesign brief (2026-12-02): workflows to validate, architecture topics, deliverables.
- **B2**: corrective architectural review brief (2026-12-02): product identity; the 15 capabilities to reassess.
- **B3**: Project Phase 2 finalization brief (2026-12-02): long-term capability areas; Simulation Workbench capabilities.

**Dispositions:**
- **COVERED (MVP)**: delivered in Increments 0–3.
- **PARTIAL**: part in the MVP, rest in a named later increment.
- **DEFERRED (Inc N)**: post-MVP, planned.
- **ADVANCED OPTIONAL**: opt-in lab tier.
- **EXTERNAL**: delegated to an integration.
- **REJECTED**: only for a specific claim that cannot be made credibly or safely, with the reason given.

"Conditional" marks dependence on spike results (TECHNICAL_FEASIBILITY_PLAN). FR, AC and ADR identifiers resolve in FUNCTIONAL_REQUIREMENTS, ACCEPTANCE_CRITERIA and `adr/`. The documentation checker verifies that every PB row resolves, and that dispositions agree with increments.

| ID | Requirement (brief wording) | Src | BR | FR | Components | ADR | Inc | AC | Fidelity | Dependencies / limitations | Disposition |
|---|---|---|---|---|---|---|---|---|---|---|---|
| PB-01 | Import a company's existing infrastructure | B1 | BR-01, BR-13 | FR-010, FR-011, FR-012, FR-013, FR-014, FR-015, FR-016, FR-019 | ingest | 0002, 0011 | 1–3 | AC-1.3, AC-1.4, AC-2.6, AC-2.19, AC-3.13 | F0/F2 | Configs need a supported profile; L1 data often missing | COVERED (MVP) |
| PB-02 | Replace a core router | B1 | BR-03, BR-06 | FR-033, FR-034, FR-035, FR-061, FR-105 | eng.network, changes | 0004 | 2–3 | AC-2.4, AC-3.12 | F2/F3 | Conditional on spike S1; convergence timing declared | COVERED (MVP) |
| PB-03 | Migrate switch configurations and VLANs | B1 | BR-03, BR-06 | FR-090, FR-061, FR-091 | eng.l2 | 0015 | 2–3, 5 | AC-2.16, AC-3.4, AC-5.1 | F2 | STP in Inc 5; spike S3 | PARTIAL |
| PB-04 | Replace a firewall without introducing security regressions | B1 | BR-03, BR-07 | FR-033, FR-034, FR-064 | eng.network, validation | 0004, 0003 | 2 | AC-2.1, AC-2.2, AC-2.3, AC-2.5 | F2 | App-ID and similar → UNKNOWN; conditional on S1 | COVERED (MVP) |
| PB-05 | Apply critical kernel updates across a server fleet | B1 | BR-14 | FR-016, FR-037, FR-050 | eng.temporal, vuln | 0005, 0010 | 3 | AC-3.7, AC-3.8 | F3 | Application compatibility: see PB-28 | COVERED (MVP) |
| PB-06 | Simulate a failed firmware upgrade | B1 | BR-02, BR-14 | FR-036, FR-061 | eng.temporal | 0005 | 1–2 | AC-1.20 | F3 | Durations declared | COVERED (MVP) |
| PB-07 | Investigate a compromised workstation using synthetic security events | B1 | BR-07 | FR-024, FR-039, FR-040 | eng.security | 0009 | 6 | AC-6.1, AC-6.2, AC-6.3 | F3 | Synthetic telemetry only | DEFERRED (Inc 6) |
| PB-08 | Validate disaster recovery procedures | B1 | BR-05 | FR-018, FR-025, FR-038 | eng.temporal | 0005 | 4 | AC-4.1, AC-4.5 | F3/F5 | "Verified" needs F5 evidence; D-10 pull-in option | DEFERRED (Inc 4) |
| PB-09 | Identify single points of failure | B1 | BR-04 | FR-031, FR-032 | eng.logical, eng.network | 0008 | 1, 3 | AC-1.7, AC-3.3 | F1/F2 | – | COVERED (MVP) |
| PB-10 | Compare alternative infrastructure architectures | B1 | BR-04 | FR-068, FR-098 | validation | 0003 | 3, 4 | AC-3.5, AC-4.8 | F1/F2 | Cost declared only (Inc 4) | PARTIAL |
| PB-11 | Evaluate the impact of simultaneous infrastructure changes | B1 | BR-03 | FR-066 | changes | 0002 | 3 | AC-3.9 | F1–F3 | – | COVERED (MVP) |
| PB-12 | Snapshot and rollback mechanisms | B1 | BR-01 | FR-001, FR-002, FR-042, FR-119 | model, eng.temporal | 0002, 0005 | 1 | AC-1.11, AC-1.19, AC-1.40 | – | – | COVERED (MVP) |
| PB-13 | Vulnerability and exposure modelling | B1 | BR-07 | FR-050, FR-051, FR-052, FR-053, FR-054 | vuln | 0010 | 0–3 | AC-0.4, AC-3.8, AC-3.10 | F0/F2 | Exploitability not simulated | COVERED (MVP) |
| PB-14 | Observability and telemetry; no decorative dashboards or fake telemetry | B1 | BR-10 | FR-070, FR-072, FR-138 | platform, validation | 0003, 0009 | 1–2 | AC-1.10, AC-2.23 | – | – | COVERED (MVP) |
| PB-15 | Security and environment isolation | B1 | BR-12 | FR-081, FR-114, FR-130, FR-137, FR-139 | platform | 0011 | 1–2 | AC-O.1, AC-2.11, AC-2.22, AC-O.11 | – | Gates O-1/O-2 before customer data | COVERED (MVP) |
| PB-16 | Extension and integration mechanisms | B1 | BR-11, BR-13 | FR-106, FR-069, FR-083 | eng.contract, api | 0014 | 1–2 | AC-1.21, AC-1.26, AC-2.9 | – | – | COVERED (MVP) |
| PB-17 | Vendor-specific device profiles | B1 | BR-06 | FR-023 | profiles | 0004, 0014 | 2 | AC-1.16, AC-2.17 | F2 | D-03; spike S1 | COVERED (MVP) |
| PB-18 | Spanning tree and Layer 2 behaviour | B2 | BR-06 | FR-090, FR-091 | eng.l2 | 0015 | 2, 5 | AC-2.16, AC-5.1, AC-5.2 | F2/F4 | Spike S3; convergence not computed | PARTIAL |
| PB-19 | MAC learning and switching | B2 | BR-06 | FR-107 | eng.lab | 0007 | 8 | AC-8.1 | F4 | Assumed learned at F2 | ADVANCED OPTIONAL |
| PB-20 | VLAN configuration | B2 | BR-06 | FR-090, FR-061 | eng.l2 | 0015 | 2–3 | AC-2.16, AC-3.4 | F2 | – | COVERED (MVP) |
| PB-21 | Network loops and broadcast storms | B2 | BR-06 | FR-092, FR-107 | eng.l2, eng.lab | 0015, 0007 | 5, 8 | AC-5.3, AC-8.1 | F2/F4 | Quantitative storm impact on hardware is **REJECTED** (no hardware model) | DEFERRED (Inc 5) |
| PB-22 | DNS and DHCP service behaviour | B2 | BR-06 | FR-094, FR-093, FR-108 | eng.services | 0014 | 3, 5, 8 | AC-3.11, AC-5.4, AC-5.5 | F1/F2/F4 | Resolver-specific quirks not modelled | PARTIAL |
| PB-23 | Network congestion, latency and packet loss | B2 | BR-05 | FR-095, FR-096, FR-116 | eng.capacity | 0014 | 4 | AC-4.6, AC-4.10 | F2 (declared) | Packet-level loss and jitter are EXTERNAL; presenting them as computed is **REJECTED** | DEFERRED (Inc 4) |
| PB-24 | IDS/IPS configuration and detection | B2 | BR-07 | FR-099, FR-040, FR-110 | eng.security, eng.lab | 0009, 0007 | 6, 8 | AC-6.5, AC-6.8, AC-8.6 | F2/F3/F4 | Signature efficacy claims **REJECTED** | DEFERRED (Inc 6) |
| PB-25 | Server operating systems, kernels, applications and services | B2 | BR-14 | FR-012, FR-016, FR-037, FR-115, FR-109 | model, eng.temporal, eng.services | 0005 | 1–3, 5, 8 | AC-3.7, AC-3.13, AC-5.6, AC-8.5 | F0–F4 | – | PARTIAL |
| PB-26 | Endpoint simulation | B2 | BR-07 | FR-100 | eng.security | 0009 | 6 | AC-6.7 | F1–F3 | Real malware **REJECTED** | DEFERRED (Inc 6) |
| PB-27 | Firmware and hardware replacement | B2 | BR-14 | FR-061, FR-105 | changes, eng.temporal | 0005 | 1–3 | AC-1.20, AC-2.4, AC-3.12 | F0–F3 | Firmware defect prediction **REJECTED** | COVERED (MVP) |
| PB-28 | Application compatibility validation | B2 | BR-14 | FR-101, FR-102 | validation, eng.lab | 0007 | 4, 8 | AC-4.9, AC-4.11, AC-8.5 | F0/F4/F5 | Cannot be inferred from a model; F5 import is EXTERNAL | DEFERRED (Inc 4) |
| PB-29 | Capacity and infrastructure cost analysis | B2 | BR-05 | FR-095, FR-097, FR-098 | eng.capacity | 0014 | 4 | AC-4.6, AC-4.7, AC-4.8 | F2 (declared) | Cost is declared, never a TCO model | DEFERRED (Inc 4) |
| PB-30 | Custom infrastructure scenarios | B2 | BR-09 | FR-103, FR-036 | scenarios, eng.temporal | 0005 | 1 | AC-1.23 | F3 | – | COVERED (MVP) |
| PB-31 | Practical professional training | B2 | BR-08 | FR-104 | training | 0013 | 7 | AC-7.1, AC-7.2, AC-7.3, AC-7.4 | F1–F3 | – | DEFERRED (Inc 7) |
| PB-32 | Infrastructure emulation | B2 | BR-11 | FR-107, FR-111 | eng.lab | 0007 | 2, 8 | AC-2.17, AC-8.1 | F4 | Calibration harness in the MVP; customer tier advanced optional | PARTIAL |
| PB-33 | Routers and switches | B3 | BR-06 | FR-033, FR-034, FR-035, FR-090 | eng.network, eng.l2 | 0004, 0015 | 2 | AC-2.4, AC-2.16 | F2 | Spike S1 | COVERED (MVP) |
| PB-34 | Firewalls and security gateways | B3 | BR-07 | FR-034, FR-064 | eng.network | 0004 | 2 | AC-2.1, AC-2.2, AC-2.3 | F2 | – | COVERED (MVP) |
| PB-35 | IDS and IPS | B3 | BR-07 | FR-099, FR-110 | eng.security, eng.lab | 0009, 0007 | 6, 8 | AC-6.5, AC-8.6 | F2/F3/F4 | As PB-24 | DEFERRED (Inc 6) |
| PB-36 | Servers and workstations | B3 | BR-14, BR-07 | FR-012, FR-016, FR-100 | model | 0002 | 1–3, 6 | AC-3.13, AC-6.7 | F0–F3 | Endpoint groups in Inc 6 | PARTIAL |
| PB-37 | DNS, DHCP and IPAM | B3 | BR-06 | FR-094, FR-125, FR-093 | eng.services | 0014 | 2–3, 5 | AC-2.27, AC-3.11, AC-5.4 | F0–F2 | – | PARTIAL |
| PB-38 | Identity infrastructure | B3 | BR-01, BR-07 | FR-126, FR-024 | eng.logical, eng.security | 0008, 0009 | 1, 6 | AC-1.43, AC-6.1 | F1/F3 | Full AD/Entra object model out of MVP | PARTIAL |
| PB-39 | Databases and storage | B3 | BR-05 | FR-021, FR-025, FR-038 | eng.logical, eng.temporal | 0008 | 1, 4 | AC-1.6, AC-4.1 | F1/F3 | – | PARTIAL |
| PB-40 | Virtualization and containers | B3 | BR-01 | FR-129, FR-097 | eng.logical, eng.capacity | 0008 | 1, 4 | AC-1.44, AC-4.7 | F1 | Scheduler behaviour not simulated | PARTIAL |
| PB-41 | Cloud and hybrid infrastructures | B3 | BR-15 | FR-124 | ingest, eng.network | 0004 | 3, 5 | AC-3.14, AC-5.7 | F1/F2 | F2 conditional on spike S5 | PARTIAL |
| PB-42 | Business application dependencies | B3 | BR-02 | FR-021, FR-022 | eng.logical | 0008 | 1, 3 | AC-1.6, AC-3.1 | F1/F2 | – | COVERED (MVP) |
| PB-43 | Operating system, kernel, firmware and software lifecycle management | B3 | BR-14 | FR-037, FR-050, FR-061 | eng.temporal, vuln | 0005, 0010 | 1–3 | AC-1.20, AC-3.7, AC-3.8 | F3 | – | COVERED (MVP) |
| PB-44 | Infrastructure replacement and migration | B3 | BR-03, BR-14 | FR-061, FR-067, FR-105 | changes | 0002 | 2–3 | AC-2.4, AC-2.10, AC-3.12 | F2 | – | COVERED (MVP) |
| PB-45 | Failure propagation | B3 | BR-02 | FR-030, FR-022 | eng.logical | 0008 | 1, 3 | AC-1.6, AC-3.1 | F1/F2 | – | COVERED (MVP) |
| PB-46 | Vulnerability exposure | B3 | BR-07 | FR-053, FR-054 | vuln | 0010 | 3 | AC-3.10 | F2 | – | COVERED (MVP) |
| PB-47 | Incident response | B3 | BR-17 | FR-128 | eng.security | 0009 | 6 | AC-6.9 | F3 | – | DEFERRED (Inc 6) |
| PB-48 | Disaster recovery | B3 | BR-05 | FR-038, FR-025 | eng.temporal | 0005 | 4 | AC-4.1, AC-4.2 | F3/F5 | As PB-08 | DEFERRED (Inc 4) |
| PB-49 | Professional training and custom scenarios | B3 | BR-08, BR-09 | FR-104, FR-103 | training, scenarios | 0013, 0005 | 1, 7 | AC-1.23, AC-7.1 | F1–F3 | Scenarios MVP; training Inc 7 | PARTIAL |
| PB-50 | Critical infrastructure and defensive security exercises | B3 | BR-16 | FR-127, FR-104 | model, training | 0013 | 2, 7 | AC-2.28, AC-7.5 | F2/F3 | OT protocol semantics not simulated | PARTIAL |
| PB-51 | Workbench: manual infrastructure creation | B3 | BR-01 | FR-117 | ui, changes | 0002, 0012 | 1 | AC-1.39 | F0 | – | COVERED (MVP) |
| PB-52 | Workbench: imported enterprise infrastructure | B3 | BR-01 | FR-010, FR-013 | ingest | 0002 | 1–2 | AC-1.3, AC-2.6 | F0/F2 | As PB-01 | COVERED (MVP) |
| PB-53 | Workbench: interactive device configuration | B3 | BR-02 | FR-118 | ui, eng.network | 0004 | 2 | AC-2.25 | F2 | – | COVERED (MVP) |
| PB-54 | Workbench: free experimentation | B3 | BR-02 | FR-002, FR-117 | model | 0002 | 1 | AC-1.2, AC-1.39 | – | – | COVERED (MVP) |
| PB-55 | Workbench: reproducible scenarios | B3 | BR-09, BR-10 | FR-119, FR-132 | scenarios | 0005 | 1 | AC-1.18, AC-1.37, AC-1.40 | F3 | – | COVERED (MVP) |
| PB-56 | Workbench: fault injection | B3 | BR-02 | FR-036, FR-103 | eng.temporal | 0005 | 1 | AC-1.20, AC-1.23 | F3 | – | COVERED (MVP) |
| PB-57 | Workbench: configuration changes | B3 | BR-02 | FR-123, FR-118 | eng.temporal | 0005 | 2 | AC-2.26 | F2/F3 | – | COVERED (MVP) |
| PB-58 | Workbench: snapshots and checkpoints | B3 | BR-01 | FR-001, FR-042 | model, eng.temporal | 0002, 0005 | 1 | AC-1.11, AC-1.19 | – | – | COVERED (MVP) |
| PB-59 | Workbench: rollback | B3 | BR-01 | FR-001, FR-119 | model | 0002 | 1 | AC-1.11, AC-1.19 | – | – | COVERED (MVP) |
| PB-60 | Workbench: scenario replay | B3 | BR-10 | FR-119 | scenarios | 0005 | 1 | AC-1.40 | – | – | COVERED (MVP) |
| PB-61 | Workbench: alternative infrastructure branches | B3 | BR-04 | FR-002, FR-068 | model | 0002 | 1, 3 | AC-1.2, AC-3.5 | – | – | COVERED (MVP) |
| PB-62 | Workbench: before-and-after comparisons | B3 | BR-04 | FR-005, FR-121 | model, scenarios | 0002 | 1 | AC-1.41, AC-2.10 | – | – | COVERED (MVP) |
| PB-63 | Workbench: dependency and blast radius analysis | B3 | BR-02 | FR-030, FR-031 | eng.logical | 0008 | 1 | AC-1.7 | F1 | – | COVERED (MVP) |
| PB-64 | Workbench: evidence-based troubleshooting | B3 | BR-10 | FR-122 | ui, validation | 0003 | 1–2 | AC-1.42 | – | – | COVERED (MVP) |
| PB-65 | Product identity: Simulate, Validate, Defend; simulation is first-class | B2, B3 | BR-02, BR-03, BR-07 | FR-103, FR-063, FR-053 | scenarios, validation, vuln | 0005, 0003 | 1–3 | AC-1.23, AC-1.14, AC-3.10 | – | – | COVERED (MVP) |
| PB-66 | Must not become a frontend around Batfish | B2, B3 | BR-11 | FR-106 | eng.contract | 0014, 0004 | 1 | AC-1.21 | – | Batfish is one engine behind the contract | COVERED (MVP) |

**Summary:** 66 brief requirements: 39 COVERED (MVP), 14 PARTIAL, 12 DEFERRED, 1 ADVANCED OPTIONAL, and no requirement rejected as a whole. Rejected *claims* (not requirements) are listed in §5.1. The checker recomputes these counts.

## 9. Procedure to complete D-01 when the master specification is supplied

1. Store the specification (or a controlled reference to it) in the repository, for example `docs/product/MASTER_SPECIFICATION.md`.
2. Assign `MS-xxx` IDs to every requirement statement, without paraphrasing away constraints.
3. For each MS requirement, map it to existing PB, BR and FR rows, or create new ones. Record disposition, fidelity, increment, ADRs and ACs in a new §10 table in this document, with the same columns as §8.
4. Raise a conflict record for every disagreement with an accepted direction (identity, fidelity rules, scope). Resolve it by a superseding ADR or an explicit product owner decision, never silently.
5. Re-run `scripts/check_architecture_docs.py` (it requires every MS row to resolve) and update REQUIREMENTS_TRACEABILITY §1's "Master spec ref" column.
6. Only then may D-01 change from BLOCKED.
