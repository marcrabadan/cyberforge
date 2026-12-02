# Device capability model and vendor profiles

**Status:** Proposed. Revised in the corrective review: capabilities mapped to engines through the registry (ADR-0014); L2/STP, services, capacity, inspection, endpoint and hardware capabilities added. **Related:** [INFRASTRUCTURE_DOMAIN_MODEL](INFRASTRUCTURE_DOMAIN_MODEL.md), [SIMULATION_FIDELITY](SIMULATION_FIDELITY.md), [NETWORK_SIMULATION](NETWORK_SIMULATION.md).

## 1. Problem

Today the asset `type` affects only placement validation, so a router and a server fail identically. The capability model states what each device or workload *does* and which engines can evaluate it, at which fidelity. Through the engine registry it is also the mechanism that keeps the model stable when engines are added: a new engine registers coverage for existing capabilities and needs no model change.

## 2. Concepts

- **Capability:** a named behaviour with an attribute schema. The engine registry maps each capability and question kind to engines.
- **Vendor profile:** data describing a platform (vendor, OS family, version range): supported capabilities with fidelity and reference cases, extractors and renderers, lifecycle state machine, default assumptions.
- **Hardware profile:** data describing a hardware model (ports, speeds, media, PSU redundancy) for replacement checks.
- **Effective capabilities** = profile capabilities ∩ what the configuration enables, plus declared capabilities, each with provenance.

## 3. Capability catalogue

| Capability | Evaluating engines (fidelity) | Increment |
|---|---|---|
| `forwarding.l3`, `routing.static/ospf/isis/bgp` | Batfish (F2); FRR/NOS lab (F4); BGP hygiene lint (F0) | 2 |
| `security.acl`, `security.stateful_filter`, `security.nat` | Batfish (F2) | 2 |
| `security.app_inspection` (App-ID, URL, IPS in policy) | none. Contributes `UNKNOWN` to affected flow verdicts | – |
| `forwarding.l2` (VLANs, trunks, LAG) | L2 engine (F2); Linux bridge lab (F4) | 2 |
| `l2.stp` (802.1D, RSTP, MSTP, PVST+) | L2 engine steady state (F2); Linux bridge/mstpd, NOS lab (F4) | 5 |
| `lb.virtual_server` | Batfish where supported (F2); pool as k-of-n (F1) | 2 |
| `ha.active_passive` / `ha.active_active` | Logical (F1), temporal (F3) | 1 |
| `compute.host_workloads` (+ declared CPU/RAM) | Logical (F1); capacity (F2 declared) | 1 / 4 |
| `lifecycle.reboot`, `lifecycle.firmware_upgrade`, `lifecycle.package_update` | Temporal (F3); microVM canary (F4) | 1 / 8 |
| `service.dns`, `service.dhcp` | Logical + reachability (F1/F2, Inc 3); services engine (F2, Inc 5); real BIND/Unbound/Kea (F4, Inc 8) | 3–8 |
| `service.ntp`, `service.idp`, `service.backup`, `service.pki` | Logical (F1); DR checks (F3, Inc 4) | 1 / 4 |
| `host.listeners`, `host.firewall` | Services engine / Batfish host model where supported (F2) | 5 |
| `inspection.ids`, `inspection.ips` | Sensor coverage over paths (F2); Sigma on synthetic telemetry (F3); Suricata in the lab (F4) | 6 / 8 |
| `telemetry.source.<kind>` (edr, fw-log, auth-log, dns-log, netflow) | Security engine (F3 synthetic) | 6 |
| `endpoint.group` | Logical, security, DHCP sizing | 5–6 |
| `cloud.vpc_routing`, `cloud.security_group` | Logical (F1); Batfish for supported cloud configurations (F2, post-MVP, after spike S5) | 3 / post-MVP |
| `ipam.prefix_management` | F0 checks (overlap, duplicate, utilization) | 2 |
| `ot.protocol_endpoint` (Modbus, DNP3, IEC-104, OPC UA by port) | F2 reachability by port; no protocol semantics | 2 |
| `identity.directory` | Logical (F1); security engine (Inc 6) | 1 / 6 |

A capability without an engine at the required fidelity contributes `NOT_EVALUATED`, and therefore `INCOMPLETE` if gating.

## 4. Lifecycle state machines (F3, Increment 1)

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
  failed --> replaced: rma / replace_device
  replaced --> in_service
```

`in_service` = up; `draining` = up for existing flows (new-connection semantics per profile); all other states = down. Failure modes are injected explicitly by scenarios. Optional Monte Carlo runs require a seed and declared probabilities, and are labelled as such. `config_loss` makes the device forward nothing at F2 until it is restored.

## 5. Vendor profile format

```yaml
id: arista.eos.4
vendor: Arista
os_family: EOS
versions: ">=4.28,<5.0"
device_roles: [switch, router]
engines:
  batfish: {config_format: ARISTA}
  l2: {extractor: eos-l2-v1}          # interface L2 config, STP settings (Increment 5)
capabilities:
  forwarding.l3:   {fidelity: F2, reference_cases: [eos-basic-routing]}
  routing.bgp:     {fidelity: F2, reference_cases: [eos-ebgp-pair]}
  security.acl:    {fidelity: F2, reference_cases: [eos-acl-diff]}
  forwarding.l2:   {fidelity: F2, reference_cases: [eos-vlan-trunk]}
  l2.stp:          {fidelity: none}   # becomes F2 only when Increment 5 reference cases pass
  ha.active_active: {fidelity: F3}
  lifecycle.firmware_upgrade: {fidelity: F3}
assumptions:
  reboot_duration:     {value: PT6M,  source: vendor-profile-default, confidence: low}
  upgrade_duration:    {value: PT20M, source: vendor-profile-default, confidence: low}
  stp_pathcost_method: {value: long,  source: vendor-documentation,  confidence: medium}
lifecycle: {failure_modes: [boot_loop, config_loss, checks_fail], rollback_duration: {value: PT15M, confidence: low}}
renderers: [vlan-membership-v1]
known_unsupported: ["MLAG peer-link control plane (consistency lint only)"]
```

**Rules.**
1. A profile may claim a fidelity for a capability **only** with named, passing reference cases (CI-enforced).
2. Default assumptions are `confidence: low` unless backed by cited documentation or F5 evidence, and are highlighted in reports.
3. Unknown platforms fall back to `generic.<role>`: F0/F1/F3 only. F2 gating checks are `NOT_EVALUATED`, so preflight fails or the run is `INCOMPLETE`. Never `PASS`.

## 6. Initial profile set (subject to spike S1; decision D-03)

| Profile | Reason | F4 calibration source |
|---|---|---|
| Cisco IOS/IOS-XE (+ NX-OS later) | Most common enterprise routing and switching | Documentation examples (images licensed) |
| Arista EOS | Data-centre fabrics | cEOS under Arista's terms |
| Palo Alto PAN-OS | Leading enterprise firewall | Documentation and customer pilot |
| FRR / generic Linux router | Free baseline; calibration | FRR in CI harness |
| Linux server (generic) | Fleet lifecycle (F3) | microVM in Increment 8 |
| Juniper Junos/SRX, Fortinet FortiOS | After the spike confirms coverage | – |

## 7. Limitations

Profiles describe what CyberForge can evaluate, not vendor feature parity. Hardware limits (TCAM, FIB size, buffers), licensing state and software defects are not modelled. Timing defaults are placeholders to be overridden, and reports show them.
