# Infrastructure domain model

**Status:** Proposed. Revised in the corrective review: revision/manifest separation and the entities needed by the reclassified capabilities. **ADRs:** [0002](adr/0002-revision-history-and-content-manifests.md), [0008](adr/0008-typed-dependency-requirements.md), [0014](adr/0014-engine-contract-and-capability-registry.md), [0015](adr/0015-in-house-layer2-engine.md).

## 1. Design rules

1. **One unified model, many engines.** All engines (F0–F4) read the same model through `ModelView`. Engines derive results (RIBs, L2 domains, timelines) that live in runs, never in the model. Adding an engine never requires replacing the model; at most it adds entity kinds or attributes through versioned schemas.
2. **Configuration is a first-class artifact; structure is extracted.** For devices with a supported profile, the redacted configuration is authoritative for F2. Extracted entities (`Interface`, `Vlan`, `Prefix`, STP settings) carry provenance `inferred:config-extract`. On conflict, the config wins and the conflict is reported.
3. **Every fact has provenance:** `declared | imported:<adapter>:<source>@<digest> | inferred:<rule> | observed:<source>@<time> | emulated:<lab>`, stored per attribute group.
4. **Stable identity.** `entity_id` (ULID) plus a natural key per kind for import matching. For assets observed from external sources, identity follows §3.0 (corrected in Project Phase 3.1, DOM-01): source identity, not display name, matches records.
5. **Immutable content, immutable history, kept separate** (§4).
6. **Presentation is not model.** Layout lives in `views` and is excluded from manifests.
7. **Declared parameters are explicit.** Durations, demands, capacities and costs are attributes with `source` and `confidence`. Engines list each one they use in the envelope.

## 2. Entity overview

```mermaid
classDiagram
  Site o-- Location
  Location o-- Device
  Device *-- Interface
  Interface -- Link : 2 endpoints
  Interface --> Vlan
  Interface --> IpAddress
  IpAddress --> Prefix
  Prefix --> Vrf
  Device --> DeviceConfig
  Device --> VendorProfileRef
  Device --> HardwareProfileRef
  Device <|-- NetworkDevice
  Device <|-- ComputeHost
  ComputeHost o-- Workload
  ComputeHost o-- Package
  Workload o-- Package
  EndpointGroup --> Vlan
  InfraService --> Workload : realized_by
  Application --> Workload : realized_by
  BusinessService --> Application : realized_by
  Requirement --> Provider
  FlowRequirement --|> Requirement
  TrafficDemand --> FlowRequirement
  SecurityControl --> Device : applies_to
  InspectionPoint --> Interface
  DnsZone --> InfraService
  DhcpScope --> Vlan
  DataStore --> ProtectionPolicy
  RecoveryProcedure o-- RecoveryStep
  Zone o-- Prefix
```

## 3. Entities by increment

Natural keys are in **bold**. "Inc" is the increment in which the entity becomes available.

### 3.0 Asset identity (Project Phase 3.1: DOM-01)

Four identities are kept apart:

| Identity | Form | Rule |
|---|---|---|
| **Logical asset** | `asset_id` (ULID) | Stable for the life of the role (for example "Madrid edge router"). History, links, evidence and change sets reference it. |
| **Source identity** | `(source system, source instance, native id)`, for example `(netbox, madrid-dc, 101)` | The only key used to match an imported record to an asset. Two sources or two instances of one source never share a key. A record without a native id is never auto-matched; it creates a new asset queued for review (`no-native-identity`). |
| **Display name** | hostname, label, `namespace/name` | An attribute with a validity interval. Never a key. Identical names from different sources stay distinct assets and are reported as name collisions. A rename is a new interval on the same asset. |
| **Physical incarnation** | serial, chassis, interface inventory, with a validity interval | Hardware replacement is an explicit operation that closes one incarnation, opens the next and maps every linked old interface to a new one. It is refused if a linked interface is unmapped. A serial change observed without that operation is queued for review (`possible-replacement`), never applied silently. |

Consequences: replacing hardware keeps `asset_id`, links (re-pointed through the port map), history
and evidence (each item keeps the serial it was collected on). The state at any past instant can be
reconstructed. The Project Phase 2 natural key "hostname (fallback serial)" for `Device` is
superseded by this section; fixture `tests/fixtures/phase3_1/inventory_cases.json` (identity and
lifecycle cases) shows the old key merges `edge01` from Madrid and Bilbao.

