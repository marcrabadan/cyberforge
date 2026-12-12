# Simulation fidelity

**Status:** Proposed. Revised in the corrective review: aggregation, revision identity, extended capability matrix. **Precedence:** highest after ADRs. Every other document defers to this one on what a result may claim and how verdicts aggregate.

## 1. Principles

1. Every analytical result carries a **fidelity level** and a **result envelope** (§4).
2. A behaviour with no model yields `NOT_EVALUATED`, never `PASS`. A gating `NOT_EVALUATED` can never yield an aggregate `PASS` (§5).
3. A modelled construct that the engine could not interpret yields `UNKNOWN` for every conclusion that depends on it, never `PASS`.
4. Uncomputed parameters (timings, rates, demands, durations, costs) are **declared assumptions**, listed in the envelope with their source (`vendor-profile-default`, `user-declared`, `observed:<evidence>`) and confidence.
5. No hard-coded outcomes. Every event, state transition and verdict must be derivable from model state, engine rules and declared parameters. Authored text may prompt a user but never asserts a fact about the simulated estate.
6. Simulation is a fundamental capability, not a by-product of validation. The same engines, levels and envelope apply to interactive simulation, scenarios, training and validation.

## 2. Fidelity levels

| Level | Name | What is produced | Engines (see SIMULATION_ENGINE §2) | Example claim permitted |
|---|---|---|---|---|
| **F0** | Declared | Consistency and lint over declared facts | Check plugins | "fw-1 is declared with management reachable from the internet." |
| **F1** | Logical | Availability under failure sets via typed requirements (mandatory, any-of, k-of-n), three-valued | Logical engine | "Given declared dependencies, losing db-1 makes Payments unavailable." |
| **F2** | Configuration-derived | Steady-state behaviour computed from configurations and declared parameters: L3 control and data plane, ACL/NAT, reachability (Batfish); L2 broadcast domains and, post-MVP, steady-state STP (in-house L2 engine); service configuration semantics (DNS resolution, DHCP scopes); flow-level utilization from declared demands | Network (Batfish) adapter, L2 engine, service-config engines, capacity engine | "With the candidate configs, no path permits TCP/5432 from `users` to `db`; the baseline had 3." / "Under declared demands, link core-1↔agg-2 reaches 132% after agg-1 fails." |
| **F3** | Temporal | Ordered state transitions over simulated time with declared durations: scenarios, plans, failovers, reboots, recoveries, adversary steps, synthetic telemetry | Temporal kernel and scenario engine, security engine | "Under declared reboot time 6 min and plan W, Payments has 0 min outage and 42 min of reduced redundancy." |
| **F4** | Emulated or executed in isolation | Real software in an isolated lab: NOS images (containerlab), FRR, Linux bridges and namespaces, real Linux services, lightweight VMs; observed behaviour of a bounded subgraph | Lab runner (opt-in tier; internal calibration from Increment 2) | "In emulation (FRR 9.x, Linux bridge STP), all 4 BGP sessions established and the root bridge was sw-core-1." |
| **F5** | Observed | Evidence imported from the customer's real environment or pipelines: restore tests, canary results, flow logs, hit counts, performance measurements | Evidence import | "Restore of `ledger` verified on 2026-10-04 in 38 min (operator-supplied evidence)." |

The levels are not a ranking of usefulness. Results combine levels. The envelope states the level per check.

## 3. Capability fidelity matrix

✔ = computed at that level · *decl* = from declared parameters · ✘ = not available at that level · *P#* = increment in which it arrives. Anything not marked for a level is `NOT_EVALUATED` there.

