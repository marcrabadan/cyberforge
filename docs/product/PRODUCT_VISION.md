# Product vision

**Status:** Proposed. Revised in the corrective review to restore the product identity ([MASTER_SPEC_RECONCILIATION](../architecture/MASTER_SPEC_RECONCILIATION.md)). **Owner:** Product.

## 1. Product statement

**CyberForge is an Enterprise Infrastructure Simulation, Architecture Validation and Cyber Defence Platform.** It builds one unified, versioned model of an organization's infrastructure (network, compute, platforms, services, security controls, business services), simulates its behaviour under failures, changes and attacks at explicitly stated fidelity, and uses the same model and engines to validate architectures and changes and to strengthen cyber defence.

| Pillar | What users do | Role |
|---|---|---|
| **Simulate** | Run scenarios on their own estate: failures, maintenance, recovery, attack progression; inspect behaviour over time and across layers; explore "what if" branches | Fundamental capability; foundation for everything else |
| **Validate** | Check proposed changes and alternative architectures before execution; get verdicts with evidence and fidelity | **Primary commercial workflow** |
| **Defend** | See exposure through real reachability, catch security regressions, run attack scenarios with synthetic telemetry, test detection coverage, train teams on realistic infrastructure | Differentiating capability on the same model |

The first draft of this document reduced CyberForge to "a change-validation platform". The corrective review rejected that. Change validation is the leading commercial workflow, but it is one use of a simulation platform, not the product's boundary.

## 2. Customer problems

| # | Problem | Who | Pillar |
|---|---|---|---|
| P1 | Infrastructure changes cause outages because interactions with routing, filtering, L2 and service dependencies are not checked beforehand | Network/infra engineers, CAB | Validate, Simulate |
| P2 | Firewall and segmentation changes silently open flows (security regressions) or close required ones | Security architects | Validate, Defend |
| P3 | Nobody can show with evidence "what breaks if X fails" across layers; redundancy is assumed, not verified | Architects, resilience leads, regulators (DORA Art. 8(4)) | Simulate |
| P4 | Maintenance (patching, firmware, hardware replacement) is planned without knowing hidden dependencies or what happens if a step fails | Platform/SRE, network teams | Simulate, Validate |
| P5 | DR plans are rarely tested and only for internal consistency | Continuity leads (DORA Art. 11–12, 24–25) | Simulate |
| P6 | Capacity headroom after failures, and the cost of alternative architectures, are guessed | Architects, IT finance | Simulate, Validate |
| P7 | Security teams rehearse on generic scenarios unrelated to their topology; detection coverage is unknown | SOC leads, CISOs | Defend |
| P8 | Practical infrastructure and security skills are trained on toy labs, not on realistic enterprise topologies | Training leads, MSSPs, engineers | Defend (training) |

Evidence quality is unchanged from `docs/product-strategy.md`. No CyberForge customer data exists yet. Personas and problems are hypotheses to validate in pilots.

## 3. Target users

Network engineers and infrastructure/platform engineers (primary daily users); security architects; change managers and CAB (decision-makers); resilience and continuity leads; SOC analysts and instructors; consultants and MSSPs (channel); trainees (Increment 7).

## 4. Use cases

The eleven reference workflows UC-01…UC-11 ([ENTERPRISE_USE_CASES](ENTERPRISE_USE_CASES.md)), plus simulation-workbench use (custom scenarios) and professional training (UC-T, Increment 7).

## 5. Essential capabilities and MVP

**MVP = Increments 0–3** (MASTER_SPEC_RECONCILIATION §6; decision D-10):

| Pillar | MVP |
|---|---|
| Simulate | Unified versioned model; F1 dependency simulation (k-of-n); temporal kernel; custom scenarios; HA, reboot and firmware lifecycle; Simulation Workbench; F2 L3 network state (Batfish); L2 VLAN broadcast domains; flow-coupled service impact |
| Validate | Change sets; invariants; honest verdict aggregation; firewall and router replacement; VLAN migration; fleet patch waves; simultaneous changes; architecture comparison; SPOF (logical and network); CI integration |
| Defend | Vulnerability applicability (univers); reachability-aware exposure and exposure deltas; security policy regressions; security invariants |

**Post-MVP:** DR validation, capacity, latency and cost (Increment 4); STP, loops, DNS/DHCP behaviour, host services (Increment 5); attack scenarios, endpoint groups, synthetic telemetry, IDS/IPS coverage (Increment 6); professional training (Increment 7); emulation and isolated execution tier (Increment 8, advanced optional).

Classification of every reassessed capability: [MASTER_SPEC_RECONCILIATION §5](../architecture/MASTER_SPEC_RECONCILIATION.md).

## 5a. Long-term capability areas (one unified model)

Every area below lives in the **same** model, revisions and engine stack. None gets a separate subsystem. Entities: INFRASTRUCTURE_DOMAIN_MODEL §3.8. Dispositions: MASTER_SPEC_RECONCILIATION §8.