### 3.1 Topology (network)

| Entity | Key attributes | Natural key | Inc |
|---|---|---|---|
| `Site`, `Location` | name, region, failure-domain tags, power feeds | **name** / **site+name** | 1 |
| `Device` (abstract) | asset_id, source identities, display name (interval), role, vendor_profile, hardware_profile, incarnations (serial, interval), location, lifecycle_state, criticality, environment, owner | **source identity** (§3.0); hostname is a display name, not a key | 1 |
| `NetworkDevice` | + config_ref, ha_group, management attrs | – | 1 (configs: 2) |
| `Interface` | device, name, kind (physical/lag/svi/loopback/tunnel), admin_state, L2 mode, access/native/allowed VLANs, lag_parent, vrf, speed (declared), STP port cost/priority (extracted, Inc 5) | **device+name** | 2 |
| `Link` | two endpoints, kind, capacity_bps (declared), latency_us (declared) | **sorted endpoint pair** | 2 |
| `Vlan` | vid, name, scope | **scope+vid** | 2 |
| `StpDomain` | mode (stp/rstp/mstp/pvst+), per-bridge priority, MST regions and instances | **scope** | 5 |
| `Vrf`, `Prefix`, `IpAddress`, `Zone` | as named; zone trust level | **vrf+cidr** etc. | 2 |
| `HaGroup` | members, mode, failover_timer (declared), session_sync | **name** | 1 |
| `HardwareProfile` | model, port inventory (count, speeds, media), supported optics, PSU redundancy | **vendor+model** | 3 |
| `InspectionPoint` | IDS/IPS sensor or inline inspection on interfaces/links; mode (tap/inline); policy ref | **device+name** | 6 |

### 3.2 Compute, endpoints and software

| Entity | Key attributes | Inc |
|---|---|---|
| `ComputeHost` | kind (physical/hypervisor/k8s-node/endpoint), os, os_version, software state per §3.2.1 (kernel and firmware are *not* single attributes), cpu/ram capacity (declared) | 1 (capacity: 4) |
| `Workload` / `VirtualMachine` / `K8sWorkload` | placement, cpu/ram demand (declared), replicas, image digest | 1 |
| `Package` | ecosystem, name, version, purl, installed_on | 1 |
| `EndpointGroup` | count, OS profile, VLAN/zone placement, controls, telemetry sources, user population | 6 (DHCP sizing: 5) |
| `HostListener` | host, proto, port, process/service (declared or imported) | 5 |
| `CompatibilityConstraint` | subject (application/workload), constraint (e.g. `kernel>=5.15`, `libssl in vers:...`), source | 4 |

### 3.2.1 Software state (Project Phase 3.1: DOM-03)

A version installed on disk is not the version running. Each software component (kernel, firmware,
OS image, package) has separate, separately sourced facts:

| Fact | Source | Meaning |
|---|---|---|
| `installed` | package database, image inventory | Versions present on disk (may be several kernels). |
| `staged` / `boot_target` | bootloader default, staged firmware slot | What the next boot will load. |
| `booted` / `active` | observation after the latest reboot (`uname -r`, `show version`) | What is running now. Without an observation after the latest reboot, `active` is `UNKNOWN`. |
| `health` | health probe after boot | `OK`, `DEGRADED`, `FAILED` or `UNKNOWN`. |
| `rollback` | fallback or A/B slot event | The device fell back to the previous image. |

- **Exposure, compatibility and upgrade checks use `active`, never `installed`.** If `active` is
  `UNKNOWN`, exposure is `UNKNOWN`, not `REMEDIATED`.
- Quorum and availability use `health`; `UNKNOWN` health is not counted as up.
- Fixture `tests/fixtures/phase3_1/inventory_cases.json` (hosts H1 – H4): a host with the fixed
  kernel installed but the old kernel running is `VULNERABLE`; the Project Phase 2 package view
  reports it `REMEDIATED`.

### 3.3 Services

| Entity | Key attributes | Inc |
|---|---|---|
| `InfraService` | kind (dns, dhcp, ntp, idp, pki, backup, monitoring, storage, lb, proxy), realized_by | 1 |
| `DnsZone`, `DnsRecordSet`, `ResolverConfig` | Imported zone data (BIND/Windows export), forwarders, conditional forwarding, client resolver assignment | 5 |
| `DhcpScope` | vlan/prefix, range size, reservations, relay (helper) addresses, servers (k-of-n) | 3 (relay paths), 5 (scope semantics) |
| `Application`, `BusinessService` | owner, tier, criticality, rto_target, rpo_target | 1 |

