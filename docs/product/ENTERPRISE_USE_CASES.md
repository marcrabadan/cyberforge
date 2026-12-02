# Enterprise use cases and architecture traces

**Status:** Proposed. Revised in the corrective review (internal phases renumbered (now "Increments"); L2/STP path; MVP marking; workbench and training use cases added). Each use case is traced through the target components ([TARGET_ARCHITECTURE](../architecture/TARGET_ARCHITECTURE.md) §3), with the fidelity reached ([SIMULATION_FIDELITY](../architecture/SIMULATION_FIDELITY.md)), the explicit unknowns, and the gaps or design risks the trace exposed. Identifiers UC-01…UC-11 are used throughout the specification.

Component shorthand: **ING** ingest adapters · **MOD** model store (revisions, branches) · **CHG** change sets · **VAL** validation orchestrator · **LOG** logical engine (F1) · **NET** network engine (Batfish adapter, F2) · **TMP** temporal engine (F3) · **SEC** security scenario engine · **VLN** vulnerability service · **EMU** emulation tier (F4) · **EVD** evidence import (F5) · **JOB** job queue/workers · **RPT** reporting.

---

## UC-01 Import a company's existing infrastructure

**Actor:** network/platform engineer. **Increment:** 1 (CSV, IaC, SBOM), 2 (device configs, NetBox/Nautobot).

**Trace.**
1. User uploads a source bundle (`configs/*.cfg`, a NetBox export, CMDB CSV, Ansible facts) or registers a Git repository of configs. → **ING** selects adapters by declared format. No content sniffing beyond that.
2. Each adapter produces a **normalized fragment** with provenance `imported:<adapter>:<file>@<sha256>`. Device configs pass through **redaction** first ([SECURITY_AND_ISOLATION](../architecture/SECURITY_AND_ISOLATION.md) §4), then go to encrypted blob storage.
3. **ING** reconciles fragments into one **change set** against the branch head: creates, updates **and deletes**, with entity matching by natural key (hostname, serial, interface name).
4. **NET** parses the configs (Batfish snapshot init) as a JOB. The parse-coverage report (`fileParseStatus`, `parseWarning`, `initIssues`) is attached to the change set.
5. **MOD** validates the prospective revision as a whole (the D1 class of defect is impossible by construction). The user reviews the diff and commits.

**Outputs:** revision, coverage report (per device: parsed / partially parsed / unsupported lines), unresolved references (e.g. an interface peer not found).
**Unknowns surfaced:** devices with unsupported vendor syntax; links not inferable from config (needs LLDP/CDP neighbor export or a manual `Link`); hosts without dependency data.

**Gaps found by the trace.**
- G-01: Layer-1 links cannot be derived from configs alone. **Resolution:** accept LLDP/CDP neighbor tables (CSV/JSON from NetBox cables or SuzieQ) as a first-class import. Without them, NET infers L3 adjacency only from shared subnets, which Batfish does by default. This is recorded as an assumption.
- G-02: Service dependencies are rarely documented. **Resolution:** accept flow logs or firewall hit counts as `observed` evidence to *propose* `FlowRequirement`s (Increment 3, suggestion only, never auto-committed).

---

## UC-02 Replace a core router

**Increment:** 2 (F2 checks and cutover window F3; MVP). **Example:** replace `core-rtr-1` (vendor A) with a vendor-B device carrying a translated config.

**Trace.**
1. CHG op `replace_device(core-rtr-1, profile=vendorB.platformX, config=<new>, interface_map={…})`. The interface map is mandatory and validated: every old interface with a `Link` or an IP must map, or be explicitly retired.
2. VAL builds the **candidate** Batfish snapshot (baseline configs with the device swapped, the layer-1 topology rewritten through the interface map).
3. NET checks, base vs candidate:
   - `bgpSessionStatus` / `ospfSessionCompatibility`: every session established in base is still established.
   - Routes diff for **critical prefixes** (workspace-declared) and default routes.
   - `differentialReachability` restricted to declared flows, plus zone-pair sampling.
   - `searchFilters` differential on any ACL bound to the device's interfaces.
