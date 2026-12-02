# Network simulation

**Status:** Approved (2026-12-02). **ADRs:** [0004](adr/0004-batfish-for-configuration-analysis.md), [0007](adr/0007-emulation-tier-deferred.md).

## 1. Scope

The network layer answers **steady-state, configuration-derived** questions (F2) and, optionally, observes real protocol behavior for selected subgraphs (F4). It does not predict timing, load or performance.

## 2. Technology evaluation

| Option | Type | License | Fidelity | Resource cost | Fit for change validation | Decision |
|---|---|---|---|---|---|---|
| **Batfish** | Config analysis: builds control and data plane models from vendor configs; reachability, filter search, differential analysis, failure forks | Apache 2.0 | F2, multi-vendor, coverage varies by vendor | JVM; GBs of RAM for large networks | **High.** Built for pre-change validation; no devices or licenses needed | **Adopt** as F2 engine |
| **Containerlab** | Orchestrates containerized NOS labs | BSD-3 | F4, real software | High per node (hundreds of MB to several GB); privileged Docker | Medium: real behavior, but needs images and licenses, and is slow to set up | **Adopt later** (Phase 7) for selected subgraphs and reference cases |
| **KNE** (Kubernetes Network Emulation) | Like containerlab, on Kubernetes | Apache 2.0 | F4 | High | Medium | Alternative to containerlab if emulation must run on Kubernetes. Re-evaluate in Phase 7. |
| GNS3 / EVE-NG | VM-oriented emulators with GUI | GPL / commercial (Pro) | F4 | Very high | Low for automated pipelines | Reject |
| ns-3 | Packet-level discrete-event simulator | GPLv2 | Packet-level, model-dependent | Medium to high; requires traffic models | Low: not config-driven, and calibration data unavailable | Reject (out of scope: latency and throughput) |
| OMNeT++/INET | Packet-level DES | Academic license; commercial use needs OMNEST | as ns-3 | as ns-3 | Low | Reject |
| Mininet | Linux-namespace emulation (SDN focus) | BSD | Linux forwarding, not vendor OS | Low to medium | Low for multi-vendor enterprise | Reject |
| Proprietary reachability engine | In-house | – | Whatever is built | – | Would re-implement years of Batfish vendor parsing | Reject. Build only thin checks Batfish lacks (§5). |

**Key risks of Batfish**, recorded in ADR-0004: maintenance cadence after the 2022 AWS acquisition of Intentionet must be verified at adoption; per-vendor coverage gaps; JVM memory footprint; and no built-in authentication. Mitigations: pin and vendor the image; gate on parse coverage; isolate it on an internal network; keep the adapter thin so an alternative engine can implement the same normalized result types.

## 3. Batfish integration design

### 3.1 Snapshot construction

For each revision that needs F2:

```
snapshot/
  configs/<hostname>.cfg            # redacted device configs (blob store)
  batfish/layer1_topology.json      # from Link entities (neighbors / NetBox cables / declared)
  batfish/isp_config.json           # optional: model ISP peers as border (from declared edge peers)
  hosts/<host>.json                 # optional: host models for servers whose reachability matters
  iptables/…                        # optional: Linux host filters if supplied
```

- **Snapshot key** = `sha256(revision_id + adapter_version)`. Snapshots are caches and are rebuilt on demand.
- **Candidate snapshots** for a change set reuse unchanged files. A Batfish "fork" is used for failure analysis (`deactivate_nodes`, `deactivate_interfaces`).
- **Layer-1 topology is optional but strongly recommended.** Without it, Batfish infers L3 adjacency from IP subnets, and L2/VLAN-based adjacency is not inferred. The envelope records `A-NET-L1-INFERRED`.

### 3.2 Parse coverage gate

After initialization, the adapter queries file parse status, parse warnings and init issues, and maps each unrecognized or partially recognized line to:
- the device, and
- the **stanza category** (routing, ACL/security policy, NAT, interfaces, management, other) via profile-specific line classifiers.

Unrecognized lines in **routing, security policy, NAT or interface** stanzas make dependent checks `UNKNOWN` for flows through that device. Management/other stanzas generate an informational unknown only. This gate is what makes F2 claims honest.

### 3.3 Questions used

