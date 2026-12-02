# Simulation fidelity

**Status:** Proposed. **Precedence:** Highest after ADRs. Every other document defers to this one on what a result may claim.

## 1. Principle

A CyberForge result is evidence only to the extent that its fidelity is known and stated. Therefore:

1. Every analytical result carries a **fidelity level** and a **result envelope** (§4).
2. Absence of a model for a behavior yields `NOT_EVALUATED`, never `PASS`.
3. A modeled construct that the engine could not interpret (an unparsed config line, an unknown rule type) yields `UNKNOWN` for every conclusion that depends on it, never `PASS`.
4. Parameters that are not computed (timings, rates, durations) are **declared assumptions**. They are listed in the envelope with their source (`vendor-profile-default`, `user-declared`, `observed:<evidence>`).
5. No hard-coded outcome. Every event, state transition and verdict must be derivable from model state, engine rules and declared parameters. Authored text may *prompt* a user but can never assert a fact about the simulated estate (closes audit A14).

## 2. Fidelity levels

| Level | Name | What is computed | Engine | Typical runtime | Example claim permitted |
|---|---|---|---|---|---|
| **F0** | Declared | Consistency and lint over declared facts | Check plugins | ms | "fw-1 is declared with management reachable from the internet." |
| **F1** | Logical | Availability of entities under failure sets, via typed dependency requirements (mandatory, any-of, k-of-n) | Logical engine (existing `core.propagate`, extended) | ms–s | "Given the declared dependencies, losing db-1 makes Payments unavailable." |
| **F2** | Configuration-derived | Steady-state control plane (RIB/FIB from BGP, OSPF, static, connected), ACL/firewall decisions, NAT, end-to-end reachability, computed from device configurations | Batfish via network adapter | s–min | "With the candidate configs, no path permits TCP/5432 from zone `users` to zone `db`. In the baseline, 3 did." |
| **F3** | Temporal | Ordered state transitions over simulated time with declared durations: plans, failovers, reboots, recoveries | Deterministic event kernel | ms–s | "Under the declared reboot time of 6 min and wave plan W, Payments has 0 min outage and 42 min at reduced redundancy." |
| **F4** | Emulated | Real network OS / routing software running in an isolated lab for a selected subgraph; observed sessions, routes, probes | Containerlab (Phase 7) | min | "In emulation with image X, all 4 BGP sessions re-established within the observation window." |
| **F5** | Observed | Evidence imported from real execution outside CyberForge: restore tests, canary updates, flow logs, hit counts | Evidence import | n/a | "A restore of DataStore `ledger` was verified on 2026-10-04 in 38 min (operator-supplied evidence)." |

The levels are **not a ranking of value**. F1 answers most resilience questions adequately. F2 is required for network change validation. A result may combine levels; the envelope lists the level per check.

## 3. Capability fidelity matrix

What each level can and cannot evaluate. Anything not listed for a level is `NOT_EVALUATED` at that level.

| Behavior | F0 | F1 | F2 | F3 | F4 | Notes |
|---|---|---|---|---|---|---|
| Dependency outage propagation | – | ✔ | via flow coupling | over time | – | k-of-n from Phase 1 |
| Redundancy (any-of, k-of-n) | – | ✔ | path redundancy | failover timing (declared) | observed | capacity of survivors **not** modeled |
| Static / connected routing | lint | – | ✔ | – | ✔ | |
| BGP / OSPF / IS-IS best path | lint | – | ✔ (Batfish-supported features) | – | ✔ | timers, dampening and convergence time: **not modeled at F2** |
| Protocol convergence time | – | – | ✘ | declared parameter | observed | |
| ACL / zone firewall policy | lint | – | ✔ | – | ✔ | App-ID, user-ID, URL, IPS: **UNKNOWN** |
| NAT | – | – | ✔ (supported forms) | – | ✔ | |
| VLAN membership → L3 adjacency | lint | – | ✔ (with L1 topology) | – | ✔ | |
| Spanning tree, MAC learning, loops | – | – | ✘ | ✘ | partially | **NOT_EVALUATED** (open decision D-05) |
| Latency, bandwidth, congestion, QoS | – | – | ✘ | ✘ | ✘ | out of scope |
| Load-balancer health/persistence behavior | lint | members as k-of-n | VIP reachability (F5 BIG-IP, A10 where Batfish supports) | health-check timers (declared) | – | |
| Host reboot / patch / firmware lifecycle | – | – | – | ✔ state machine, declared durations | VM (Phase 7) | application compatibility: never simulated |
| DR: RPO/RTO achievability | – | – | – | ✔ against declared protection and procedure | – | "verified" requires F5 |
| Vulnerability applicability | ✔ (version ranges) | – | reachability-aware exposure | – | – | exploitability not simulated |
| Adversary step success | – | reachability via declared flows | reachability via configs | sequencing | – | no real exploitation |
| Security telemetry | – | – | – | synthetic, state-derived OCSF | – | not production telemetry |