4. LOG/flow coupling (Increment 3+): every `FlowRequirement` whose verdict changed marks its consuming services impacted.
5. TMP (kernel available from Increment 1): the cutover plan (`drain → power off → cable move → boot → verify`) with declared durations produces the outage window. Services without redundancy across the window are reported.
6. RPT: verdict per check, with fidelity F2 or F3.

**Unknowns (explicit):** convergence duration, packet loss during convergence, vendor-specific features Batfish does not model (reported per line from parse warnings), hardware forwarding limits (TCAM, FIB size).
**Optional F4 (Increment 8, advanced optional):** if the vendor image is licensed and the workspace enables the lab tier, the affected subgraph (router plus BGP/OSPF neighbors replaced by FRR stubs) runs in EMU to observe actual session establishment.

**Design risks.** Vendor config translation is not CyberForge's job; the user supplies the new config. Batfish's per-vendor completeness varies, so the coverage gate (no `UNKNOWN` lines in routing or ACL stanzas, or an explicit waiver) is what keeps this honest.

---

## UC-03 Migrate switch configurations and VLANs

**Increment:** 2 (L2 domains and consistency checks), 3 (structured VLAN ops, flow coupling), 5 (STP and loops). MVP for VLAN migration without STP analysis. **Example:** move VLAN 120 from access switches `as-1..4` to a new distribution pair. Change trunk allowed lists and SVIs.

**Trace.**
1. CHG ops: `edit_config` per switch, or structured ops (`set_vlan_membership`, `move_svi`) rendered to config by the vendor profile's renderer (Increment 3 supports only profiles that have a renderer; others need raw config edits).
2. NET: Batfish computes L3 adjacency from switchport/VLAN configuration combined with the layer-1 topology, so moved SVIs and trunk changes affect reachability.
3. **In-house L2 engine** ([ADR-0015](../architecture/adr/0015-in-house-layer2-engine.md), [NETWORK_SIMULATION §4](../architecture/NETWORK_SIMULATION.md)): per-VLAN broadcast domains over L1 links and LAGs; VLAN allowed on every trunk along each path between members; native-VLAN mismatch; SVI without members; broadcast-domain splits caused by the change.
4. Flow coupling: hosts in VLAN 120 (attached via `Interface` → `Vlan`) and their flows are re-evaluated.

**Not in the MVP (reported as `NOT_EVALUATED` until Increment 5):** spanning-tree root placement and port roles, and loops created during the migration. **Increment 5** adds steady-state STP and loop detection (calibrated against Linux bridge/mstpd). MAC learning, storm dynamics and convergence timing are observable only in the Increment 8 lab tier. MLAG/vPC control-plane behaviour is limited to configuration-consistency lint.

---

## UC-04 Replace a firewall without introducing security regressions

**Increment:** 2 (first network vertical slice; MVP). **Example:** vendor-C firewall replaced by vendor-D with a migrated rulebase.

**Trace.**
1. CHG `replace_device(fw-1, profile=vendorD, config=<new>, interface_map, zone_map)`.
2. NET, base vs candidate:
   - **Security regression:** differential `searchFilters` / `reachability` between every zone pair, reporting flows *permitted in candidate but denied in base*, grouped by zone pair and the rule responsible.
   - **Availability regression:** flows *denied in candidate but permitted in base*, intersected with declared `FlowRequirement`s (required flows) and, optionally, observed hit-count evidence.
   - **Invariants:** every workspace invariant (e.g. `deny any from zone:internet to zone:db`) evaluated on the candidate.
   - NAT: differential on source/destination translation for declared flows.
3. RPT: two lists (newly permitted, newly denied) with rule attribution, plus the invariant verdicts.

