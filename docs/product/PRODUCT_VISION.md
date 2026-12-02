# Product vision

**Status:** Approved (2026-12-02). **Owner:** Product. **Depends on:** [AUDIT_REVIEW](../architecture/AUDIT_REVIEW.md), [SIMULATION_FIDELITY](../architecture/SIMULATION_FIDELITY.md).

## 1. One-sentence product

**CyberForge is a self-hostable change-validation platform for enterprise infrastructure. It imports an organization's real network configurations, compute fleet and service dependencies, then tells an engineer, before the change window, what a proposed change will break, what it will newly expose, and how sure that answer is.**

Cyber defence capabilities (exposure analysis, compromise scenarios, synthetic telemetry) are built **on the same model** and are secondary. They are not a separate laboratory product.

## 2. Customer problems (ranked by evidence and value)

| # | Problem | Who feels it | Evidence quality |
|---|---|---|---|
| P1 | Infrastructure changes fail or cause unplanned outages because their interaction with routing, filtering and service dependencies is not checked before the window. | Network/infra engineers, change managers | Strong industry consensus. Configuration change is a leading cause of outages, and the Batfish authors' SIGCOMM'23 retrospective describes production use of pre-change validation. No CyberForge customer data. |
| P2 | Firewall and segmentation changes silently open flows (security regressions) or close required ones (availability regressions). | Security architects, firewall admins | Strong. This is why differential ACL analysis tools exist. |
| P3 | Nobody can answer "what breaks if X fails?" with evidence. CMDB relationships are incomplete, and redundancy is assumed rather than verified. | Architects, resilience leads, auditors (DORA Art. 8(4)) | Strong regulatory driver (see `docs/product-strategy.md` §2). |
| P4 | Fleet maintenance (kernel or firmware updates) is planned in spreadsheets. Wave plans break redundancy because hidden dependencies are unknown. | Platform/SRE teams | Moderate (inferred from practice). |
| P5 | DR plans are tested rarely and only for internal consistency. Teams cannot see whether declared RPO/RTO are achievable given backup intervals and recovery ordering. | Continuity leads, regulators (DORA Art. 11–12, 24–25) | Strong regulatory driver. |
| P6 | Security teams rehearse on generic scenarios unrelated to their topology, so exercises "build false confidence". | SOC leads, CISOs | Weak to moderate (practitioner quotes in `docs/product-strategy.md`). |

## 3. Target users

| Persona | Primary job | What they need from CyberForge |
|---|---|---|
| **Network engineer** (primary user) | Plan and execute router, switch and firewall changes | Config import, differential reachability, a policy regression report and a cutover impact window |
| **Infrastructure/platform engineer** (primary user) | Fleet patching, host lifecycle, virtualization | Wave planning that respects redundancy, plus outage windows |
| **Security architect** | Segmentation and exposure | Invariants ("zone A never reaches zone B"), newly permitted flows, reachability-aware vulnerability exposure |
| **Change manager / CAB** (decision-maker) | Approve or reject changes | A one-page validation verdict with fidelity, unknowns and an evidence link |
| **Resilience / continuity lead** | SPOF and DR assurance | SPOF inventory, DR plan validation against RTO/RPO, and an evidence pack |
| **SOC lead** (secondary) | Investigation readiness | Topology-faithful compromise scenarios and synthetic telemetry for practice and detection testing |
| **Consultant / MSSP** (channel) | Deliver the above for clients | Multi-tenant workspaces and repeatable analysis templates |

## 4. Primary enterprise use cases

The eleven reference workflows in [ENTERPRISE_USE_CASES](ENTERPRISE_USE_CASES.md) (UC-01…UC-11) are the acceptance scope of this product. They group into three outcomes:

1. **Validate a change** (UC-02, 03, 04, 05, 06, 11): a candidate revision is checked against the baseline and invariants, and a verdict is returned.
2. **Understand resilience** (UC-08, 09, 10): find SPOFs, compare architectures, check DR plans.
3. **Practise defence on the real model** (UC-07): synthetic compromise and telemetry derived from the modeled estate.

UC-01 (import) is the prerequisite for all of them.

## 5. Essential capabilities

| Capability | Why it is essential | Phase |
|---|---|---|
| Versioned infrastructure model with branches and change sets | Validation needs a baseline, a candidate and a diff | 1 |
| Import from configs, NetBox/Nautobot, CMDB CSV, IaC, Ansible facts | Hand-built models do not scale and drift immediately | 1–2 |
| Configuration-derived network analysis (routing, ACL, NAT, reachability, differential) | The core of UC-02/03/04 | 2 |
| Typed dependencies, including flow requirements (k-of-n, "needs TCP/443 to X") | Connects network changes to business-service impact | 3 |
| Invariants and a policy-as-checks engine | Lets organizations encode "never" rules once and gate every change | 1 (logical), 2 (network) |
| Temporal execution simulation for change plans | Outage windows, rolling patching, failover timers | 4 |
| Vulnerability applicability with correct version semantics | Fleet patching and exposure | 0 (fix), 4, 6 |
| Result envelope stating fidelity, assumptions and unknowns | Credibility and safe use in approvals | 0 |
| CI/CLI integration (submit a change set, get a verdict and exit code) | Change validation must sit in existing pipelines | 2 |
| Evidence export (report and machine-readable results) | CAB and auditors | 1 |

## 6. Differentiation

