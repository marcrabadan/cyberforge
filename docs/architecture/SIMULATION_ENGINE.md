# Simulation engine

**Status:** Proposed. Revised in the corrective review: engine contract, extended engine catalogue, technology complementarity, kernel in Increment 1. **ADRs:** [0003](adr/0003-multi-fidelity-engines-and-result-envelope.md), [0005](adr/0005-in-house-deterministic-event-kernel.md), [0007](adr/0007-emulation-and-isolated-execution-tier.md), [0008](adr/0008-typed-dependency-requirements.md), [0009](adr/0009-state-derived-synthetic-telemetry.md), [0014](adr/0014-engine-contract-and-capability-registry.md), [0015](adr/0015-in-house-layer2-engine.md).

"Simulation engine" is a set of engines behind one contract, coordinated by orchestrators (scenarios, validation, training). There is no monolithic simulator, and no engine owns model facts.

## 1. Engine contract (summary of ADR-0014)

| Element | Meaning |
|---|---|
| `descriptor()` | Name, version or digest, fidelity levels, determinism class, capability coverage `(capability_id, question_kind, profiles)`, required inputs, resource and isolation class, availability |
| `plan(request, ModelView)` | Pure preflight: per question, answerable or `not_evaluated(reason)`; coverage and cost estimate |
| `execute(plan, ctx)` | Normalized results and envelope fragments only |
| `ctx` limits | Wall-clock budget, memory class, max questions/events; a cooperative `ctx.cancelled()` flag checked at safe points. Engines return partial results with exact coverage; they never claim completeness they did not reach. |
| `ModelView` | Read-only projection of a manifest; filtered by scope |
| Observations | F4/F5 outputs; promoted into the model only via change sets |
| Registry | `(capability, question_kind) → engines × fidelity`; the orchestrator selects per profile policy |
| Conformance | Determinism per class, honest preflight, normalized types, reference cases |

**Composition rule.** Engines communicate only through normalized result types, via the orchestrator. For example, the logical engine consumes `FlowVerdict`s produced by the network engine; it never calls Batfish.

## 2. Engine catalogue

| Engine | Fidelity | Class | Increment | Answers | Explicit limits |
|---|---|---|---|---|---|
| **Logical** | F1 | in-process | 1 | Availability under failure sets (k-of-n, three-valued), explanations, SPOF, common mode | Survivor capacity assumed (until capacity engine) |
| **Temporal kernel + scenario runtime** | F3 | in-process | 1 | Scenarios, plans, lifecycle machines, availability intervals, checkpoints, branches | All durations declared |
| **Network L3 (Batfish adapter)** | F2 | service | 2 | Routing steady state, ACL/NAT, reachability, differential, sessions, failure forks | No timing, no App-ID/IPS, coverage-gated |
| **L2 (in-house)** | F2 | in-process | 2 (domains), 5 (STP, loops) | VLAN broadcast domains, trunk consistency, steady-state STP roles, loop witnesses | Learning assumed; no convergence timing; no storm magnitude |
| **Services (in-house)** | F2 | in-process | 3 (relay paths via L3), 5 | DNS resolution from zone and resolver data; DHCP scope sizing and relay; host listeners | Implementation-specific resolver behaviour (caching, EDNS quirks) not modelled |
| **Capacity (in-house)** | F2 *(declared inputs)* | in-process | 4 | Link utilization per declared demand over computed paths (normal and failure), static path latency, compute N+1, declared cost aggregation | No packet-level dynamics; ECMP split assumed even unless declared |
| **Vulnerability** | F0 (+F2 exposure) | in-process | 0/3 | Applicability (univers), exposure via reachability, exposure deltas | Exploitability not simulated |
| **Security** | F3 synthetic | in-process | 6 | Adversary playbooks gated by reachability, credentials and controls; synthetic OCSF; Sigma evaluation; sensor coverage | No real exploits; telemetry realism limited to schema and causality |
| **Lab runner** | F4 | lab | 2 (CI calibration), 8 (opt-in) | Observed behaviour of bounded subgraphs | Indicative timing; licensed images required for commercial NOS |
| **External packet-level simulator adapter** | F2/F3 *(declared traffic model)* | service | post-Increment 8, on demand | Packet-level performance under a supplied traffic model | EXTERNAL INTEGRATION; results labelled with their traffic-model inputs |

