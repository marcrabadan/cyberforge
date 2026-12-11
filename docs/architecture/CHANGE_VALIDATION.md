# Change and architecture validation

**Status:** Proposed. Revised in the corrective review: aggregation, preflight, scoping, risk acceptance, revision identity. **ADRs:** [0002](adr/0002-revision-history-and-content-manifests.md), [0003](adr/0003-multi-fidelity-engines-and-result-envelope.md), [0014](adr/0014-engine-contract-and-capability-registry.md).

Change validation is a **primary commercial workflow** built on the simulation engines. A change set is validated by running engines on the baseline and candidate revisions. Its execution plan is a scenario on the temporal kernel, the same runtime as the Simulation Workbench.

## 1. Lifecycle

```mermaid
stateDiagram-v2
  [*] --> draft
  draft --> materialized: apply ops → manifest; whole-revision validation; no-op rule; new revision
  materialized --> draft: edit ops
  materialized --> validating: submit(profile) after preflight
  validating --> validated: run completed (aggregate PASS | FAIL | UNKNOWN | INCOMPLETE)
  validated --> approved: aggregate PASS and approver(s) sign
  validated --> risk_accepted: aggregate ≠ PASS and holder of change:accept-risk records acceptance
  validated --> draft: rework
  approved --> recorded: implementer records "applied"
  risk_accepted --> recorded
  recorded --> verified: post-change import manifest equals candidate manifest
  recorded --> diverged: post-change import differs
  approved --> stale: base branch head moved
  risk_accepted --> stale
  stale --> materialized: rebase (new candidate revision)
```

### 1.1 Risk acceptance (replaces the first draft's waivers)

- **The verdict is never modified.** Risk acceptance is a separate record: `{change_set, run_id, accepted_checks[], reason, accepted_by, role, expires_at}`.
- It requires the `change:accept-risk` permission, distinct from `change:approve`. The workspace can require a different person from the author.
- Policy (decision D-13): allowed for `UNKNOWN` and `INCOMPLETE`. **Forbidden for `FAIL` on invariants marked `critical`.** Workspace-configurable for other `FAIL`s (default: forbidden).
- Reports, exports, webhooks and the CLI show the computed aggregate verdict. The approval state appears separately as `risk_accepted`.
- Every risk acceptance is audited with request ID and run ID.

### 1.2 Approval binding (Project Phase 3.1: ENG-01, SIM-01)

An approval or risk acceptance binds to the tuple `{change_set revision, base manifest_id, candidate
manifest_id, run_id, sealed aggregate, profile version, engine set digest}` taken from the run's
**sealed terminal record** ([SIMULATION_FIDELITY §5.2.3](SIMULATION_FIDELITY.md)). It is refused if
the run is not sealed, and it becomes `stale` if any element of the tuple changes. Approval never
reads a non-sealed or recomputed verdict.

### 1.3 Stale and verification

- `stale`: if the branch head moves after approval or risk acceptance, the change must be rebased and revalidated.
- `verified`/`diverged`: after implementation, the customer re-imports. Equality is a `manifest_id` comparison (content), and the diff is shown on divergence.

## 2. Change set

```yaml
change_set:
  id: cs_…
  base_revision_id: rev_01J…      # history identity; the base manifest is read from it
  title: "Replace fw-1 with PA-5450"
  intent: "Hardware refresh; no policy change intended"
  declared_effects: {policy: unchanged, reachability: unchanged}
  schedule: {window_start: 2027-01-14T22:00Z, window_end: 2027-01-15T02:00Z}
  operations:
    - op: replace_device
      target: fw-1
      profile: paloalto.panos.10
      hardware_profile: pa-5450
      config_blob: blob_…
      interface_map: {"ge-0/0/1": "ethernet1/1"}
      zone_map: {trust: inside, untrust: outside}
  plan:
    - {step: drain, target: fw-1}
    - {step: replace, target: fw-1, duration: {assumption: replace_duration}}
```

### 2.1 Operations by increment

| Operations | Increment |
|---|---|
| `create/update/delete_entity`, `set/remove_requirement`, `import(bundle)` (with deletions within declared authority), `revert` | 1 |
| `firmware_upgrade`, `reboot`, `set_lifecycle` (simulated in F3) | 1 |
| `edit_config`, `replace_device`, `add_device`, `remove_device` | 2 |
| `set_vlan_membership`, `move_svi` (rendered by profile renderers), `fleet_update` | 3 |
| `set_traffic_demand`, capacity and cost attribute ops | 4 |
| `set_stp_priority`, `set_port_cost` (rendered), DNS/DHCP data ops | 5 |

**Every model write (UI, CSV, IaC, API, CLI, import) is a change set.**

## 3. Imports as change sets

Matched entities become `update_entity`; new entities become `create_entity`. User overrides are preserved and conflicts shown.

