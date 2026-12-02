# Device capability model and vendor profiles

**Status:** Approved (2026-12-02). **Related:** [INFRASTRUCTURE_DOMAIN_MODEL](INFRASTRUCTURE_DOMAIN_MODEL.md), [SIMULATION_FIDELITY](SIMULATION_FIDELITY.md), [NETWORK_SIMULATION](NETWORK_SIMULATION.md).

## 1. Problem

Today the asset `type` affects only placement validation (`core.placement_errors`). A router and a server fail identically, and there is no way to say what a device *does* or which engine can evaluate it. The capability model makes behavior explicit, per device, with a fidelity per capability.

## 2. Concepts

- **Capability:** a named behavior a device or workload can have, with a schema of the attributes it needs and the engines that evaluate it.
- **Vendor profile:** a data file describing a platform (vendor + OS family + version range). It declares supported capabilities, the fidelity achievable per capability, parser mapping, lifecycle state machine and default timing assumptions.
- **Effective capabilities** of a device are the profile's capabilities, intersected with what the device's configuration actually enables (e.g. BGP configured), plus capabilities declared on the device. Each capability carries its provenance.

Capabilities are **not** classes in code. They are data that engines query: `device.has("routing.bgp")`, `profile.fidelity("security.stateful_filter")`.

## 3. Capability catalogue (initial)

| Capability | Meaning | Evaluating engines (fidelity) | Required inputs |
|---|---|---|---|
| `forwarding.l2` | Bridges frames between interfaces by VLAN | NET (F2, adjacency only), F0 L2 lint | interfaces, VLANs, L1 links |
| `forwarding.l3` | Routes packets using a FIB | NET (F2) | config |
| `routing.static` | Static routes | NET (F2) | config |
| `routing.ospf` / `routing.isis` | IGP | NET (F2) | config, L1 links |
| `routing.bgp` | BGP speaker | NET (F2), F0 lint (existing BGP hygiene rules) | config or declared peers |
| `security.acl` | Stateless packet filters | NET (F2) | config |
| `security.stateful_filter` | Zone-based stateful firewall | NET (F2) | config, zone map |
| `security.nat` | Address translation | NET (F2, supported forms) | config |
| `security.app_inspection` | App-ID / URL / IPS | **none**. Always contributes `UNKNOWN` to dependent flow verdicts | – |
| `lb.virtual_server` | VIP to pool | NET (F2 where supported), F1 (pool as k-of-n) | config or declared pool |
| `ha.active_passive` / `ha.active_active` | Device redundancy | F1 (k-of-n), F3 (failover timer) | `HaGroup` |
| `compute.host_workloads` | Hosts VMs/containers/apps | F1 | placement requirements |
| `lifecycle.reboot` | Can be rebooted with an outage of `reboot_duration` | F3 | profile default or declared |
| `lifecycle.firmware_upgrade` | Firmware upgrade state machine (§4) | F3 | profile |
| `lifecycle.package_update` | OS/package update (with optional reboot) | F3, VLN | packages |
| `service.dns`, `service.dhcp`, `service.ntp`, `service.idp`, `service.backup` | Infrastructure service roles | F1, SEC (log sources) | `InfraService` |
| `telemetry.source.<kind>` | Emits security telemetry of a kind (edr, fw-log, auth-log, dns-log, netflow) | SEC (F3 synthetic) | `SecurityControl` |

New capabilities require a schema, an evaluating engine and reference cases. A capability without an engine may be *declared* (for documentation) but contributes `NOT_EVALUATED`.

## 4. Lifecycle state machines (F3)

Profiles declare state machines used by the temporal engine. The common base:

```mermaid
stateDiagram-v2
  [*] --> in_service
  in_service --> draining: drain(timeout)
  draining --> maintenance
  in_service --> maintenance: force
  maintenance --> upgrading: firmware_upgrade / package_update
  upgrading --> rebooting
  maintenance --> rebooting: reboot
  rebooting --> verifying: boot_ok
  verifying --> in_service: checks_ok
  rebooting --> failed: boot_loop | hw_fault
  verifying --> failed: config_loss | checks_fail
  failed --> rebooting: rollback(rollback_duration)
  failed --> replaced: rma
  replaced --> in_service
```

