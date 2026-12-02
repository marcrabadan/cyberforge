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

Network engineers and infrastructure/platform engineers (primary daily users); security architects; change managers and CAB (decision-makers); resilience and continuity leads; SOC analysts and instructors; consultants and MSSPs (channel); trainees (Phase 7).

## 4. Use cases

The eleven reference workflows UC-01…UC-11 ([ENTERPRISE_USE_CASES](ENTERPRISE_USE_CASES.md)), plus simulation-workbench use (custom scenarios) and professional training (UC-T, Phase 7).

## 5. Essential capabilities and MVP

**MVP = Phases 0–3** (MASTER_SPEC_RECONCILIATION §6; decision D-10):

| Pillar | MVP |
|---|---|
| Simulate | Unified versioned model; F1 dependency simulation (k-of-n); temporal kernel; custom scenarios; HA, reboot and firmware lifecycle; Simulation Workbench; F2 L3 network state (Batfish); L2 VLAN broadcast domains; flow-coupled service impact |
| Validate | Change sets; invariants; honest verdict aggregation; firewall and router replacement; VLAN migration; fleet patch waves; simultaneous changes; architecture comparison; SPOF (logical and network); CI integration |
| Defend | Vulnerability applicability (univers); reachability-aware exposure and exposure deltas; security policy regressions; security invariants |

**Post-MVP:** DR validation, capacity, latency and cost (Phase 4); STP, loops, DNS/DHCP behaviour, host services (Phase 5); attack scenarios, endpoint groups, synthetic telemetry, IDS/IPS coverage (Phase 6); professional training (Phase 7); emulation and isolated execution tier (Phase 8, advanced optional).

Classification of every reassessed capability: [MASTER_SPEC_RECONCILIATION §5](../architecture/MASTER_SPEC_RECONCILIATION.md).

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

| Area | Current | Target | Phase |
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