### 3.4 Requirements

| Requirement | F1 semantics | Coupling | Inc |
|---|---|---|---|
| `RunsOn(consumer, hosts, k=1)` | up iff ≥ k hosts up | compute capacity (Inc 4) | 1 |
| `AttachedTo(consumer, vlan/segment)` | up iff the attachment is up | L2 domain (Inc 2) | 1 |
| `Requires(consumer, providers, k)` | up iff ≥ k providers up | – | 1 |
| `FlowRequirement(consumer, provider, proto, ports, k)` | as `Requires`, gated by flow verdicts | F2 reachability (Inc 3) | 3 |
| `TrafficDemand(flow requirement or zone pair, rate_bps)` | – | capacity engine (Inc 4) | 4 |
| `ContextLink(a, b)` | none | – | 1 |

### 3.5 Security, exposure and identity

`SecurityControl` (Inc 1), `Advisory` (Inc 0/3), derived `Finding` and `Exposure` (run-scoped, Inc 3), `Account`/`Group`/`Privilege`/`Session` (Inc 6), `InspectionPoint` (Inc 6).

### 3.6 Continuity and cost

`DataStore`, `ProtectionPolicy`, `RecoveryProcedure`, `RecoveryStep`, `RestoreEvidence` (Inc 4). `CostAttribute(entity, kind: capex|opex|license, amount, currency, period, source)` (Inc 4, always declared).

### 3.7 Training (Increment 7)

`Exercise` (scenario ref, objectives as checks on simulation state, roles, injects), `ExerciseRun`, `CompetencyRecord`. These reuse the frozen `collaboration`/`learning` structures, migrated to workspace scope.

### 3.8 Long-term capability areas (Project Phase 2 finalization, F-17)

All additions are **new entity kinds or attributes in the same unified model**, under versioned schemas. None introduces a separate model, store or identity scheme.

| Area | Entities / attributes | Engines | Earliest increment | Notes |
|---|---|---|---|---|
| **Cloud and hybrid** | `CloudAccount`, `Vpc` (VNet), `CloudSubnet` (→ `Prefix`), `SecurityGroup`/`NetworkAcl` (→ policy), `CloudRouteTable`, `CloudGateway` (IGW/NAT/VPN/TGW), `HybridLink` (VPN/Direct Connect ↔ on-prem `Interface`) | F1 placement; F2 via Batfish where its cloud support applies (AWS VPC configuration support is documented by Batfish; to be verified in spike S5); Terraform plan import | 3 (F1/import), post-MVP (F2 cloud) | Azure/GCP F2 support not assumed; `NOT_EVALUATED` until an engine covers it |
| **IPAM** | `Prefix` utilization, `IpAddress` assignment, `DhcpScope`, reservations | F0 overlap/conflict/duplicate detection; DHCP sizing (Inc 5) | 2 | NetBox/Nautobot import (FR-015) |
| **Identity infrastructure** | `DirectoryDomain`, domain controllers as `InfraService(kind=idp)` with k-of-n, `DirectoryTrust`, `Account`/`Group`/`Privilege`/`Session` (Inc 6) | F1 (authentication dependencies, DR ordering); security engine (credential paths) | 1 (dependency), 6 (identity graph) | Full AD/Entra object modelling out of MVP |
| **Databases and storage** | `DataStore`, `StoragePool`, replication group as `Requires(k)` quorum, `ProtectionPolicy` | F1 (quorum), F3 (failover, DR), capacity (Inc 4) | 1, 4 | |
| **Virtualization and containers** | `ComputeHost(kind=hypervisor|k8s-node)`, `Cluster` (HA admission policy, declared), `VirtualMachine`, `K8sWorkload` (replicas, anti-affinity declared) | F1 placement (k-of-n), compute N+k (Inc 4) | 1, 4 | Scheduler behaviour approximated as declared placement plus N+k; no scheduler simulation |
| **OT / critical infrastructure** | `Zone.level` (Purdue level 0–5), `OtDevice` (role: PLC/RTU/HMI/historian/SIS), `OtProtocol` attribute on flows (Modbus/TCP 502, DNP3 20000, IEC 60870-5-104 2404, OPC UA 4840, …), `safety_critical` flag | F1, F2 (zone-to-zone reachability by protocol port), security scenarios (Inc 6), training templates (Inc 7) | 2 (reachability), 6–7 | OT protocol semantics (function codes) not simulated; real OT protocol labs are ADVANCED OPTIONAL (Inc 8) |
| **Incident response** | `ResponseAction` (contain host, block flow, disable account, isolate segment, restore) expressed as change-set ops applied inside security scenarios; `IncidentTimeline` from the causal event log | Security engine, kernel, change sets | 6 | Used for response playbooks and training |
| **Lifecycle management** | `Package`, OS/kernel/firmware versions, `HardwareProfile`, `CompatibilityConstraint`, lifecycle states | VLN, temporal | 1–4 | |