**Absences (corrected in Project Phase 3.1: DOM-02).** *Source authority* (which scopes a source may
speak for, declared by an administrator) and *collection completeness* (whether a particular batch
observed all of a scope) are separate facts. Completeness is derived per scope from collector
evidence from one source instance and snapshot. Each expected page has a numbered receipt with its
in-scope identities. Require the terminal marker, unique page numbers and unique source-scoped
IDs across all pages. The receipt IDs must match the imported records and the declared total. Anything else, including timeouts, pagination gaps, permission errors and
missing markers or an older import with only page numbers, is `PARTIAL`.

| Authority over scope | Batch completeness for scope | Absent entity |
|---|---|---|
| yes | `COMPLETE` | proposed `delete_entity` (rule `complete-scoped-absence`) |
| yes | `PARTIAL` | marked `unobserved`; no deletion proposed |
| yes | not collected | no change |
| no | any | warning only |
| yes, explicit tombstone for this source instance and entity scope | any | proposed `delete_entity` (rule `explicit-tombstone`) |

- An import **never deletes**. A deletion is only ever a proposed operation in a change set, applied
  through the normal lifecycle (§1), so a human or policy approves it.
- Repeated partial batches do not accumulate into a deletion.
- The batch's completeness evidence is stored with the change set and shown with each proposed deletion.
- Fixture: `tests/fixtures/phase3_1/inventory_cases.json` (batches I1 – I6). The Project Phase 2 rule
  ("absent from a source with declared authority → `delete_entity`") is preserved here as history;
  the Project Phase 3 review showed it deletes on a timed-out paginated import.

## 4. Validation pipeline

### 4.1 Profiles

A profile is a versioned list of checks, each with `gating: true|false`, a scope selector and a minimum fidelity:

```yaml
profile: network-change
version: 1
checks:
  - {id: model.integrity,             gating: true,  scope: any}
  - {id: config.parse_coverage,       gating: true,  scope: network}
  - {id: reachability.declared_flows, gating: true,  scope: network, min_fidelity: F2}
  - {id: policy.newly_permitted,      gating: true,  scope: security_policy, min_fidelity: F2}
  - {id: policy.newly_denied_required,gating: true,  scope: security_policy, min_fidelity: F2}
  - {id: invariants,                  gating: true,  scope: any}
  - {id: routing.sessions,            gating: true,  scope: routing, min_fidelity: F2}
  - {id: l2.vlan_path_consistency,    gating: true,  scope: l2}
  - {id: service.impact,              gating: false, scope: any}
  - {id: spof.delta,                  gating: false, scope: any}
  - {id: exposure.delta,              gating: true,  scope: network}
  - {id: plan.outage_window,          gating: false, scope: plan}
  - {id: declared_effects.match,      gating: false, scope: any}
```

### 4.2 Conservative scoping (`NOT_APPLICABLE`)

**Flow universe (corrected in Project Phase 3.1: NET-01).** Flow-based checks
(`reachability.declared_flows`, `policy.newly_denied_required`, `policy.newly_permitted`) are not
scoped by endpoint membership. Their question universe is **every declared `FlowRequirement`, both
required and prohibited, in the baseline and the candidate**, each with its direction and its
quantifier (any path or all paths). A transit change (a firewall, router, interface, link or route
on a path between two unchanged endpoints) cannot drop an affected flow, because no flow is dropped.
The universe may be pruned only with a recorded superset proof: an engine-produced set of flows
whose path in baseline *and* candidate touches no changed entity, computed at the same effective
state. **No pruning proof is accepted in Project Phase 4**; the full universe is evaluated, and a
universe larger than the budget makes the check `NOT_EVALUATED (partial)`, never `NOT_APPLICABLE`.
The Project Phase 2 rule below, which added a `FlowRequirement` only when its endpoints or providers
were in the impact set, is kept as history; fixture `tests/fixtures/phase3_1/flow_scope_cases.json`
(N1 – N4) shows it omits a flow broken by a transit firewall change.

For other checks, a check is `NOT_APPLICABLE` only if its scope selector matches **no entity in the impact set** of the change. The impact set is: entities created, modified or deleted; plus, for `network`, `l2`, `routing` and `security_policy` scopes, every device whose config changed, every entity attached to a changed `Interface`, `Link`, `Vlan`, `Prefix` or `Zone`, and every `FlowRequirement` whose endpoints or providers are in the set; plus, for `plan` scope, the targets of any plan step. When in doubt (e.g. an entity of unknown kind), the check **is** applicable. A profile in which every gating check is `NOT_APPLICABLE` aggregates to `INCOMPLETE` (SIMULATION_FIDELITY §5.2 rule 6).

### 4.3 Preflight