| Area | Simulate | Validate | Defend | First increment → full path |
|---|---|---|---|---|
| Routers and switches | F2 L3 + L2 domains; STP Inc 5; lab F4 | Replacement, VLAN migration | Policy regressions | 2 → 5 → 8 |
| Firewalls and security gateways | F2 policy/NAT | Replacement without regressions | Exposure, invariants | 2 |
| IDS and IPS | Sensor coverage | Coverage regressions | Detection logic (Sigma), Suricata in lab | 6 → 8 |
| Servers and workstations | Lifecycle F3; endpoint groups | Fleet waves | Endpoint telemetry | 1 → 3 → 6 |
| DNS, DHCP and IPAM | Dependencies, relay paths; resolution and scopes Inc 5 | IPAM conflicts | – | 2 → 3 → 5 |
| Identity infrastructure | Directory dependencies | DR ordering | Credential paths | 1 → 6 |
| Databases and storage | Quorum, replication | DR RPO/RTO | – | 1 → 4 |
| Virtualization and containers | Placement k-of-n; N+k | Capacity after failure | – | 1 → 4 |
| Cloud and hybrid | F1 import; F2 if spike S5 passes | Hybrid link SPOFs | Security groups | 3 → 5 |
| Business application dependencies | k-of-n, flow coupling | Service impact | – | 1 → 3 |
| OS/kernel/firmware/software lifecycle | Lifecycle state machines | Waves, constraints | Vulnerability applicability | 1 → 4 |
| Replacement and migration | Cutover plans | Change validation | – | 1 → 3 |
| Failure propagation | F1/F2/F3 | SPOF | – | 1 |
| Vulnerability exposure | – | Exposure deltas | Reachability-aware exposure | 0 → 3 |
| Incident response | Response actions as change sets | – | Containment rehearsal | 6 |
| Disaster recovery | Recovery procedures | RPO/RTO checks | – | 4 |
| Professional training and custom scenarios | Scenario engine | – | Exercises | 1 → 7 |
| Critical infrastructure (OT) and defensive exercises | Purdue zones, OT protocol reachability | OT invariants | OT exercises | 2 → 7 |

## 6. Differentiation

| Category | Examples | CyberForge's difference | Accept that they are better at |
|---|---|---|---|
| Network verification | Batfish (OSS), Forward Networks, IP Fabric, NetBrain | One model across network, compute, services, security and business services, with **time-based simulation**, L2, capacity, DR and defence on top; self-hosted | Collection at scale, vendor breadth, live state (CyberForge *uses* Batfish as one engine) |
| Cyber ranges / emulation | Cyberbit, SimSpace, containerlab, EVE-NG | Most questions answered without emulating anything; emulation used for bounded, high-risk subgraphs and calibration, on the same model | Full hands-on fidelity at scale |
| Exposure management | Tenable One, XM Cyber, Wiz | Exposure against configured reachability and proposed changes | Live discovery, agents |
| Service mapping / BIA | ServiceNow, Fusion | Dependencies verified against configuration and simulated over time | ITSM breadth |
| Tabletop / training | Immersive, HTB, Conducttr | Exercises run on a simulation of the customer's own estate; objectives scored against simulation state | Content libraries, facilitation |

The defensible position is the **join**: a unified multi-layer model; multi-fidelity engines behind one contract; simulation, validation and defence on the same revisions; and honesty about fidelity.

## 7. Value vs. complexity

**High value, in the MVP:** pre-change differential network analysis, invariants, VLAN migration checks, SPOF across layers, lifecycle and patch-wave simulation, exposure deltas, custom scenarios.

**Valuable, deliberately sequenced after the MVP** (not excluded): DR, capacity, latency, cost, STP and loops, DNS/DHCP behaviour, attack scenarios, endpoint groups, IDS coverage, training, the emulation and isolated-execution tier.

**Permanently out of scope** (only claims that cannot be made credibly or safely): MASTER_SPEC_RECONCILIATION §5.1.

## 8. Positions on over-reach

1. **No "live digital twin" claim.** The model is versioned and validated; it is not continuously synchronized.
2. **No undifferentiated "simulate every device and protocol".** Fidelity is per capability, vendor and engine, published in a coverage matrix. Unsupported means `UNKNOWN` or `NOT_EVALUATED`, never assumed healthy.
3. **No fabricated real-time dashboards.** Every displayed series comes from an engine run with its envelope.
4. **Timing, performance and capacity** come from declared parameters (labelled), F4 observations (indicative) or F5 measurements, never presented as computed truth.
5. **No microservice-per-domain architecture** (ADR-0001).
6. **No offensive tooling or real malware.**

## 9. Gap summary (current → target)

| Area | Current | Target | Increment |
|---|---|---|---|
| Model | Flat assets plus 5 relation types in one document | Unified typed model; manifests plus revisions | 1 |
| Simulation | Boolean dependency propagation; fixed +5 min exercise clock | Temporal kernel, scenarios, Workbench; F2 network and L2; later services, capacity, security | 1–6 |
| Change | None | Change sets, verdicts, risk acceptance | 1 |
| Network | Inventory fields only | Batfish L3, in-house L2/STP, lab calibration | 2, 5 |
| Defence | Literal version matching; authored incidents | Exposure via reachability, synthetic telemetry, detection coverage | 3, 6 |
| Training | Authored catalogue on a demo topology | Exercises on simulations of real or template estates | 7 |
| Fidelity tiers | Synthetic K8s fixtures | Lab runner (FRR, namespaces, services, microVMs) | 2 (CI), 8 |
| Trust | Mixed-revision UI; composite score | Envelope; non-bypassable aggregation | 0–1 |
| Tenancy | Application-enforced | RLS; keyed redaction; KMS | Track O |