## 3. How the technologies complement each other

Each technology covers a different question. None replaces the unified model, and all are reached through the contract.

| Technology | Role in CyberForge | Strength | Limitation | Fidelity |
|---|---|---|---|---|
| **Batfish** | L3 configuration analysis engine | Multi-vendor parsing; header-space reachability; differential and failure forks; seconds to minutes; no devices or licenses needed | Steady state only; vendor coverage varies; no L2/STP answers; no timing; JVM memory | F2 |
| **FRRouting** | (a) calibration oracle for F2 L3 reference cases; (b) stub neighbours in emulated subgraphs; (c) a real routing stack for `generic-router` labs | Free, real protocol implementations (BGP, OSPF, IS-IS) | Not a vendor OS; vendor-specific defaults differ | F4 |
| **Containerlab** | Orchestrates NOS containers, FRR and Linux nodes, and links for labs | Declarative topologies; broad NOS support | Images and licences; privileged host; resources per node | F4 |
| **Network namespaces / veth / Linux bridge / mstpd** | Lightweight lab fabric: L2 domains, real STP (802.1D kernel, RSTP/MSTP via mstpd), MAC learning, loop and storm observation; host networking for services | Very light; deterministic setup; free | Linux semantics, not vendor ASIC behaviour | F4 |
| **Linux infrastructure services** (BIND/Unbound, Kea/dnsmasq, nginx, PostgreSQL, Suricata) | Real service execution for calibration of the services engine and high-fidelity checks; IDS rule execution on generated traffic | Real implementations, free | Customer-specific products (e.g. Windows DNS, commercial IPS) not reproduced | F4 |
| **Lightweight VMs** (Firecracker / QEMU microvm / Cloud Hypervisor) | Kernel-level behaviour: kernel update canaries on customer images, endpoint OS images, application test suites | Real kernel isolation; fast boot | Needs KVM host; customer images and tests required; no hardware emulation of servers | F4 |
| **Discrete-event simulation (in-house kernel)** | The conductor: time, scenarios, plans, lifecycle, recovery, adversary sequencing; invokes other engines on state changes | Deterministic; checkpointable; cheap | Only as good as declared durations; no wall-clock coupling to labs | F3 |
| **Real isolated service execution** (lab runner) | Evidence that a specific behaviour occurs with real software in a bounded setting | Ground-truth observation within the lab | Not production; bounded size; indicative timing | F4 |
| **Customer evidence import** | Production-grounded facts: restore tests, flow logs, test results, performance measurements | Real-world grounding | Depends on customer processes | F5 |

**Typical escalation path:** answer at F1/F2/F3 in seconds; for high-risk items, confirm a bounded subgraph at F4; ground parameters with F5 where available. Each level's result is reported separately, never blended into one number.

## 4. Logical engine (F1)

For each entity *e*: `up(e) = base_up(e) ∧ ⋀_{r ∈ req(e)} sat(r)`, where `sat(r) = |{p ∈ providers(r) : up(p) ∧ edge_ok(r,p)}| ≥ k(r)`. Evaluation is three-valued (`UP/DOWN/UNKNOWN`, Kleene logic). `edge_ok` is `true` for non-flow requirements. For `FlowRequirement` it comes from F2 `FlowVerdict`s: if no F2 engine is available it is `true` with assumption `A-LOG-FLOW-UNVERIFIED`, and an F2 `UNKNOWN` makes it `UNKNOWN`. The solution is the greatest fixpoint of "up", equivalent to the audited least fixpoint of "down" in `core.propagate`, so legacy results are preserved. Extensions: k-of-n, three-valued states, incremental SPOF sweeps (reverse index, memoization), minimal cause explanations. Capacity of survivors comes from the capacity engine when present; otherwise it is assumption `A-LOG-REDUNDANCY-CAPACITY`.

## 5. Temporal kernel and scenario runtime (F3), Increment 1

