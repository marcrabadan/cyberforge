# Network simulation

**Status:** Proposed. Revised in the corrective review: Batfish is one engine among several; L2, services, capacity and lab tier added. **ADRs:** [0004](adr/0004-batfish-for-configuration-analysis.md), [0007](adr/0007-emulation-and-isolated-execution-tier.md), [0014](adr/0014-engine-contract-and-capability-registry.md), [0015](adr/0015-in-house-layer2-engine.md).

## 1. Scope and layering

Network simulation in CyberForge is a set of engines over one model, each with a stated boundary:

| Concern | Engine | Fidelity | Increment / class |
|---|---|---|---|
| L3 control and data plane, ACL/NAT, reachability, differential | Batfish adapter | F2 | 2, core MVP |
| VLANs, trunks, L2 broadcast domains | In-house L2 engine | F2 | 2, core MVP |
| Spanning-tree steady state, loop detection | In-house L2 engine | F2 | 5, post-MVP |
| DNS/DHCP as dependencies and relay reachability | Logical + Batfish | F1/F2 | 3, core MVP |
| DNS resolution, DHCP scope semantics | Services engine | F2 | 5, post-MVP |
| Link utilization, static latency, failure-induced congestion (flow level, declared demands) | Capacity engine | F2 declared | 4, post-MVP |
| Time (failover timers, convergence parameters, maintenance) | Temporal kernel | F3 | 1, core MVP |
| Real behaviour of bounded subgraphs (protocol sessions, STP, MAC learning, storms, real DNS/DHCP, IDS) | Lab runner | F4 | 2 CI calibration; 8 advanced optional |
| Packet-level queueing, loss, jitter | External simulator adapter | declared traffic model | external integration |

## 2. Technology evaluation

| Option | Type | License | Decision |
|---|---|---|---|
| **Batfish** | Config analysis (L3, ACL, NAT, reachability, differential) | Apache 2.0 | **Adopt** as the L3 F2 engine, pending spikes S1–S5 (not yet performed) |
| **In-house L2 engine** | Deterministic L2 domains and steady-state STP | – | **Build** (small, well-defined algorithms; ADR-0015) |
| **FRRouting** | Real routing daemons | GPL-2.0 (run as separate processes or containers, not linked) | **Adopt** for calibration and lab stubs |
| **Containerlab** | Lab orchestration | BSD-3 | **Adopt** in the lab tier |
| **Linux namespaces, veth, bridge, mstpd** | Lightweight emulation fabric | GPL (kernel/userspace tools, used as-is) | **Adopt** for L2/STP calibration and service labs |
| **KNE** | K8s-based emulation | Apache 2.0 | Alternative to containerlab; re-evaluate in Increment 8 |
| **ns-3** | Packet-level DES | GPLv2 | **External integration** only (separate process, user-supplied traffic model), on demand post-Increment 8 |
| **OMNeT++/INET** | Packet-level DES | Academic; commercial needs OMNEST | Reject (licensing) |
| **GNS3 / EVE-NG** | VM emulators | GPL / commercial | Reject (GUI-oriented, heavy) |
| **Mininet** | SDN emulation | BSD | Not needed; namespaces plus containerlab cover it |

Licensing note: GPL tools are executed as separate programs in the lab tier or CI, not linked into CyberForge. The distribution and licence review is a Track O item before the lab tier ships to customers.

## 3. Batfish integration (L3)

- **Snapshot** per tenant and manifest (cache key per TARGET_ARCHITECTURE §6.3: tenant, Batfish image digest, adapter version, `manifest_id`, vendor-profile versions, redaction epochs; snapshot names are random and never reused across tenants, finding F-03): redacted configs, `layer1_topology.json` from `Link`s, optional ISP and host models. Candidates reuse unchanged files. Forks are used for failure analysis.
- **Parse-coverage gate:** unrecognized lines in routing, security-policy, NAT or interface stanzas make dependent checks `UNKNOWN`. Management or other stanzas produce informational unknowns only.
- **Questions:** reachability/traceroute (declared flows), differentialReachability, searchFilters (differential), filterLineReachability, bgpSessionStatus/Compatibility, ospfSessionCompatibility, routes (with reference snapshot), undefinedReferences/unusedStructures, fork with deactivated nodes or interfaces. Names follow pybatfish at the pinned version, and S1 verifies availability.
- **Normalization:** `FlowVerdict`, `PathTrace`, `FilterDiff`, `SessionStatus`, `RouteDiff`. No Batfish types leak.
- **Performance:** cache by manifest; batch questions; restrict header space before any all-pairs search; per-workspace concurrency; timeouts and engine failures produce `NOT_EVALUATED (engine-failure)` for the affected checks, never `PASS`; `UNKNOWN` is reserved for uninterpretable input (SIMULATION_FIDELITY §5.2.1). No sizing figures are published until S2 and Track O-5 measure them.
- **Without L1 topology:** adjacency is inferred from subnets (assumption `A-NET-L1-INFERRED`), and the L2 engine reports `NOT_EVALUATED` for domain checks.