Before queueing, the orchestrator asks the engine registry whether every applicable gating check can be evaluated for the in-scope entities (engine deployed and healthy; vendor profile capability at `min_fidelity`). Any gating check that would be `NOT_EVALUATED` → `422 profile-not-runnable` listing missing engines and capabilities, unless `allow_incomplete: true`.

### 4.4 Execution and aggregation

Order: F0 → F2 snapshot and coverage → F2 questions (L3, L2) → F1 with flow terms → F3 plan simulation → aggregation per [SIMULATION_FIDELITY §5.2](SIMULATION_FIDELITY.md): **ERROR > FAIL (with witness) > INCOMPLETE (cancelled, missing, partial) > UNKNOWN > PASS**. `PASS` requires every planned gating check to have an accepted `PASS` or a proven `NOT_APPLICABLE`, with at least one `PASS`. The aggregate is computed once, when the run is sealed, and every surface projects that record.

```json
{"check": "policy.newly_permitted", "verdict": "FAIL", "gating": true, "fidelity": "F2",
 "witnesses": [{"src_zone": "users", "dst_zone": "db", "flow": "10.20.0.0/16 → 10.50.1.10 tcp/5432",
                "base": "DENIED by fw-1 'default-deny'", "candidate": "PERMITTED by fw-1 'allow-legacy-app'"}]}
```

### 4.5 Check catalogue by increment

| Increment | Checks |
|---|---|
| 1 | `model.integrity`, `invariants` (F0/F1), `service.impact` (F1), `spof.delta` (F1), F0 lint plugins, `declared_effects.match`, `plan.outage_window` (F3), `plan.redundancy_preserved` (F3), `lifecycle.ha_failover` (F3) |
| 2 | `config.parse_coverage`, `reachability.declared_flows`, `reachability.differential`, `policy.newly_permitted`, `policy.newly_denied_required`, `policy.shadowed_rules`, `routing.sessions`, `routing.critical_prefixes`, `config.undefined_references`, `interface_map.completeness`, `ha.config_divergence`, `l2.vlan_path_consistency`, `l2.native_vlan_mismatch`, `l2.svi_without_members`, `l2.domain_split` |
| 3 | Flow-coupled `service.impact`, `spof.network`, `fleet.wave_feasibility`, `composition.interactions`, `architecture.compare`, `exposure.delta`, `dns_dhcp.reachability`, `hardware.port_fit` |
| 4 | `dr.*`, `capacity.link_utilization`, `capacity.compute_n_plus_k`, `latency.path_budget`, `compatibility.declared_constraints`, `cost.compare` (informational) |
| 5 | `l2.stp_root_placement`, `l2.loop_free`, `dns.resolution`, `dhcp.scope_capacity`, `host.listener_reachability` |
| 6 | `detection.coverage` (synthetic), `ids.sensor_coverage` |

## 5. Invariants

Workspace-level assertions evaluated on every validation and every new `main` revision:

```yaml
invariants:
  - {id: no-internet-to-db, severity: critical, assert: deny, from: {zone: internet}, to: {zone: db}, services: any}
  - {id: payments-single-failure, assert: service_survives, service: payments, failures: any_single}
  - {id: dns-k2, assert: requirement_min_providers, requirement: {provider_role: dns}, min_up: 2}
  - {id: core-root-bridge, assert: stp_root, vlan: any, root: {tag: core}}          # Increment 5
  - {id: wan-headroom, assert: max_utilization, links: {tag: wan}, max: 0.7, failures: any_single}  # Increment 4
```

Each invariant compiles to the highest-fidelity available engine and reports the fidelity achieved. If no engine can evaluate a gating invariant, it is `NOT_EVALUATED`, so the aggregate is `INCOMPLETE`.

## 6. Composition of simultaneous changes (Increment 3)

Compose onto a common base in a declared order. Conflicts (same attribute or config stanza) block composition. Each set is validated individually and combined; interaction findings are reported (combined verdict worse than all individual verdicts). Overlapping schedules are simulated together in F3. Pairwise combinations are run on request, or automatically when fewer than 8 sets are involved.

## 7. Architecture comparison (Increment 3)

Branches are compared using one profile. A metric delta is shown only when the denominator sets match; otherwise the report says "not comparable" and why. Declared cost (Increment 4) is compared as declared totals.

## 8. Report

Aggregate verdict and approval state shown separately; intent vs computed effects; per-check verdicts with witnesses; fidelity, assumptions, unknowns and not-evaluated items on page 1; risk acceptances; `revision_id` and `manifest_id` for baseline and candidate; engine versions; reproduction command.

## 9. CLI

```bash
cyberforge validate --workspace acme-dc --base main --ops change.yaml --profile network-change@1 \
  --report out/report.json            # add --allow-incomplete to run despite preflight gaps
```

Exit codes: `0` PASS · `1` FAIL · `2` UNKNOWN · `3` INCOMPLETE · `10` error (SIMULATION_FIDELITY §5.4).