| Category | Representative tools | What CyberForge does that they do not | What they do better (accept it) |
|---|---|---|---|
| Config analysis / network verification | Batfish (OSS), Forward Networks, IP Fabric, NetBrain | Couples network verification with **service dependencies, compute fleet, DR and temporal change plans** in one model. Runs self-hosted on modest hardware. | Collection at scale, vendor breadth, operational state. CyberForge *uses* Batfish rather than competing with it. |
| Cyber ranges / emulation | Cyberbit, SimSpace, containerlab, EVE-NG | Answers most questions without emulating anything (F1–F3, in seconds to minutes) and escalates to emulation only for selected subgraphs | Packet and protocol fidelity, hands-on exercises |
| Exposure management | Tenable One, XM Cyber, Wiz | Exposure evaluated against **configured** reachability and **proposed** changes | Live discovery, agent telemetry, scale |
| Service mapping / BIA | ServiceNow, Fusion | Verifies dependencies against configuration and simulates change and failure | Enterprise workflow, CMDB breadth |
| Tabletop platforms | Immersive, HTB, Conducttr | Scenarios derived from the customer's model state | Content libraries, facilitation |

**The defensible position is the join between them:** one versioned model across network, compute, services and security controls; multi-fidelity engines that state their limits; and a change-set workflow. None of the individual engines is unique, and the specification does not pretend otherwise.

## 7. Value vs. complexity

**Genuine business value:** pre-change differential reachability and policy regression; invariants gating every change; SPOF detection that includes network paths; fleet wave planning; DR plan consistency against RTO/RPO; an approval-ready report stating fidelity.

**Complexity that does not pay for itself (excluded or deferred):**

| Excluded item | Reason |
|---|---|
| Packet-level discrete-event network simulation (ns-3/OMNeT++) of customer estates | Requires traffic matrices and calibration that customers do not have. Results would be precise but not accurate. Licensing (OMNeT++ commercial) and modeling cost are high. |
| Emulating whole enterprise estates | Vendor image licensing, resource cost (GBs of RAM per NOS), and most questions are answered at F2. F4 is limited to selected subgraphs (Phase 7). |
| Live changes to production devices (push config) | Different trust class, liability and approval model. CyberForge validates; existing automation (Ansible, NSO) executes. |
| Active network discovery/scanning | Commodity tools exist (runZero, NetBox discovery, SuzieQ). Import their output instead. |
| Real malware or exploit execution | Safety and isolation burden. Synthetic, state-derived telemetry covers the defensive use case (Phase 6). |
| Compliance framework certification views | Illustrative mappings create liability. Export evidence; let GRC tools map it. |
| AI mentor / generated scenarios in core flows | Not needed by any use case. Data egress risk. Off by default (D-06). |
| Growing an authored incident catalogue | Content treadmill disconnected from the model. Frozen. |
| Throughput/latency/QoS prediction | No credible input data. Reported as `NOT_EVALUATED`. |

## 8. Challenges to the master specification

The master specification was not available to this review. Under decision **D-01** (approved), these positions are binding, and any later reconciliation must address them explicitly:

1. **"Digital twin" claims.** CyberForge will not claim to be a digital twin. A twin implies continuous synchronization with observed state and behavioral fidelity, and the product provides neither at enterprise scale. Use "validated model" and state the fidelity level.
2. **"Simulate every device and protocol".** Unrealistic. Fidelity is per capability and per vendor, published in a coverage matrix, and unsupported constructs become `UNKNOWN`, never assumed healthy ([SIMULATION_FIDELITY](../architecture/SIMULATION_FIDELITY.md)).
3. **Real-time telemetry dashboards.** Simulated runs produce event streams and results, not live dashboards of fabricated metrics. Any time-series shown must come from an engine run with its envelope.
4. **Predicting convergence time, latency, throughput, MTTR.** Only as declared assumptions entered into the temporal engine (F3), labeled as such. Never presented as measured.
5. **Microservice-per-domain architecture.** Rejected ([ADR-0001](../architecture/adr/0001-modular-monolith-with-workers.md)).
6. **Offensive capabilities (red-team automation, exploit execution).** Out of scope.
7. **Gamification, leaderboards, broad training catalogs.** Out of scope for the core product. Existing features are frozen.

## 9. Gap summary (current → target)

| Area | Current (evidence: [AUDIT_REVIEW](../architecture/AUDIT_REVIEW.md)) | Target | Phase |
|---|---|---|---|
| Model | Flat assets + 5 relation types in one JSON document | Typed entities (devices, interfaces, links, VLANs, prefixes, services, flows, controls), immutable revisions | 1 |
| Change | None | Change sets, branches, diffs, approval states | 1 |
| Network | Inventory fields only | Config-derived routing, ACL, NAT, reachability, differential (Batfish) | 2 |
| Service impact | Boolean any-of propagation | k-of-n plus flow requirements evaluated against network results | 3 |
| Time | Fixed +5 min increments in exercises | Deterministic event kernel for plans and failures | 4 |
| Vulnerability | Literal version match, precedence bug | Ecosystem-aware ranges; exposure joined with reachability | 0, 6 |
| DR | Failed-ID checkpoints | RTO/RPO plan validation plus imported restore evidence | 5 |
| Security scenarios | Authored timelines with contradictory events | State-derived synthetic OCSF telemetry | 6 |
| Trust | Mixed-revision UI; composite score | Result envelope everywhere; no composite score | 0 |
| Tenancy | Application-enforced only | PostgreSQL RLS, config redaction, encryption | Track O |