## 4. Layer 2 (in-house engine, ADR-0015)

**MVP (Increment 2): VLAN configuration and broadcast domains.** Inputs: per-interface L2 configuration (from Batfish-parsed structures where exposed, otherwise profile extractors; spike S3 verifies this), `Link`s and LAGs. Outputs: `L2Domain` per VLAN (member interfaces, SVIs, devices), plus checks:

| Check | Meaning |
|---|---|
| `l2.vlan_path_consistency` | VLAN carried on every trunk on the paths between its members |
| `l2.native_vlan_mismatch` | Different native VLANs on the two ends of a trunk |
| `l2.svi_without_members` | SVI with no active member ports in its VLAN |
| `l2.domain_split` | A change splits a VLAN's broadcast domain (witness: the cut link or trunk) |

MAC learning is assumed complete (`A-L2-LEARNED`).

**Post-MVP (Increment 5): spanning tree and loops.** Compute steady-state root bridge and port roles and states per STP instance (802.1D, RSTP, MSTP per region and instance, PVST+ per VLAN) from configured priorities and costs (pathcost-method defaults per profile). Loop detection: a cycle in a VLAN's active forwarding topology after STP and LAG; "if STP is disabled or misconfigured on X" variants; BPDU guard / root guard / portfast configuration lint. Calibrated against Linux bridge and `mstpd` in namespaces, with vendor deviations from documentation.

**Not modelled:** convergence timing (declared F3 parameter or F4 observation), TCN dynamics, MAC table capacity, storm magnitude, flooding load.

## 5. DNS and DHCP

| Level | Content | Increment |
|---|---|---|
| Dependency | `InfraService(dns|dhcp)` with k-of-n requirements; consumers fail when the requirement fails | 1 |
| Reachability | UDP/53 from client zones to resolvers; DHCP relay (helper address) path from client VLAN SVIs to DHCP servers (Batfish) | 3 |
| Resolution | From imported zone data and resolver configuration: does name N resolve for clients in zone Z, through which resolvers and forwarders, and what changes under failures or changes (e.g. a forwarder unreachable after a firewall change) | 5 |
| DHCP scope | Scope size vs endpoint-group counts; overlapping scopes; relay targets; failover pair consistency | 5 |
| Real execution | BIND/Unbound/Kea in namespaces with the imported data, for calibration and opt-in high-fidelity checks | 8 |

Not modelled: resolver caching timing, negative-cache effects, vendor-specific resolver quirks.

## 6. Capacity, latency and congestion (Increment 4)

- **Inputs (declared):** `TrafficDemand` rates per flow requirement or zone pair; `Link.capacity_bps`; `Link.latency_us`; per-device forwarding latency (profile default, low confidence).
- **Computation:** route demands over F2 paths (equal-cost split unless weights are declared), under normal conditions and per failure case; report utilization per link, oversubscription (> 100% or a configured threshold) and the failures that cause it. Static path latency is the sum along computed paths.
- **Compute capacity:** `RunsOn` placement with declared CPU/RAM. After host or site failure, can surviving hosts absorb the displaced workloads (N+1 / N+k)?
- **Not modelled:** queueing, loss, jitter, TCP dynamics, burstiness. These are external integrations (ns-3 adapter with a user-supplied traffic model, or F5 measurements), labelled with their inputs.

## 7. Thin proprietary checks (retained)

`interface_map.completeness` (device replacement), `ha.config_divergence` (HA peers with differing policy), the existing BGP hygiene lint (`designer.hardening`, re-homed as F0 checks), and `hardware.port_fit` (Increment 3: the replacement hardware profile accommodates mapped interfaces, speeds and media).

## 8. Lab tier (F4)

- **Increment 2 (internal):** an FRR and `linux-ns` calibration harness runs in CI and produces reference results for F2 L3 and L2 cases. It is not exposed to customers.
- **Increment 8 (advanced optional):** a customer-facing lab runner with backends `nos-container`, `frr`, `linux-ns`, `linux-service` and `microvm`. A `LabSpec` is a bounded subgraph (≤ 20 nodes by default), with outside neighbours replaced by FRR stubs originating F2-computed routes. Probes cover show-state via gNMI/CLI, ping/TCP/DNS/DHCP probes and STP state. Results are observations (`emulated:`), and labs are destroyed after the TTL.
- **Isolation:** SECURITY_AND_ISOLATION §6.
- **Limits:** timing is indicative; behaviour is that of the emulated software, not the customer's hardware; commercial NOS images are customer-licensed.