| Check (CHANGE_VALIDATION) | Batfish capability used |
|---|---|
| Declared-flow reachability, base and candidate | `reachability` / `traceroute` with headers from `FlowRequirement` |
| Differential reachability | `differentialReachability` (base vs candidate) |
| Newly permitted / denied flows across zone pairs | `searchFilters` in differential mode per filter, plus `reachability` between zone prefixes |
| Invariants (`deny from zone A to zone B`) | `reachability` with `actions=SUCCESS` and header constraints → a witness flow means FAIL |
| Unreachable rules (shadowed) | `filterLineReachability` |
| BGP/OSPF session health | `bgpSessionStatus`, `bgpSessionCompatibility`, `ospfSessionCompatibility` |
| Route diff for critical prefixes | `routes` against a reference snapshot |
| Undefined references, unused structures | `undefinedReferences`, `unusedStructures` (F0-style lint from configs) |
| Network SPOF | Fork with deactivated node/interface, then `reachability` for declared flows |

Question names follow pybatfish at the pinned version. The adapter normalizes answers into CyberForge result types (`FlowVerdict`, `FilterDiff`, `SessionStatus`, `RouteDiff`) so no Batfish types leak into the domain or API.

### 3.4 Flow requirement → Batfish headers

`FlowRequirement(consumer, provider, proto, dst_ports)` is expanded into concrete source and destination IPs, using each consumer instance's IP addresses (or prefix when instances are unknown) and each provider instance's service address (VIP if load-balanced). Ephemeral source ports are any. Return traffic is checked with bidirectional reachability where the path traverses stateful devices.

### 3.5 Performance controls

- Base snapshots are cached per revision. Candidate snapshots share files.
- Questions are batched per run. Differential questions are restricted by header space (declared flows, zone pairs) before any all-pairs exploration.
- Per-workspace concurrency limit (default 1 Batfish job). Global Batfish pool size is set by deployment.
- Each Batfish call has a timeout. On timeout the dependent check is `UNKNOWN`, with reason `engine-timeout`.

## 4. What is computed vs. not

| Computed (F2) | Not computed |
|---|---|
| RIB/FIB from connected, static, OSPF, IS-IS, BGP (supported features) | Convergence timing, route flap, dampening dynamics |
| ACL and zone-policy decisions, NAT (supported forms) | App-ID, user-ID, URL categories, IPS signatures, dynamic objects (FQDN/EDL resolution) |
| End-to-end reachability, traceroute paths, multipath | Latency, bandwidth, congestion, QoS treatment |
| Differential results between two snapshots | Traffic volumes and load redistribution after failure |
| Behavior with deactivated nodes/interfaces | Partial failures (gray failure, packet loss), link flaps |
| Session compatibility and establishment for BGP/OSPF | Session establishment *timing*; BFD |
| L3 adjacency from VLAN/switchport config with an L1 topology | Spanning tree, MAC learning, L2 loops, storm control |

## 5. Proprietary network checks (thin, justified)

Only checks that Batfish does not provide and that use cases need:

| Check | Purpose (use case) | Fidelity | Method |
|---|---|---|---|
| `l2.vlan_path_consistency` | UC-03: VLAN allowed on all trunks between members | F0 over extracted interface data + L1 links | Graph search over trunk links per VLAN |
| `l2.native_vlan_mismatch` | UC-03 | F0 | Compare both ends of each trunk link |
| `l2.svi_without_members` | UC-03 | F0 | – |
| `interface_map.completeness` | UC-02/04: device replacement | F0 | Every addressed/linked old interface is mapped or retired |
| `ha.config_divergence` | UC-06: HA peers with differing policy | F0 / F2 | Structured diff of security/NAT stanzas between HA members |
| Existing BGP hygiene lint (`designer.hardening`) | Kept | F0 | Unchanged rules, re-homed as check plugins |

Spanning tree is not modeled. Under **D-05** (approved) it is reported as `NOT_EVALUATED` and re-evaluated after Phase 3.

## 6. Emulation tier (F4, Phase 7)

- **Purpose:** (a) produce reference cases that calibrate F2 per vendor profile; (b) optionally validate a high-risk change on a bounded subgraph (≤ 20 nodes) with real NOS images.
- **Mechanism:** the emulation runner agent receives a lab spec generated from a revision subgraph (nodes, images, configs, links). Neighbors outside the subgraph are replaced by FRR stubs that originate the routes recorded at F2. The runner starts containerlab, waits for readiness, runs probes (show commands via gNMI/CLI, ping and TCP probes between namespaces), collects observations as F5-style evidence tagged `emulated`, then destroys the lab.
- **Isolation:** dedicated host or cluster, no route to customer networks, no egress, per-lab network namespaces, hard TTL ([SECURITY_AND_ISOLATION §6](SECURITY_AND_ISOLATION.md)).
- **Licensing:** CyberForge ships no vendor images. Customers supply images they are licensed to run. Free images (SR Linux, FRR, SONiC-VS, cEOS under Arista's terms) are used for CyberForge's own reference cases.
- **Limits:** emulation timing is indicative only (virtual hardware). Results are stated as observed in emulation, never as a production prediction.