| Behaviour | F0 | F1 | F2 | F3 | F4 | Increment / class |
|---|---|---|---|---|---|---|
| Dependency outage propagation (k-of-n) | – | ✔ | flow-coupled | over time | – | P1 core |
| Redundancy capacity of survivors | – | ✘ (assumed) | compute N+1, link utilization *(decl demands)* | – | – | P4 |
| Static / connected / OSPF / IS-IS / BGP steady state | lint | – | ✔ (Batfish-supported features) | – | ✔ | P2 core |
| Protocol convergence time | – | – | ✘ | *decl* | observed (indicative) | P8 adv. |
| ACL / zone firewall / NAT | lint | – | ✔ | – | ✔ | P2 core |
| App-ID, user-ID, URL, IPS signatures in policy | – | – | **UNKNOWN** | – | – | not computable |
| VLAN config, trunks, SVIs, L2 broadcast domains | ✔ lint | – | ✔ (in-house L2) | – | ✔ | P2 core |
| Spanning tree (steady-state roles, root) | lint | – | ✔ P5 (in-house, calibrated) | convergence *decl* | ✔ (Linux bridge/mstpd, NOS) | P5 post-MVP |
| MAC learning, flooding, aging | – | – | assumed learned | – | ✔ | P8 adv. |
| L2 loop detection | – | – | ✔ P5 (topology + STP state) | – | storm observed | P5 / P8 |
| Broadcast storm impact on hardware | – | – | ✘ | ✘ | qualitative only | out of scope (quantitative) |
| DNS / DHCP as dependencies and reachability | – | ✔ | UDP/53, relay paths | – | – | P3 core |
| DNS resolution, DHCP scope semantics | lint | – | ✔ P5 (service-config engines) | – | real BIND/Unbound/Kea | P5 / P8 |
| Link utilization, oversubscription after failure | – | – | ✔ P4 *(decl demands)* | – | – | P4 |
| Static path latency | – | – | ✔ P4 *(decl link/device latency)* | – | – | P4 |
| Packet-level congestion, loss, jitter | – | – | ✘ | ✘ | indicative only | external integration |
| IDS/IPS sensor coverage | lint | – | ✔ P6 (paths through sensors) | – | – | P6 |
| Detection logic coverage (Sigma) on synthetic telemetry | – | – | – | ✔ P6 | Suricata on generated traffic P8 | P6 / P8 |
| Host reboot, package update, firmware lifecycle | – | – | – | ✔ P1 *(decl durations)* | microVM canary P8 | P1 core |
| Host listeners and host firewall | lint | – | ✔ P5 (where supported) | – | ✔ | P5 |
| Endpoint groups in scenarios | – | ✔ | reachability | ✔ P6 | microVM P8 | P6 |
| Application compatibility | declared constraints P4 | – | – | – | customer suites in microVM P8 | F5 import P4 |
| DR: RPO/RTO achievability | – | – | – | ✔ P4 | – | "verified" needs F5 |
| Vulnerability applicability | ✔ (version ranges) | – | reachability-aware exposure P3 | – | – | P0/P3 core |
| Adversary step success | – | declared flows | config reachability | sequencing P6 | – | P6 |
| Synthetic security telemetry | – | – | – | ✔ P6 synthetic OCSF | – | P6 |
| Declared cost aggregation | ✔ P4 *(decl)* | – | – | – | – | P4 |

## 4. Result envelope (mandatory)

```json
{
  "envelope": {
    "run_id": "run_…",
    "revisions": {
      "baseline":  {"revision_id": "rev_01J…", "manifest_id": "man_sha256…"},
      "candidate": {"revision_id": "rev_01J…", "manifest_id": "man_sha256…"}
    },
    "engines": [{"name": "logical", "version": "2.0.0"}, {"name": "batfish", "version": "<image digest>"}],
    "profile": {"id": "network-change", "version": 1},
    "fidelity": {"reachability.declared_flows": "F2", "service.impact": "F1"},
    "assumptions": [{"id": "A-LOG-REDUNDANCY-CAPACITY", "text": "Surviving redundancy members have sufficient capacity.", "source": "engine", "confidence": "n/a"},
                    {"id": "A-TMP-REBOOT", "text": "Reboot duration 6 min", "source": "vendor-profile-default:linux-server", "confidence": "low"}],
    "unknowns": [{"entity": "fw-2", "reason": "12 unparsed lines in security policy stanza", "affects": ["policy.newly_permitted"]}],
    "not_evaluated": [{"check": "l2.stp", "reason": "engine not available in this deployment", "gating": false}],
    "coverage": {"reachability.declared_flows": {"evaluated": 40, "total": 40}, "spof.delta": {"evaluated": 415, "total": 415}},
    "pinned": {"profile_versions": {"network-change": 1}, "vendor_profiles": {"paloalto.panos.10": "1.3.0"}, "seed": 42},
    "run_state": "completed | cancelled | error",
    "terminal": {"sealed_at": "…", "plan_digest": "sha256…", "result_set_digest": "sha256…", "attempt": 2},
    "cache_hits": ["reachability.declared_flows"],
    "generated_at": "…", "inputs_digest": "sha256…"
  },
  "result": { "aggregate": "PASS | FAIL | UNKNOWN | INCOMPLETE | ERROR", "checks": [ … ] }
}
```