- **Availability mapping:** `in_service` → up. `draining` → up for existing flows; new-connection semantics are declared per profile. All other states → down.
- **Failure modes** (`boot_loop`, `config_loss`, `hw_fault`, `checks_fail`) are **never chosen randomly by default**. A scenario injects them explicitly. Optional Monte Carlo runs require a seed and declared probabilities, and are labeled as such.
- `config_loss` reverts the device to the profile's `factory_config` behavior. At F2 that means the device forwards nothing until restored.

## 5. Vendor profile format

Profiles live in `cyberforge/profiles/*.yaml` (shipped) and `workspace profiles` (admin-uploaded), validated by `schemas/vendor-profile.v1.json`.

```yaml
id: paloalto.panos.10
vendor: Palo Alto Networks
os_family: PAN-OS
versions: ">=10.0,<12.0"
device_roles: [firewall]
batfish:
  config_format: PALO_ALTO          # passed through; Batfish infers format from content
  min_engine_version: "2025.x"      # pinned per CyberForge release
capabilities:
  forwarding.l3:            {fidelity: F2, reference_cases: [pan-basic-routing]}
  routing.static:           {fidelity: F2}
  routing.bgp:              {fidelity: F2, notes: "Feature coverage per Batfish; see parse warnings"}
  security.stateful_filter: {fidelity: F2, reference_cases: [pan-zone-policy]}
  security.nat:             {fidelity: F2}
  security.app_inspection:  {fidelity: none}
  ha.active_passive:        {fidelity: F3}
  lifecycle.firmware_upgrade: {fidelity: F3}
assumptions:                       # defaults; every use is listed in the run envelope
  reboot_duration: {value: PT8M,  source: "vendor-profile-default", confidence: low}
  ha_failover_timer: {value: PT3S, source: "vendor-profile-default", confidence: low}
  session_sync_default: false
  upgrade_duration: {value: PT25M, source: "vendor-profile-default", confidence: low}
lifecycle:
  failure_modes: [boot_loop, config_loss, checks_fail]
  rollback_duration: {value: PT20M, source: "vendor-profile-default", confidence: low}
renderers: []                       # structured-op → config renderers (UC-03); empty = raw edits only
known_unsupported:
  - "App-ID / User-ID / URL filtering in security rules (treated as UNKNOWN)"
```

**Rules.**
1. A profile may claim `fidelity: F2` for a capability only if it names passing `reference_cases` ([SIMULATION_FIDELITY §7](SIMULATION_FIDELITY.md)). CI enforces this.
2. Default assumptions carry `confidence: low` unless backed by cited vendor documentation or F5 evidence. Low-confidence defaults are highlighted in reports.
3. A device whose configuration format Batfish cannot parse, or that has no matching profile, falls back to the `generic.<role>` profile: F0/F1 only, all F2 checks `NOT_EVALUATED`.

## 6. Initial profile set (Phase 2–3)

Chosen by Batfish support strength and the availability of free images for F4 reference cases. The list is to be confirmed in the Phase 2 spike against the then-current Batfish `supported_devices` documentation:

| Profile | Why | F4 reference image |
|---|---|---|
| Cisco IOS/IOS-XE, NX-OS | Most common enterprise routing/switching | Licensed only, so reference cases come from documentation examples |
| Arista EOS | Common in DC fabrics | cEOS (free registration) |
| Juniper Junos (incl. SRX) | Routing and firewall | cRPD/vJunos (license terms to confirm) |
| Palo Alto PAN-OS | Leading enterprise firewall | none (licensed). Reference cases from documentation plus customer pilot. |
| Fortinet FortiOS | Common firewall; Batfish support is narrower, to be verified | none |
| FRR / Cumulus / SONiC | Free, emulatable baselines for reference cases | FRR, SONiC-VS |
| Linux server (generic) | Compute fleet lifecycle | n/a (F3 only) |

## 7. Limitations

- Profiles describe **what CyberForge can evaluate**, not vendor feature parity.
- Hardware limits (TCAM, FIB size, port buffers), licensing state and software defects are not modeled.
- Timing defaults are placeholders to be overridden. Reports must show them.