## 4. Result envelope (mandatory)

Every analytical API response and every report section is wrapped:

```json
{
  "envelope": {
    "run_id": "run_…",
    "revisions": {"baseline": "rev_sha256…", "candidate": "rev_sha256…"},
    "engines": [{"name": "logical", "version": "2.0.0"}, {"name": "batfish", "version": "<image digest>"}],
    "fidelity": {"check:reachability.zone-pairs": "F2", "check:service.availability": "F1"},
    "assumptions": [{"id": "A-LOG-REDUNDANCY-CAPACITY", "text": "Surviving redundancy members have sufficient capacity.", "source": "engine"},
                    {"id": "A-TMP-REBOOT", "text": "Reboot duration 6 min", "source": "vendor-profile-default:linux-server"}],
    "unknowns": [{"entity": "fw-2", "reason": "12 unparsed lines in security policy stanza", "affects": ["check:policy.diff"]}],
    "coverage": {"entities_evaluated": 412, "entities_total": 415, "budget_exhausted": false},
    "not_evaluated": ["spanning-tree", "latency"],
    "generated_at": "…", "parameters_digest": "sha256…"
  },
  "result": { … }
}
```

**Rules.** (a) The UI must render fidelity, assumptions and unknowns adjacent to verdicts. They cannot be hidden behind a "details" toggle on approval views. (b) Exports and webhooks carry the envelope unchanged. (c) A run is reproducible: the same revisions, engine versions and parameters must produce the same result (§6).

## 5. Verdict semantics

| Verdict | Meaning |
|---|---|
| `PASS` | The check was fully evaluated at its stated fidelity and the condition holds. |
| `FAIL` | Fully evaluated, and the condition is violated. Includes a witness (a flow, path, rule or timeline interval). |
| `UNKNOWN` | Evaluation depended on uninterpretable input. Lists the blocking unknowns. |
| `NOT_EVALUATED` | No engine at an enabled fidelity can answer this check. |

Aggregation for a change: any `FAIL` → **FAIL**. Otherwise any `UNKNOWN` on a **gating** check → **UNKNOWN** (requires a named human waiver). Otherwise **PASS**. `NOT_EVALUATED` items are listed but never upgrade a verdict.

## 6. Determinism and reproducibility

- Engines are pure functions of (revisions, parameters, engine version, seed).
- Pseudo-random elements (background telemetry, tie-breaking) use a recorded seed.
- Batfish is pinned by image digest per release. Upgrading it is a versioned engine change, and stored runs keep their original version.
- Reference cases (§7) are re-run in CI on every engine change, and any output delta must be approved.

## 7. Calibration and reference cases

The audit's central lesson: tests prove the code does what the code says, not that the model matches reality. Every fidelity claim in §3 must be backed by **reference cases** stored under `tests/reference/` (Phase 0 creates the structure):

| Level | Reference case source | Oracle |
|---|---|---|
| F1 | Hand-built graphs plus the existing 3,024-case random oracle | Independent fixpoint implementation (from the audit) |
| F2 | Small lab topologies (2–8 devices) with configs for each supported vendor profile | Expected RIB/reachability recorded from an **F4 run of the same configs** (FRR/SR Linux free images) or vendor documentation examples |
| F3 | Plan timelines with analytically known outage windows | Hand-computed timelines |
| SEC | Playbooks on known topologies | Expected reached-host sets computed independently |

A vendor profile may advertise F2 support for a capability **only** after its reference cases pass (DEVICE_CAPABILITY_MODEL §3).

## 8. Forbidden claims

The product, documentation, UI copy and marketing must not state or imply:

- that a result is a "digital twin" or reflects live state;
- predicted convergence time, latency, throughput, packet loss or MTTR as computed values;
- "DR verified", "compliant" or "certified" without F5 evidence and named reviewer attestation;
- that synthetic telemetry demonstrates detection efficacy in production;
- any metric that combines quantities of different units into one score.

The `docs/` lint in CI (Phase 0) searches product copy for a deny-list of these phrases.
