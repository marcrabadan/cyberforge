# Change validation

**Status:** Approved (2026-12-02). **ADRs:** [0002](adr/0002-immutable-model-revisions-and-change-sets.md), [0003](adr/0003-multi-fidelity-engines-and-result-envelope.md).

Change validation is the product's primary workflow: given a base revision and a proposed change, produce a verdict with evidence, fidelity and unknowns.

## 1. Lifecycle

```mermaid
stateDiagram-v2
  [*] --> draft
  draft --> materialized: apply ops → candidate revision (whole-revision validation)
  materialized --> draft: edit ops
  materialized --> validating: submit(profile)
  validating --> validated: run completed
  validated --> approved: approver(s) sign, with waivers for UNKNOWN
  validated --> draft: rework
  approved --> recorded: implementer records "applied" (CyberForge does not push)
  recorded --> verified: post-change import matches candidate (drift check)
  recorded --> diverged: post-change import differs
  approved --> stale: base branch head moved
  stale --> materialized: rebase
```

- **`stale`:** if `main` moves after approval, the change set must be rebased and revalidated before recording. This prevents approving against an outdated baseline.
- **`verified`/`diverged`:** after implementation, the customer re-imports configs. CyberForge compares the imported revision with the approved candidate and reports differences. This closes the loop without CyberForge touching devices.

## 2. Change set schema

```yaml
change_set:
  id: cs_…
  workspace: w_…
  base_revision: rev_…
  title: "Replace fw-1 with PA-5450"
  intent: "Hardware refresh; no policy change intended"
  declared_effects:              # what the author expects; mismatch with computed effects is a finding
    policy: unchanged
    reachability: unchanged
  schedule: {window_start: 2027-01-14T22:00Z, window_end: 2027-01-15T02:00Z}   # optional, enables F3
  operations:
    - op: replace_device
      target: fw-1
      profile: paloalto.panos.10
      config_blob: blob_…
      interface_map: {"ge-0/0/1": "ethernet1/1", "ge-0/0/2": "ethernet1/2"}
      zone_map: {trust: inside, untrust: outside}
    - op: set_attribute
      target: fw-1
      path: lifecycle_state
      value: in_service
  plan:                          # optional execution plan for F3
    - step: drain
      target: fw-1
    - step: replace
      target: fw-1
      duration: {assumption: replace_duration}
```

### 2.1 Operation catalogue

| Operation | Effect | Phase |
|---|---|---|
| `create_entity`, `update_entity`, `delete_entity` | Generic structured edits | 1 |
| `set_requirement`, `remove_requirement` | Dependency edits (incl. k) | 1 |
| `edit_config(device, patch \| full_blob)` | Config change (unified diff or full replacement) | 2 |
| `replace_device(target, profile, config, interface_map, zone_map?)` | Swap platform, keep identity and links | 2 |
| `add_device`, `remove_device` (with link handling) | Topology change | 2 |
| `set_vlan_membership`, `move_svi` (rendered by profile renderer) | Structured L2 ops (UC-03) | 3 |
| `fleet_update(selector, package, version, reboot)` | Fleet patching (UC-05) | 4 |
| `firmware_upgrade(device, version)` | Device lifecycle (UC-06) | 4 |
| `import(bundle)` | Import-generated change set, including deletions (fixes A9) | 1 |
| `revert(change_set)` | Inverse ops from revision diff | 1 |

Operations are validated individually (schema) and as a whole (prospective revision). **Any entry point that changes the model (UI editor, CSV, IaC, API, CLI) produces a change set.** There is no other write path to model data. This closes audit A5 by construction.

## 3. Imports as change sets

An import does not mutate `main`. It yields a change set whose ops reconcile the imported fragment against the base:

- matched entities → `update_entity` (with an attribute-level diff);
- new → `create_entity`;
- **present in base, absent from a source that claims authority over that scope** → `delete_entity`. Authority is declared per adapter and scope (e.g. "NetBox is authoritative for devices in site X"). Without declared authority, absences become *warnings*, never deletions.
- user overrides on imported attributes are preserved and shown as conflicts if the source changes them.

## 4. Validation pipeline

A validation run executes an **analysis profile**, a named, versioned list of checks with gating flags:

```yaml
profile: network-change.v1
checks:
  - id: model.integrity              # F0, gating
  - id: config.parse_coverage        # F2 precondition, gating
  - id: reachability.declared_flows  # F2, gating
  - id: policy.newly_permitted       # F2, gating (security regression)
  - id: policy.newly_denied_required # F2, gating (availability regression)
  - id: invariants                   # F2/F1, gating
  - id: routing.sessions             # F2, gating
  - id: routing.critical_prefixes    # F2, gating
  - id: service.impact               # F1 (+flow coupling), informational unless business service fails
  - id: spof.delta                   # F1/F2, informational
  - id: exposure.delta               # F2+VLN, gating if KEV newly exposed
  - id: plan.outage_window           # F3, informational unless window exceeds schedule
  - id: declared_effects.match       # compares author intent with computed effects
```