**Unknowns:** application-identification (App-ID), user-identity rules, URL/content filtering, IPS profiles, session timeouts, and dynamic objects (FQDN, EDL) are reported per rule as `UNKNOWN`. A rulebase whose decisions depend on them cannot reach `PASS` for affected flows. That is the correct, conservative outcome.

**Why first:** the questions are crisp, Batfish's ACL/firewall analysis is its strongest area, and the commercial value of "show me every newly opened flow" is immediate.

---

## UC-05 Apply critical kernel updates across a server fleet

**Increment:** 3 (MVP). **Example:** CVE-driven kernel update for 300 Linux hosts across 40 services.

**Trace.**
1. VLN: `Package` inventory (from SBOM/installed-software/Ansible facts) matched against advisories with distro version semantics (`univers` deb/rpm). Output: the affected host set with an applicability basis.
2. CHG `fleet_update(selector, package=kernel, target_version, reboot=true)`.
3. TMP **wave planner**: constraints are k-of-n service requirements (from LOG), maintenance windows, max parallelism, declared reboot duration per host profile, and drain time for load-balanced members. It produces waves such that no service drops below its requirement. If impossible, it reports the minimal violating set.
4. TMP simulates the plan, including injected failure modes (`host_fails_to_return` for a chosen host), and reports outage windows and degraded-redundancy windows per service.
5. Optional F5: imported evidence of a canary host updated successfully (from the user's CI or real execution). An F4/F5 test in a VM is the only way to validate kernel/application compatibility, and CyberForge states that.

**Unknowns:** application compatibility with the new kernel, real reboot duration (declared default per profile, overridable), live-patch applicability.

**Gap:** containers cannot test kernel updates (shared kernel). The optional real-execution path uses lightweight VMs (Firecracker or QEMU microvm) in the Increment 8 lab tier, not containers. Declared compatibility constraints (Increment 4) and imported customer test results (F5) are the other evidence paths.

---

## UC-06 Simulate a failed firmware upgrade

**Increment:** 1 (lifecycle and HA failover simulation, F3), 2 (HA config divergence at F2). MVP. **Example:** firmware upgrade on one member of an HA firewall pair fails into boot loop.

**Trace.**
1. CHG `firmware_upgrade(fw-1a, to=X.Y)`. The scenario injects failure mode `boot_loop` from the vendor profile's lifecycle state machine ([DEVICE_CAPABILITY_MODEL](../architecture/DEVICE_CAPABILITY_MODEL.md) §4).
2. TMP: `fw-1a` goes `upgrading → rebooting → failed`. The HA capability (`ha.active_passive`, failover timer declared) triggers `fw-1b` to become active after the timer. If the config-sync state differs (a candidate change applied only on `fw-1a`), NET evaluates the active member's config.
3. LOG/flow coupling evaluates services during each interval: before failover (outage of `failover_timer`), after failover (degraded redundancy), and after the rollback procedure (declared duration).
4. RPT: the timeline of state transitions and service availability intervals, each event carrying its cause.

**Unknowns:** whether the real device fails in this way, actual failover time, and session-state loss on failover (reported as an assumption: stateful sessions are lost unless the profile declares session sync).

---

## UC-07 Investigate a compromised workstation using synthetic security events

**Increment:** 6 (post-MVP). **Example:** workstation `ws-042` in the finance VLAN runs a malicious payload.

**Trace.**
1. Scenario definition: initial foothold `ws-042`, an adversary playbook of ATT&CK technique steps with preconditions (e.g. `T1021.002 SMB lateral movement` requires TCP/445 reachability and valid credentials).
2. SEC steps the playbook on TMP's clock. Each step's **success is computed**: reachability from NET (or LOG declared flows if no configs), credential availability from the `Identity` model (accounts with sessions or admin rights on hosts), and the blocking controls present (`SecurityControl` on the target).
3. For each attempted step, SEC emits **OCSF events** from the observing sources that the model says exist: an EDR event only if the host has an EDR control, a firewall log only if the path traverses a logging firewall, auth logs only from a modeled identity provider. Background benign events are generated from host roles at declared rates with a seeded PRNG.
4. Events go to the investigation workspace (provenance `simulated:<run>`), optional export to a SIEM as NDJSON, and optional Sigma rule evaluation (pySigma) to test detection coverage.
5. The analyst answers investigation questions. Scoring compares answers with the run's ground-truth state (which hosts were actually reached), not with authored answers.

**Unknowns / limits:** no real malware, exploit or EDR behavior. Event realism is limited to schema and causality. Detection-rule results show *rule logic* coverage on synthetic data, not production efficacy.

**Gap:** the identity model (accounts, groups, admin rights, sessions) does not exist today. It is added in Increment 6 as a minimal model ([INFRASTRUCTURE_DOMAIN_MODEL](../architecture/INFRASTRUCTURE_DOMAIN_MODEL.md) §3.6). Without it, lateral movement degenerates to reachability only, which is labeled.

---

## UC-08 Validate disaster recovery procedures

**Increment:** 4 (post-MVP; candidate MVP pull-in, decision D-10). **Example:** primary data center loss. Business service "Payments" has RTO 4 h and RPO 15 min.

**Trace.**
1. Model: `BusinessService` with targets; `DataStore` with `ProtectionPolicy` (backup interval, replication mode and declared lag, copy location, immutability); `RecoveryProcedure` with ordered steps (duration, prerequisites on other services, e.g. "IdP must be up").
2. Scenario: `fail(site=DC1)`. LOG propagates. TMP executes the recovery procedure, respecting prerequisites and parallelism.
3. Checks:
   - **Achievable RPO** = worst-case data loss given protection policy and failure time vs target.
   - **Achievable RTO** = critical path of the procedure vs target.
   - **Circular recovery dependencies** (e.g. backup server authenticates via the IdP that is down at the failed site).
   - **Copies co-located** with the failure domain.
4. F5 evidence: imported restore-test records (date, data marker verified, measured duration). Checks whose parameters are backed by recent F5 evidence are labeled `observed-calibrated`. Others stay `declared`.

**Explicit limit:** CyberForge validates the *plan's consistency against declared parameters*. It never certifies that restoration works. Only F5 evidence supports "verified", and the report says so.

---

## UC-09 Identify single points of failure

**Increment:** 1 (logical), 3 (network paths).

**Trace.**
1. LOG: exhaustive single-failure analysis over all entities (bounded per NFR-03) plus common-mode detection (existing `designer.common_mode`).
2. NET (Increment 3): for each critical declared flow, Batfish fork snapshots with `deactivate_nodes` / `deactivate_interfaces` for candidate SPOFs. Candidates are limited to nodes and links on the flow's computed paths, to bound cost. A flow that fails under a single deactivation identifies a network SPOF.
3. RPT: SPOFs ranked by affected business services. Each SPOF reports whether it was found logically (F1), by network path analysis (F2), or both.

**Design risk:** the combinatorial cost of F2 SPOF analysis. Mitigations: path-restricted candidates, a per-run budget, and a coverage statement of how many candidates were evaluated.

---

## UC-10 Compare alternative infrastructure architectures

**Increment:** 3 (MVP; declared cost comparison in Increment 4).

**Trace.** Branches `proposal/a` and `proposal/b` from a common base. VAL runs the same **analysis profile** (SPOF, invariants, declared-flow reachability, DR checks) on each. RPT produces a comparison. Metrics are compared only when comparable (same business services and weights). Otherwise the report says "not comparable" and why, extending the existing `resilience.compare` comparability rule.

**Extension (Increment 4):** capacity comparison (link utilization under failure for declared demands, compute N+1) and declared cost totals per branch, labelled declared.

---

## UC-11 Evaluate the impact of simultaneous infrastructure changes

**Increment:** 3 (MVP).

**Trace.**
1. Several change sets on the same base. CHG **composes** them into a combined candidate. Conflicts (two sets touching the same entity or config stanza) stop composition until resolved.
2. VAL runs each change set individually and in combination. **Interaction findings** are any check whose verdict in the combination differs from what each individual result implies (e.g. each removes one of two redundant paths: individually PASS, combined FAIL).
3. TMP: if the change sets have schedules, overlapping execution windows are simulated together. A service may survive each window alone but not their overlap.

**Design risk:** the number of combinations grows quickly. The policy is to validate the individual sets plus the full combination, and pairwise combinations only when explicitly requested or when fewer than 8 sets are involved.

---

## UC-S Simulation Workbench: custom infrastructure scenario

**Increment:** 1 (logical and temporal), extended by every later engine. MVP. **Example:** an architect simulates a planned core-switch maintenance with a firmware failure on one member and observes services over time.

**Trace.** A scenario (SIMULATION_ENGINE §5.1) on revision R. The kernel executes injects; lifecycle machines move devices through states; F1 is re-solved incrementally; with configs (Increment 2+), F2 flow verdicts are evaluated for the configuration variants in play; the Workbench shows the timeline, service intervals and causal chains. The user checkpoints at minute 12, branches "fail over manually", and compares both runs.

**Unknowns:** all durations are declared (profile defaults are low confidence); capacity of survivors is assumed until Increment 4.

---

## UC-T Practical professional training

**Increment:** 7 (post-MVP). **Example:** an instructor runs an outage-and-intrusion exercise for a NOC/SOC team on a template estate (or a redacted copy of the customer's revision).

**Trace.** The exercise references a scenario plus objectives expressed as checks on simulation state (e.g. "payments restored within 30 simulated minutes", "lateral movement contained before reaching srv-fin"). Trainees act through change-set operations and investigation actions; the kernel advances; scoring compares outcomes with run ground truth. Debrief from the causal event log. Competency records are reused from the frozen modules. Increment 8 adds hands-on tasks in lab-tier subgraphs.

**Limits:** training realism equals the fidelity of the engines in use, which is shown to trainees.

---

## Long-term capability areas and Workbench capabilities

The capability areas named in the Project Phase 2 finalization brief (cloud and hybrid, IPAM, identity, databases and storage, virtualization, OT/critical infrastructure, incident response) and the Workbench capabilities (manual creation, interactive configuration, replay, comparison, troubleshooting) are traced requirement by requirement in MASTER_SPEC_RECONCILIATION §8 (PB-33 – PB-64), with FRs FR-117 – FR-129 and their acceptance criteria. They reuse the traces above:
- Cloud and hybrid changes follow UC-02/UC-04 (F1 now, F2 conditional on spike S5).
- OT segmentation changes follow UC-04 with OT invariants (AC-2.28).
- Incident response follows UC-07 with response actions (AC-6.9).

---

## Cross-cutting findings from the traces

| ID | Finding | Resolution in specification |
|---|---|---|
| X-1 | Every network use case depends on a layer-1 topology that configs do not contain | First-class neighbor import (G-01). Without it, an explicit assumption is recorded in the envelope. |
| X-2 | Business-service impact from network changes requires flow requirements, which customers rarely have | Increment 3 flow suggestion from observed evidence. Zone-level invariants work without flow requirements. |
| X-3 | Several checks need data that will often be missing (reboot durations, failover timers) | Vendor-profile defaults are explicit assumptions, overridable, and listed in the envelope ([DEVICE_CAPABILITY_MODEL](../architecture/DEVICE_CAPABILITY_MODEL.md) §5) |
| X-4 | L2 control-plane behaviour (STP) is not in the MVP | L2 domains in the MVP; steady-state STP and loops in Increment 5 via the in-house L2 engine (ADR-0015); dynamics in the Increment 8 lab tier |
| X-5 | F2 analysis is CPU/memory heavy | Job queue, Batfish sizing, per-workspace concurrency limits ([TARGET_ARCHITECTURE](../architecture/TARGET_ARCHITECTURE.md) §9) |
| X-6 | The identity model is needed for realistic UC-07 | Minimal identity entities in Increment 6 |