**Revision identity in the envelope.** `revision_id` identifies the history node that was analysed (who and when, ancestry). `manifest_id` identifies the content. Engines compute from content only, so cached engine results are keyed by workspace, **effective-state digest** (manifest plus scenario overlay plus assumptions, §5.2.2), engine version and parameters ([ADR-0002](adr/0002-revision-history-and-content-manifests.md); corrected in Project Phase 3.1, SIM-01: a key of `manifest_id` alone returned pre-failure results after a simulated failure).

**Project Phase 3.1 (ENG-01).** `run_state` has three terminal values; `budget_exhausted` and `engine_failure` are reasons on `NOT_EVALUATED` checks, not run states. `terminal` is the sealed record of §5.2.3, and every surface renders it unchanged.

**Rendering rules.** (a) Approval and simulation views render fidelity, assumptions, unknowns and not-evaluated items adjacent to verdicts. (b) Exports and webhooks carry the envelope unchanged. (c) The UI never joins results with current model state; it fetches the referenced revision.

## 5. Verdicts and aggregation

### 5.1 Check verdicts

| Verdict | Meaning |
|---|---|
| `PASS` | Fully evaluated at its stated fidelity; the condition holds. |
| `FAIL` | Fully evaluated; the condition is violated. Includes a witness (flow, path, rule, interval, event chain). |
| `UNKNOWN` | Evaluation ran but depended on **input the engine could not interpret** (unparsed config stanzas, unsupported policy features such as App-ID, unknown rule types). Lists the blocking unknowns. Engine failures are not `UNKNOWN`; they are `NOT_EVALUATED`. |
| `NOT_EVALUATED` | The check could not be fully evaluated: no available engine at an enabled fidelity (engine not deployed, vendor profile lacks the capability); the engine failed, crashed or timed out; the run was cancelled; or the budget was exhausted. **This includes partial coverage:** a check that evaluated less than 100 % of its scope and found no violation is `NOT_EVALUATED (partial: x/y)`, never `PASS`. |
| `NOT_APPLICABLE` | The check's scope selector matches no entity that the change creates, modifies, deletes or affects, as computed by the conservative scoping rules of [CHANGE_VALIDATION §4.2](CHANGE_VALIDATION.md). Listed with the reason. |

### 5.2 Aggregate verdict (corrected in Project Phase 3.1: ENG-01)

The aggregate is computed **once**, inside the transaction that seals the run (§5.2.3), over the
**sealed check plan**: the set of gating and non-gating checks fixed when the run was created. A
planned check with no accepted result is treated as `NOT_EVALUATED (missing)`. Rules are evaluated
in this order; **the first matching rule wins.**

| # | Condition | Aggregate |
|---|---|---|
| 1 | The run ended by a system error (orchestrator fault, integrity violation, seal failure) | **ERROR** |
| 2 | Any gating check is `FAIL` **with a witness** | **FAIL** |
| 3 | The run was cancelled | **INCOMPLETE** (reason `cancelled`) |
| 4 | Any gating check is `NOT_EVALUATED`, partial, conflicting, or has no accepted result | **INCOMPLETE** |
| 5 | Any gating check is `UNKNOWN` | **UNKNOWN** |
| 6 | The plan has no gating checks, or every gating check is `NOT_APPLICABLE` | **INCOMPLETE** (reason `nothing gating was evaluated`) |
| 7 | Every gating check is `PASS` or `NOT_APPLICABLE` with a recorded proof, and at least one is `PASS` | **PASS** |

Consequences:
- **Only rule 7 yields `PASS`.** A missing, late, rejected, partial, conflicting or cancelled result
  can never produce `PASS` (fixture `tests/fixtures/phase3_1/verdict_truth_table.json`, T01 – T22).
- A `FAIL` without a witness is rejected at publication and the check stays `NOT_EVALUATED`.
- *(Project Phase 3.2)* A result whose verdict is not one of `PASS`, `FAIL`, `UNKNOWN`,
  `NOT_EVALUATED`, `NOT_APPLICABLE` (exact strings) is rejected at publication as malformed. The
  aggregator is defensive: a stored result with an invalid verdict, or a stored `FAIL` without a
  witness, counts as `NOT_EVALUATED`, and an unknown run state yields `ERROR`. Invalid data can never
  produce `PASS`.
