# Infrastructure domain model

**Status:** Approved (2026-12-02). **ADRs:** [0002](adr/0002-immutable-model-revisions-and-change-sets.md), [0008](adr/0008-typed-dependency-requirements.md).

## 1. Design rules

1. **One model, several engines.** The same entities serve F0–F3 engines. Engines may derive data (e.g. Batfish derives RIBs from configs) but never own facts. Derived data lives in analysis runs, not in the model.
2. **Configuration is a first-class artifact, structure is extracted.** For devices with a supported vendor profile, the raw (redacted) configuration is authoritative for L3/security behavior. Structured entities (`Interface`, `Vlan`, `Prefix`) are *extracted* from it, with provenance `inferred:config-extract`, for display, linking and F1 analysis. On conflict, the config wins for F2 and the conflict is reported.
3. **Every fact has provenance.** `declared | imported:<adapter>:<source>@<digest> | inferred:<rule> | observed:<source>@<time>`. Provenance is stored per attribute group, not per entity only.
4. **Stable identity.** Entities have a workspace-unique `entity_id` (ULID) and a **natural key** per kind (below) used to match imports. IDs survive renames; natural keys detect duplicates.
5. **Immutable versions.** Entity bodies are content-addressed. A revision is a manifest of `(entity_id → content_hash)`.
6. **Presentation is not model.** Layout and colors live in a separate `views` table keyed by workspace and are not part of revision hashes. Today's `designer.revision` includes layout, which this rule corrects.

## 2. Entity overview

```mermaid
classDiagram
  Site "1" o-- "*" Location
  Location "1" o-- "*" Device
  Device "1" *-- "*" Interface
  Interface "*" -- "*" Link : endpoints (2)
  Interface "*" --> "0..1" Vlan : access/trunk
  Interface "*" --> "*" IpAddress
  IpAddress "*" --> "1" Prefix
  Prefix "*" --> "0..1" Vrf
  Device "1" --> "0..1" DeviceConfig
  Device "1" --> "1" VendorProfileRef
  Device <|-- NetworkDevice
  Device <|-- ComputeHost
  ComputeHost "1" o-- "*" Workload : runs_on
  Workload <|-- VirtualMachine
  Workload <|-- Container
  ComputeHost "1" o-- "*" Package
  Workload "1" o-- "*" Package
  InfraService "*" --> "*" Workload : realized_by
  Application "*" --> "*" Workload : realized_by
  BusinessService "*" --> "*" Application : realized_by
  Requirement "*" --> "1" Consumer
  Requirement "*" --> "*" Provider
  FlowRequirement --|> Requirement
  SecurityControl "*" --> "*" Device : applies_to
  DataStore "1" --> "*" ProtectionPolicy
  RecoveryProcedure "1" o-- "*" RecoveryStep
  Zone "1" o-- "*" Prefix
```

## 3. Entities

Natural keys are in **bold**. "Src" lists where the entity normally comes from.

### 3.1 Physical and logical topology

| Entity | Key attributes | Natural key | Src |
|---|---|---|---|
| `Site` | name, region, failure_domain tags | **name** | declared, NetBox |
| `Location` | site, rack/room, power_feed, failure_domain tags | **site+name** | declared, NetBox |
| `Device` (abstract) | hostname, role, vendor_profile, serial, location, lifecycle_state, criticality(1–5), environment, owner | **hostname** (fallback serial) | all |
| `NetworkDevice` | + config_ref, management_plane attrs, ha_group | – | configs, NetBox |
| `ComputeHost` | + kind (physical/hypervisor/k8s-node), os, os_version, kernel, firmware | – | CMDB, Ansible facts |
| `Interface` | device, name, kind (physical/lag/svi/loopback/tunnel), admin_state, mode (access/trunk/routed), access_vlan, allowed_vlans, lag_parent, vrf | **device+name** | configs (inferred), NetBox |
| `Link` | two interface endpoints, kind (physical/logical), capacity (declared, informational) | **sorted endpoint pair** | neighbors (LLDP/CDP), NetBox cables, declared |
| `Vlan` | vid, name, scope (site/domain) | **scope+vid** | configs, NetBox |
| `Vrf` | name, route distinguisher | **device-scope+name** or global | configs |
| `Prefix` | cidr, vrf, zone, role | **vrf+cidr** | configs, IPAM |
| `IpAddress` | address/len, interface, prefix | **vrf+address** | configs, IPAM |
| `Zone` | name, trust_level (untrusted/dmz/internal/restricted), member prefixes and/or firewall zone names | **name** | declared, firewall configs |
| `HaGroup` | members, mode (active_passive/active_active/k_of_n), failover_timer (declared), session_sync | **name** | configs, declared |