Execution order: F0 checks, then F2 snapshot build and coverage, then F2 questions (batched), then the F1 solve with flow terms, then the F3 plan simulation, then aggregation. Each check result:

```json
{"check": "policy.newly_permitted", "verdict": "FAIL", "fidelity": "F2",
 "witnesses": [{"src_zone": "users", "dst_zone": "db", "flow": "10.20.0.0/16 → 10.50.1.10 tcp/5432",
                "base": "DENIED by fw-1 rule 'default-deny'", "candidate": "PERMITTED by fw-1 rule 'allow-legacy-app'"}],
 "unknowns": [], "assumptions": ["A-NET-L1-INFERRED"]}
```

Verdict aggregation follows [SIMULATION_FIDELITY §5](SIMULATION_FIDELITY.md).

### 4.1 Check catalogue by phase

| Phase | Checks |
|---|---|
| 1 | `model.integrity`, `invariants` (logical forms), `service.impact` (F1), `spof.delta` (F1), F0 lint plugins (ported architecture-review rules), `declared_effects.match` (structural) |
| 2 | `config.parse_coverage`, `reachability.declared_flows`, `reachability.differential`, `policy.newly_permitted`, `policy.newly_denied_required`, `policy.shadowed_rules`, `routing.sessions`, `routing.critical_prefixes`, `config.undefined_references`, `interface_map.completeness` |
| 3 | Flow-coupled `service.impact`, `spof.network`, `l2.*` lint, `architecture.compare` |
| 4 | `plan.outage_window`, `plan.redundancy_preserved`, `fleet.wave_feasibility`, `composition.interactions` |
| 5 | `dr.rpo_achievable`, `dr.rto_achievable`, `dr.circular_dependency`, `dr.copy_colocation` |
| 6 | `exposure.delta` with reachability, `detection.coverage` (synthetic) |

## 5. Invariants

Invariants are workspace-level assertions evaluated on every validation and on every new `main` revision (this replaces scheduled regression plans; audit A11).

```yaml
invariants:
  - id: no-internet-to-db
    severity: critical
    assert: deny
    from: {zone: internet}
    to: {zone: db}
    services: any
  - id: payments-available-single-failure
    assert: service_survives
    service: payments
    failures: any_single        # bounded by NFR-03 budget
  - id: dns-k2
    assert: requirement_min_providers
    requirement: {kind: Requires, provider_role: dns}
    min_up: 2
  - id: mgmt-plane-isolated
    assert: deny
    from: {zone: users}
    to: {capability: management_interface}
    services: [tcp/22, tcp/443, udp/161]
```

Grammar: `assert ∈ {deny, permit, service_survives, requirement_min_providers, no_spof, attribute}`, with selectors by zone, prefix, entity, role, tag or capability. Each invariant compiles to F2 questions where configs exist, and to F1/F0 otherwise. The fidelity achieved is reported per invariant.

## 6. Composition of simultaneous changes (UC-11)

1. **Compose:** apply change sets in a declared order onto the common base. Conflicts are ops on the same entity attribute or the same config stanza. A conflict stops composition until resolved (by reordering or merging), and is never auto-merged.
2. **Validate:** run the profile on each individual candidate and on the composed candidate.
3. **Interactions:** report checks whose composed verdict is worse than all individual verdicts, with witnesses (e.g. two changes each removing one of two paths).
4. **Temporal overlap:** if schedules overlap, simulate the merged plans in F3.

## 7. Comparability (UC-10)

Two revisions are comparable on a metric only if the metric's denominator set (business services and their criticality) is identical, extending the rule in `resilience.compare`. Otherwise the report shows both values and "not comparable: <reason>". It never shows a delta.

## 8. Report

The validation report (HTML/PDF plus JSON) contains: summary verdict; change intent vs computed effects; per-check verdicts with witnesses; fidelity, assumptions and unknowns (on the first page, not in an appendix); waivers with approver identity; revision IDs and engine versions; and a reproduction command. It replaces the current readiness report for change decisions.

## 9. CI and API integration

```bash
cyberforge validate --workspace acme-dc --base main --ops change.yaml --profile network-change.v1 \
  --fail-on FAIL,UNKNOWN --report out/report.json
```

Exit codes: 0 PASS, 1 FAIL, 2 UNKNOWN, 3 error. The same through `POST /api/v2/workspaces/{w}/change-sets` followed by `POST …/validations`.