- Preflight binds each question ID to its scope cardinality. A zero-cardinality exemption also
  records the selector evidence reference for that question in the sealed plan. A worker returning
  `NOT_APPLICABLE` must echo that reference. A missing or mismatched proof leaves the question
  unevaluated, including when another question in the same check passed.
- A result carries integer counts `0 <= evaluated <= total` with `total` equal to the planned
  cardinality. A positive verdict requires complete, nonempty coverage. One atomic answer can
  supply its implicit 1/1. Multi-member questions require explicit coverage for success. Persist
  the counts, proof reference, verdict, witness and digest. Compare all fields on retry and
  validate them against the plan again when sealing. A witnessed violation can count with
  positive partial coverage. A check with an empty question list uses its own sealed selector proof.
- Two accepted results for the same check that disagree are a conflict; the check counts as
  `NOT_EVALUATED (conflict)`. An identical replay of the same logical result is idempotent.
- A gating `FAIL` outranks cancellation: a confirmed witness is valid evidence even in a cancelled run.
- Non-gating `UNKNOWN`/`NOT_EVALUATED` results never change the aggregate. They are always listed.
- **Verdicts are technical and never edited by humans.** There is no "waiver" that turns a verdict into `PASS`. Accepting a change whose aggregate is not `PASS` is a separate, audited **risk acceptance** in the change lifecycle ([CHANGE_VALIDATION §1.1](CHANGE_VALIDATION.md)). The verdict stays as computed in every report, export and webhook.

*History.* The Project Phase 2 table had five rules, no `ERROR`, no plan, no seal, and no treatment
of missing results or cancellation in the aggregate itself. The Project Phase 3 review (finding
ENG-01) showed that it could yield `PASS` for a cancelled run. Run on the Project Phase 3.1 truth
table by a surface that recomputes from the results it has received, it differs from the corrected
rule in ten cases. Seven are false `PASS` (T05, T07, T12, T13, T20, T21, T22). Three are `FAIL` where the
corrected rule gives `PASS` after a sealed run or `INCOMPLETE` (T17, T18, T19).
`SupersededRuleTest` in `tests/test_p31_verdict_and_fencing.py` reproduces this.

### 5.2.1 Partial results, failures and cancellation (Project Phase 2 finalization: F-07, F-08, F-10; revised Project Phase 3.1)

| Situation | Check verdict | Effect on aggregate |
|---|---|---|
| A violation was found before coverage completed | `FAIL` with witness, coverage recorded | `FAIL` (a confirmed witness is valid evidence) |
| Coverage < 100 % and no violation found (budget, sampling, partial timeouts) | `NOT_EVALUATED (partial x/y)` | `INCOMPLETE` if gating |
| Engine unavailable, crashed, OOM, timed out | `NOT_EVALUATED (engine-failure: <reason>)` | `INCOMPLETE` if gating |
| Planned check with no accepted result at seal time | `NOT_EVALUATED (missing)` | `INCOMPLETE` if gating |
| Result arrives after the run is terminal, from a stale attempt, or for an unplanned check | rejected and logged; not a check verdict | none |
| Run cancelled by user or system | Completed checks keep their verdicts; others `NOT_EVALUATED (cancelled)` | `INCOMPLETE` unless a gating `FAIL` exists |
| Orchestrator or seal failure | run state `ERROR` | `ERROR` |
| Input not interpretable | `UNKNOWN` | `UNKNOWN` if gating (after FAIL and INCOMPLETE rules) |

No path from an unavailable engine, unsupported capability, missing configuration, exhausted budget, cancellation, missing result or partial analysis can yield `PASS`. Every check result carries `coverage = {evaluated, total}`. `PASS` requires `evaluated == total > 0` for the planned scope.

### 5.2.2 Run pinning, effective state and cross-engine consistency (F-09; revised Project Phase 3.1: SIM-01)

At creation, a run pins its manifests, engine versions and digests, profile and vendor-profile versions, assumption set and seed. All engines in the run read only the pinned manifests. An engine upgraded or re-registered during the run does not affect it. If a pinned engine becomes unavailable, its pending checks become `NOT_EVALUATED (engine-failure)`. Results from different manifests or engine versions are never combined in one aggregate.