- Integer-ms simulated clock; queue ordered by `(time, priority, sequence)`; plain-data state; pure versioned handlers; seeded PCG64; checkpoints at event boundaries.
- **Per-event processing:** pop the event; apply the handler (lifecycle machines from vendor profiles); if `base_up` changes, incrementally re-solve F1 on the affected subgraph; if the **effective state** changes (any fact in the overlay, not only the active configuration: link down, interface down, route withdrawn, HA failover, `config_loss`), compute the new effective-state digest and request the dependent F2 results for that digest; until they arrive and pass the epoch barrier (§5.2), the dependent flows are `NOT_EVALUATED` for the interval; append a causal log record. *(Corrected in Project Phase 3.1, SIM-01: the Project Phase 2 rule re-requested F2 only on an active-configuration change, so a simulated link cut kept the pre-failure flow verdict.)*
- **Event types:** `fail`, `restore`, `degrade`, `link_down`/`link_up`, `apply_change_set` (Inc 2), `drain`, `reboot`, `firmware_upgrade`, `package_update`, `timer_expired`, `ha_failover`, `plan_step_*`, `recovery_step_*` (Inc 4), `adversary_step` (Inc 6), `exercise_inject` (Inc 7), `inject_note` (no state effect).
- **Plans:** steps with prerequisites, declared durations and success conditions. Change plans, wave plans, recovery procedures and training timelines all use the same executor. The wave planner (Increment 3) is greedy with F1 verification; OR-Tools CP-SAT is optional if reference cases require it.
- **Bounds:** max events (1,000,000), max simulated duration (30 days), wall-clock budget (120 s per job, configurable). Exceeding a bound ends the run `completed` with aggregate `INCOMPLETE` and coverage stated (the unevaluated checks are `NOT_EVALUATED (budget)`).

### 5.1 Scenario DSL (custom scenarios, core MVP)

```yaml
id: core-switch-maintenance
kind: simulation            # simulation | change-plan | dr (Ph4) | security (Ph6) | exercise (Ph7)
revision: rev_01J…          # or branch:main@head
seed: 42
injects:
  - at: PT0S
    event: drain
    target: core-sw-1
  - at: PT2M
    event: firmware_upgrade
    target: core-sw-1
    args: {failure_mode: boot_loop}
observe:
  services: [payments, erp]
  flows: [erp-db]           # F2 flow verdicts per interval when Batfish is available
conditions:
  - id: payments-up
    check: service.available_throughout
    args: {service: payments}
```

Workbench operations: run, pause, step, checkpoint, branch from a checkpoint ("what if"), compare runs, export the event log.

### 5.2 Effective state, fact ownership and result binding (Project Phase 3.1: SIM-01)

| Concept | Contract |
|---|---|
| **Fact ownership** | Each fact kind has exactly one producer: `link_state` and `node_state` the kernel; `flow_verdict` the L3 engine (F2 or the reference L3 model); `service_state` F1. Any other write is refused and the run ends `ERROR`. Engines never write each other's facts. |
| **Effective-state digest** | `sha256(canonical{manifest_id, overlay, assumptions})`. The overlay is the set of kernel-owned facts in force. A link cut changes the digest while the manifest stays the same. |
| **Engine generation** | `(engine id, engine version, image digest)` as pinned by the run ([SIMULATION_FIDELITY §5.2.2](SIMULATION_FIDELITY.md)). |
| **Result identity** | `(question, effective-state digest, engine generation)`. Caches are keyed by workspace plus this identity. Cache hits and live answers must carry the same valid verdict and match the open request on every identity field. Discard invalid or unbound cache entries and recompute within the deadline. |
| **Dependency identity** | A derived fact (for example a service interval) records the result identities it consumed. For a provider, each required flow must pass. One proven failed flow takes that provider down. A service is up when enough distinct providers are proven up, and down when even all unresolved providers could not satisfy its quorum. |
| **Event ordering** | Events at the same simulated instant are applied together as one tick, ordered by the content key `(time, priority, kind, target)`, never by input order or worker arrival order. |
| **Epoch barrier** | After a tick, the kernel issues the requests for the new digest and waits until every one has a matching answer or the deadline passes. At the deadline missing or inapplicable required flows are unevaluated. If quorum remains undecided, a missing evaluation gives `NOT_EVALUATED`; otherwise an uninterpretable input gives `UNKNOWN`. The provider groups and quorum are part of checkpoint identity. |
| **Stale rejection** | An answer whose identity differs from an open request, or that arrives after its epoch is sealed, is rejected and logged. It never overwrites a sealed fact. |
| **Replay** | The canonical log (events, evaluations with identities, intervals) of a cold run, a warm-cache run, a checkpoint/resume run and a run whose same-instant inputs were permuted is byte-identical. Resume is refused if the engine generation or manifest differs from the checkpoint. |