## 4. Manifests, revisions, branches, change sets

Corrected per the Codex review and [ADR-0002](adr/0002-revision-history-and-content-manifests.md):

| Concept | Identity | Content | Mutability |
|---|---|---|---|
| **Entity version** | `content_hash = sha256(canonical body)` | One entity's body | Immutable, deduplicated |
| **Manifest** | `manifest_id = sha256(canonical sorted list of (entity_id, content_hash))` | The whole model's content | Immutable, deduplicated |
| **Revision** | `revision_id` (ULID) and `revision_digest = sha256(manifest_id ‖ sorted parent digests ‖ change_set_id ‖ author ‖ created_at)` | Pointer to one manifest, plus parents, author, time, change set | Immutable; parents always pre-exist (acyclic) |
| **Branch** | name | Pointer to a `revision_id` | CAS updates |
| **Change set** | `change_set_id` | Typed ops against a base `revision_id` | Ops immutable once submitted |

**Rules.**
- The **no-op rule**: if the materialized manifest equals the base revision's manifest, no revision is created (`empty-change-set`).
- **Return to earlier content** creates a new revision pointing to the earlier manifest. Example: A → B → A gives revisions r1(mA), r2(mB, parent r1), r3(mA, parent r2). There are two manifests, and the history is linear and acyclic.
- **Equality questions** ("is this the same model?") compare `manifest_id`. **History questions** ("what was approved, by whom, after what?") use `revision_id` and `revision_digest`.
- **Whole-revision validation** runs on every prospective manifest before a revision can be created: referential integrity, placement rules (existing `placement_errors`, Tarjan), requirement arity, interface/link consistency, VLAN ranges, schema versions.

## 5. Persistence mapping

See [TARGET_ARCHITECTURE §6](TARGET_ARCHITECTURE.md). Bodies are JSONB validated by versioned JSON Schemas (`schemas/entities/<kind>.v<N>.json`), with upcasters applied at read.

**Size envelope (targets, not measured; validation in Track O-5):** 50,000 entities and 200,000 requirements per manifest; 2,000 config-bearing devices for F2; endpoint populations modelled as groups (no per-seat entities).

## 6. Mapping from the current model

| Current | Target |
|---|---|
| `asset` types | `firewall/router/switch/load_balancer` → `NetworkDevice`; `server/hypervisor/kubernetes_node` → `ComputeHost`; `virtual_machine` → `VirtualMachine`; `kubernetes_cluster` → `InfraService(k8s-platform)`; `database/message_queue/cache/identity/dns/storage` → `InfraService` (+ `DataStore` for database/storage); `application/service` → `Application`; `pc` → `ComputeHost(kind=endpoint)` (or `EndpointGroup` count 1 from Inc 6); `ot_device` → `Device(role=ot)`; `network_segment` → `Vlan` + `Prefix`; `other` → `Device(role=other)` |
| `ip_address`, `vlan` | Synthetic `Interface` + `IpAddress` + `Vlan`, provenance `inferred:legacy-migration` |
| `attributes` | Attributes on the new entity (`bgp_peers` stays a declared attribute until configs exist) |
| `depends_on` (no group) | `Requires(k=all)` |
| relation + group | `Requires`/`RunsOn` with group members as providers, k=1 |
| `connects_to`, `hosts` | `ContextLink` |
| `controls` | `SecurityControl` |
| `snapshots[id]` | One **revision** per snapshot (linear chain in creation order), each pointing to a deduplicated **manifest**; legacy ID kept as alias |
| `components` | `Package` |
| `advisories` | `Advisory` with exact `vers:` ranges; unconvertible entries flagged |

F1 semantics are preserved exactly (equivalence check in [MIGRATION_STRATEGY §3](../roadmap/MIGRATION_STRATEGY.md)).