Within a scenario run, pinning the manifest is not enough: simulated events change the state engines
must answer about. Every engine request and result is therefore bound to the **effective-state
digest** `sha256(canonical{manifest, overlay, assumptions})`, where the overlay is the set of
simulated state facts (link down, process stopped, route withdrawn) in force at that simulated
instant. The **result identity** is `(question, effective-state digest, engine id and version)`.
A result is cached, reused and accepted only under that identity; a result computed for a different
digest is stale and rejected. The event-kernel contract that produces and consumes these digests is
in [SIMULATION_ENGINE §5.2](SIMULATION_ENGINE.md).

### 5.2.3 Single authoritative terminal state (Project Phase 3.1: ENG-01)

- A run has exactly one terminal record: `{state ∈ COMPLETED | CANCELLED | ERROR, aggregate, sealed_at, plan digest, result set digest}`.
- Every transition to a terminal state is a single compare-and-set from `RUNNING` inside one
  transaction that also computes the aggregate (§5.2) from the accepted results. Cancellation,
  finalization and system error race through the same compare-and-set; exactly one wins and the
  others observe the sealed record.
- After the seal, no result, event or effect for the run is accepted
  ([TARGET_ARCHITECTURE §6.2](TARGET_ARCHITECTURE.md)).
- API, CLI exit code (§5.4), report, export, webhook and UI are **projections** of the sealed record
  and never recompute a verdict.

### 5.3 Preflight

Before a validation or scenario run is queued, the orchestrator computes which gating checks can be evaluated, using the engine registry ([ADR-0014](adr/0014-engine-contract-and-capability-registry.md)) and the vendor-profile capabilities of in-scope entities. If any gating check would be `NOT_EVALUATED`, the API returns `422 profile-not-runnable` listing the missing engines and capabilities, unless the request sets `allow_incomplete: true`. Then the run proceeds and can at best be `INCOMPLETE`.

### 5.4 CLI exit codes

`0` PASS · `1` FAIL · `2` UNKNOWN · `3` INCOMPLETE · `10` usage error or run `ERROR`. There is no flag that maps a non-`PASS` aggregate to exit code 0.

## 6. Determinism and reproducibility

- Engines are pure functions of (manifests, parameters, engine version, seed). F4 and F5 are observational and recorded as evidence, never re-derived.
- Pseudo-random elements use a recorded seed (PCG64).
- External engines are pinned by image digest per release. An upgrade is a versioned engine change. Stored runs keep their original engine versions.
- Reference cases (§7) run in CI on every engine change. Output deltas require approval.

## 7. Calibration and reference cases

Tests prove that code does what it says, not that the model matches reality. Every fidelity claim in §3 must be backed by reference cases under `tests/reference/`:

| Level | Reference case source | Oracle |
|---|---|---|
| F1 | Hand-built graphs plus the audit's 3,024-case random oracle | Independent fixpoint implementation |
| F2 (L3) | Small lab topologies (2–8 devices) per supported vendor profile | Results observed in the **FRR / network-namespace calibration harness** (Increment 2, CI), or vendor documentation examples |
| F2 (L2/STP) | Switch topologies with priorities and costs | Linux bridge (802.1D) and `mstpd` (RSTP/MSTP) in namespaces. Vendor-specific behaviour (PVST+) from documentation or NOS images where licensed |
| F2 (services) | Zone files and resolver configs; DHCP scopes | Real BIND/Unbound/Kea in namespaces |
| F2 (capacity) | Analytic demand/path cases | Hand-computed utilization |
| F3 | Plan timelines with analytically known outage windows | Hand-computed timelines |
| Security | Playbooks on known topologies | Independently computed reached-host sets |

A vendor profile or engine may advertise a capability at a fidelity **only** after its reference cases pass (DEVICE_CAPABILITY_MODEL §5). CI enforces this.

## 8. Forbidden claims

The product, documentation, UI copy and marketing must not state or imply:
- that a result is a live "digital twin";
- computed convergence time, packet loss, jitter or queueing, or hardware resource exhaustion, without a stated calibrated model. Declared parameters must be shown as declared;
- "DR verified", "compliant" or "certified" without F5 evidence and named attestation;
- that synthetic telemetry or emulation demonstrates production detection efficacy or production performance;
- any metric combining quantities of different units into one score;
- that a spike, test, calibration or approval occurred without a linked, verifiable artifact.

A documentation lint for these phrases is an Increment 0 deliverable: `scripts/check_claims.py`, run in CI (2026-12-12). It covers product-facing text (README, top-level and product docs, website, console); review and architecture records are exempt because they discuss these claims to reject them.