Fixture: `tests/fixtures/phase3_1/simulation_timelines.json` with the reference model
`diagnostics/phase3_1/kernel.py`. A single-path link cut at t = 10 yields `DOWN` for
[10, 20); a dropped answer yields `NOT_EVALUATED` for [10, 20); a manifest-keyed cache (the Project Phase 2 key) yields `UP` for [0, 30), the false result the review reported.

**Project Phase 4 simplification.** One synchronous kernel in the worker process; no speculative
pre-computation of configuration variants; the only inter-step cache is the identity-keyed one above.

## 6. Failure propagation summary

| Layer | Mechanism | Fidelity |
|---|---|---|
| Entity → dependents | Requirements, three-valued fixpoint | F1 |
| Network element → flows | Batfish fork snapshots (deactivated nodes/interfaces) → `FlowVerdict` → `edge_ok` | F2 |
| L2 element → broadcast domains (→ attachments) | L2 engine recomputes domains, and STP roles from Increment 5 | F2 |
| Capacity | Rerouted demand → link utilization; host failure → compute N+1 | F2 declared (Inc 4) |
| Over time | Lifecycle transitions → incremental F1/F2 → intervals | F3 |
| Common mode | Shared upstream prerequisites; failure-domain tags (site, location, power feed) | F1 |

## 7. Vulnerability and exposure

Applicability with `univers` ranges and evidence precedence (most specific wins; all observations kept). Exposure = affected network-facing components × reachable-from zones (F2 where configs exist, F1 declared flows otherwise, labelled). Exposure deltas per change set. Ranking over the full population with visible rank keys and no composite score. Exploitability is not simulated.

## 8. Simulated vs emulated vs executed

| Behaviour | F1/F3 simulated | F2 computed | F4 emulated / executed | F5 imported |
|---|---|---|---|---|
| Service dependency outage | ✔ | flow-coupled | – | – |
| L3 routing/ACL/NAT steady state | – | ✔ Batfish | FRR/NOS | – |
| VLAN domains / STP steady state | – | ✔ in-house L2 | Linux bridge/mstpd, NOS | – |
| MAC learning, storms | – | assumed | ✔ observed | – |
| Convergence timing | declared | – | indicative | measured if supplied |
| DNS/DHCP behaviour | dependency | ✔ (Inc 5) | real BIND/Kea | – |
| Capacity, latency | – | ✔ declared demands (Inc 4) | – | measurements |
| Reboot/upgrade sequencing | ✔ | – | microVM canary | CI results |
| Application compatibility | – | declared constraints | customer suites in microVM | customer test results |
| Adversary behaviour, telemetry | ✔ synthetic | reachability | Suricata on generated traffic | – |
| DR restore | plan consistency | – | – | restore evidence |

## 9. Observability of engines

Engine timings, event counts, cache hit rates and memory high-water marks go to platform telemetry (job metrics), never into simulated event logs.

## 10. Simulation Workbench (first-class product workflow)

The Workbench is the **Simulate** pillar's primary interface. It is not a debugging view for validation. Every capability below operates on the same model, revisions and engines as validation.