### 3.2 Compute and workloads

| Entity | Key attributes | Natural key |
|---|---|---|
| `Workload` (abstract) | name, host placement (`runs_on` requirement), criticality, environment | **platform+name** |
| `VirtualMachine` | + hypervisor/cluster, vcpu/ram (informational) | |
| `Container` / `K8sWorkload` | + namespace, kind, replicas (declared), image + digest | **cluster/ns/kind/name** |
| `Package` | ecosystem (deb/rpm/pypi/npm/maven/…), name, version, purl, installed_on | **owner+purl** |

### 3.3 Services

| Entity | Key attributes |
|---|---|
| `InfraService` | kind (dns, dhcp, ntp, idp, pki, backup, monitoring, storage, lb, proxy), realized_by workloads/devices |
| `Application` | name, owner, tier, realized_by |
| `BusinessService` | name, owner, criticality, `rto_target`, `rpo_target`, consumers (user populations as zones) |

### 3.4 Requirements (dependencies)

The existing five relation types are replaced by **typed requirements** ([ADR-0008](adr/0008-typed-dependency-requirements.md)):

| Requirement | Semantics (F1) | F2 coupling |
|---|---|---|
| `RunsOn(consumer, host_set, k=1)` | Consumer is up iff ≥ k hosts in the set are up (replaces `runs_on`, redundancy group) | – |
| `AttachedTo(consumer, segment/vlan)` | Consumer is up only if the attachment segment is up (replaces `attached_to`) | VLAN/L3 reachability from configs |
| `Requires(consumer, providers, k)` | Up iff ≥ k providers up. k = |providers| → mandatory (all), k = 1 → any-of. Replaces `depends_on` + group. | – |
| `FlowRequirement(consumer, provider, proto, dst_ports, direction, k)` | As `Requires`, **and** additionally the flow must be permitted and routed between at least k (consumer instance, provider instance) pairs | Evaluated by NET reachability; result is fed into the F1 solver as an edge availability term |
| `ContextLink(a, b)` | No failure semantics (replaces `connects_to`, `hosts`) | – |

Each requirement carries a `criticality` (`required` / `degraded-if-missing`), so partial degradation is expressible. Capacity-based degradation is out of scope (F-matrix).

### 3.5 Security and exposure

| Entity | Key attributes |
|---|---|
| `SecurityControl` | kind (edr, mfa, firewall_policy, segmentation, backup_immutability, logging, waf, pam), applies_to, state (`present`/`absent`/`unknown`), evidence refs. Replaces the `controls` map and framework views. |
| `Advisory` | id, aliases, affected ranges per ecosystem (`univers` VERS strings), fixed versions, severity, KEV, EPSS, source, retrieved_at |
| `Finding` (derived, run-scoped) | package/asset, advisory, applicability status (`affected`/`not_affected`/`fixed`/`unknown`), basis, provenance of each observation |
| `Exposure` (derived, run-scoped) | finding + reachable-from zones (from F2) |

### 3.6 Identity (Phase 6, minimal)