| Capability | How it works | Model / engine mechanism | Increment |
|---|---|---|---|
| Manual infrastructure creation | Typed entity editor and topology canvas producing a draft change set; whole-revision validation feedback as you edit | Change sets (CHANGE_VALIDATION §2) | 1 |
| Imported enterprise infrastructure | Import adapters produce change sets; Workbench opens the resulting revision | `ingest/` | 1–2 |
| Interactive device configuration | Config editor per device; edits become `edit_config` ops in a draft; on save, parse coverage and F2 feedback (if Batfish is deployed) or `NOT_EVALUATED` (if not) | Vendor profiles, Batfish adapter | 2 |
| Free experimentation | Drafts and proposal branches are cheap (manifest dedup); nothing touches `main` until committed | Branches (ADR-0002) | 1 |
| Reproducible scenarios | Scenario DSL + pinned run inputs (SIMULATION_FIDELITY §5.2.2) + seed | Temporal kernel | 1 |
| Fault injection | Scenario injects: fail/restore/degrade, lifecycle failure modes, link/interface down, (Inc 6) adversary steps | Kernel event types (§5) | 1 |
| Configuration changes during a scenario | `apply_change_set` inject: materializes a candidate revision at simulated time *t*; engines re-evaluate the affected subgraph | Kernel + change sets | 2 |
| Snapshots and checkpoints | Model: revisions. Scenario: kernel checkpoints. These are distinct concepts with distinct IDs. | ADR-0002, ADR-0005 | 1 |
| Rollback | Model rollback = new revision pointing to an earlier manifest. Scenario rollback = branch from an earlier checkpoint. Neither mutates history. | §5, ADR-0002 | 1 |
| Scenario replay | Re-run with identical pinned inputs; byte-identical result is required for deterministic engines. If a pinned engine version is no longer installed, replay is refused with that reason (no silent substitution). | NFR-01 | 1 |
| Alternative branches | Proposal branches; scenario branches from checkpoints | ADR-0002, ADR-0005 | 1 |
| Before/after comparison | Diff of two revisions (structure) and of two runs (verdicts, intervals, flows, events); comparability rules apply | CHANGE_VALIDATION §7 | 1–3 |
| Dependency and blast-radius analysis | F1 failure sets with cause chains; F2 flow coupling from Inc 3 | Logical engine | 1, 3 |
| Evidence-based troubleshooting | Every state, verdict and event links to its cause chain, inputs (entity versions, config lines with provenance), assumptions and engine; path traces for flows | Envelope, causal event log | 1–2 |
| Fidelity transparency | Each panel labels the fidelity level of what it shows: modelled (F0/F1), configuration-derived (F2), temporal (F3), executed in isolation (F4), imported operational evidence (F5) | SIMULATION_FIDELITY §2 | 1 |

## 11. Run lifecycle

`created → running → (completed | cancelled | error)` (*corrected in Project Phase 3.1, ENG-01*). `budget_exhausted` and `engine_failure` are no longer terminal states; they are reasons recorded on `NOT_EVALUATED` checks, and the run still ends `completed` with aggregate `INCOMPLETE`. Exactly one terminal transition is accepted, by compare-and-set from `running` in the transaction that computes the aggregate ([SIMULATION_FIDELITY §5.2.3](SIMULATION_FIDELITY.md)); every terminal state persists partial results with coverage. Cancellation is cooperative: the orchestrator sets the flag, engines stop at safe points, and the kernel stops at the next event boundary and writes a final checkpoint. Lab runs (F4) are additionally torn down. A run is never resumed in place. "Resume" means a new run branched from the last checkpoint, recording its parent run.

## 12. Extensibility check: adding an engine without changing identity or persistence

Worked example (the Increment 5 services engine), showing what changes and what does not:

| Concern | Change required? |
|---|---|
| Revision, manifest, branch and change-set model | **No** |
| Persistence tables | **No** (results stored as normalized types in `check_results` / `sim_events`; caches keyed per TARGET_ARCHITECTURE §6.3) |
| API routes | **No** (checks and scenario conditions are data; capability shows up via the registry) |
| Entity schemas | **Additive only**: new entity kinds (`DnsZone`, `ResolverConfig`) as new versioned schemas; existing kinds unchanged |
| Engine registration, normalized result type `ResolutionResult`, checks, conformance suite, reference cases | Yes, and that is the whole change |

**Deliberately not built (avoid speculative extensibility):** no out-of-process plugin RPC, no engine marketplace, no dynamic loading of user code, no generic rules language for engines. Engines are Python packages compiled into the application and listed in a **static capability registry** (a versioned module, not a database table or plugin discovery); adding one is a code change and a release (*Project Phase 3.1 simplification*). An RPC boundary is introduced only when a concrete engine needs process isolation (Batfish and lab are already separate services behind thin adapters).