`Account` (directory, name, kind: user/service/admin), `Group`, `Privilege(account|group → host|service, level)`, `Session(account → host, declared)`. These enable credential-based adversary step preconditions. Full AD/Entra modeling is out of scope.

### 3.7 Continuity (Phase 5)

| Entity | Key attributes |
|---|---|
| `DataStore` | name, kind, realized_by, data_classification |
| `ProtectionPolicy` | datastore, method (snapshot/backup/sync-replication/async-replication), interval, declared_lag, retention, copy_location (site/failure domain), immutable flag |
| `RecoveryProcedure` | business_service, steps |
| `RecoveryStep` | action, target entity, duration (declared), prerequisites (requirements that must be up), parallel_group |
| `RestoreEvidence` (F5) | datastore, performed_at, marker_verified, duration, actor, attachment |

## 4. Revisions, branches and change sets

- `Revision`: manifest of `entity_id → content_hash`, plus `parents` (one for linear history, two for a merge). `id = sha256(canonical manifest)`, so identical content gives an identical revision ID.
- `Branch`: `main` is the "accepted current estate". Proposal branches hold candidate designs.
- `ChangeSet`: typed operations ([CHANGE_VALIDATION §2](CHANGE_VALIDATION.md)). Applying one to its base yields a candidate revision.
- **Whole-revision validation** runs on every prospective revision before it can be referenced: referential integrity, placement rules (the existing `placement_errors` and Tarjan cycle detection), requirement arity, interface/link consistency, VLAN range, and vendor-profile schema. This single validator closes audit A5 (D1) by construction.

## 5. Persistence mapping

See [TARGET_ARCHITECTURE §5](TARGET_ARCHITECTURE.md). Entity bodies are JSONB validated by versioned JSON Schemas (`schemas/entities/<kind>.v<N>.json`). Schema evolution: a new schema version plus an **upcaster** applied at read for older bodies. Bodies are never rewritten in place.

**Size envelope (NFR-03, to be validated in Track O):** 50,000 entities and 200,000 requirements per revision. 2,000 devices with configs per revision for F2.

## 6. Mapping from the current model

| Current | Target |
|---|---|
| `asset` (21 types) | `Device` subtype, `Workload` subtype, `InfraService`, `Application` or `DataStore` by type: `firewall/router/switch/load_balancer` → `NetworkDevice`; `server/hypervisor/kubernetes_node` → `ComputeHost`; `virtual_machine` → `VirtualMachine`; `kubernetes_cluster` → `InfraService(kind=k8s-platform)` + hosts; `database/message_queue/cache/identity/dns/storage` → `InfraService` (+ `DataStore` for database/storage); `application/service` → `Application`; `pc` → `ComputeHost(role=endpoint)`; `ot_device` → `Device(role=ot)`; `network_segment` → `Vlan` + `Prefix`; `other` → `Device(role=other)` |
| `asset.ip_address`, `vlan` | `Interface` (synthetic `eth0` when unknown) + `IpAddress` + `Vlan`, provenance `inferred:legacy-migration` |
| `asset.attributes` | Attributes on the new entity. `bgp_peers` stay as declared attributes (F0 lint) until configs exist. |
| `depends_on` (no group) | `Requires(k=all)`, one requirement per (consumer, provider) |
| `depends_on`/`runs_on`/`attached_to` + group | `Requires`/`RunsOn` with providers = group members, k=1 |
| `connects_to`, `hosts` | `ContextLink` |
| `controls[asset][key]` | `SecurityControl(kind=key, state)` |
| `snapshots[id]` | `Revision` (legacy snapshot ID kept as alias) |
| `components` | `Package` |
| `advisories` | `Advisory` with `affected_version` converted to `vers:<ecosystem>/=<v>`; unconvertible strings flagged |

The mapping preserves F1 semantics exactly. Legacy graphs evaluated before and after migration must produce identical affected sets ([MIGRATION_STRATEGY §3](../roadmap/MIGRATION_STRATEGY.md)).
