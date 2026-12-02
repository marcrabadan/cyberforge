# Simulation engine

**Status:** Approved (2026-12-02). **ADRs:** [0003](adr/0003-multi-fidelity-engines-and-result-envelope.md), [0005](adr/0005-in-house-deterministic-event-kernel.md), [0008](adr/0008-typed-dependency-requirements.md), [0009](adr/0009-state-derived-synthetic-telemetry.md).

"Simulation engine" means the set of engines plus the orchestrator that composes them. There is no single monolithic simulator.

## 1. Components

| Engine | Fidelity | Input | Output | Origin |
|---|---|---|---|---|
| **Logical** (`engines/logical`) | F1 | Revision requirements, failure set, optional flow verdicts | Entity availability, failure paths, reduced-redundancy list, SPOFs | Evolved from `core.propagate` (kept) |
| **Network** (`engines/network`) | F2 | Revision device configs, L1 topology, questions | Normalized results: reachability, filter decisions, sessions, routes, diffs | Adapter over Batfish ([NETWORK_SIMULATION](NETWORK_SIMULATION.md)) |
| **Temporal** (`engines/temporal`) | F3 | Revision, plan or scenario, lifecycle machines, assumptions, seed | Event log, state intervals, service availability timelines | New, in-house kernel |
| **Security** (`engines/security`) | F3 (synthetic) | Revision, playbook, network results, controls, identities, seed | Adversary state, synthetic OCSF events, ground truth | New (Phase 6) |
| **Orchestrator** (`validation`, `scenarios`) | – | Analysis profile or scenario | Analysis run with envelope | New |

## 2. Logical engine (F1)

### 2.1 Semantics

For each entity *e*, `up(e) = base_up(e) ∧ ⋀_{r ∈ requirements(e)} sat(r)`, where `sat(r) = |{p ∈ providers(r) : up(p) ∧ edge_ok(r,p)}| ≥ k(r)`.

- `base_up(e)` is false iff *e* is in the failure set or is held down by the temporal engine.
- `edge_ok(r,p)` is true for non-flow requirements. For `FlowRequirement` it is the F2 verdict that the flow from consumer to *p* is permitted and routed. If F2 is unavailable, the term is `true` with the assumption `A-LOG-FLOW-UNVERIFIED` recorded. If F2 returned `UNKNOWN`, the requirement's result is `UNKNOWN`, and so is its consumer's result (three-valued logic, §2.2).

The solution is the **greatest fixpoint of "up"** starting from all-up minus failures, equivalent to the current least fixpoint of "down" (`core.propagate`). This preserves the audited semantics, including cycles that sustain each other only when nothing outside forces them down.

### 2.2 Three-valued evaluation

States are `UP`, `DOWN`, `UNKNOWN`, propagated with Kleene logic. A consumer with any mandatory `UNKNOWN` input and no `DOWN` input is `UNKNOWN`. This makes F2 uncertainty visible in business-service impact instead of being silently treated as healthy.

### 2.3 Extensions over the current implementation

| Extension | Phase |
|---|---|
| k-of-n requirements (replaces any-of only) | 1 |
| Three-valued states | 1 |
| Flow requirement coupling | 3 |
| Incremental re-evaluation for many failure sets (SPOF sweep) using the reverse index (`dependents_index`) and memoization per failure set | 1 |
| Explanations: minimal cause set per down entity (first cause path, as today, plus all exhausted requirements) | 1 |

The capacity of surviving members is **not** modeled (assumption `A-LOG-REDUNDANCY-CAPACITY`, always listed).

## 3. Temporal engine (F3)

### 3.1 Kernel

A **deterministic discrete-event kernel** ([ADR-0005](adr/0005-in-house-deterministic-event-kernel.md)):

- Simulated time is an integer number of milliseconds since run start. There is no wall-clock coupling.
- The event queue is a priority queue ordered by `(time, priority, sequence)`, where `sequence` is a monotonically increasing insertion counter. That makes ties deterministic.
- **State is plain data:** entity lifecycle states, timers and plan cursor. There are no Python generators or closures in state, so state can be serialized at any event boundary (checkpoints, branching and rollback).
- **Handlers** are pure functions `(state, event) → (state', [new events], [log records])`. Handlers are registered per event type, and each is versioned.
- Randomness comes only from a seeded PCG64 generator held in state.

### 3.2 Event processing and state transitions

```mermaid
flowchart LR
  Q[(event queue)] -->|pop min| H[handler]
  H --> S[state']
  H --> N[new events] --> Q
  H --> L[event log]
  S -->|availability-affecting change?| R[re-evaluate F1 for affected subgraph]
  R --> T[service availability intervals]
```

1. Pop the next event.
2. Apply its handler. Lifecycle transitions follow the profile state machines ([DEVICE_CAPABILITY_MODEL §4](DEVICE_CAPABILITY_MODEL.md)). Illegal transitions are errors, not silent no-ops.
3. If a transition changes `base_up` of any entity, re-run the logical engine incrementally on the affected subgraph and close or open **availability intervals** for affected services.
4. If a transition changes the *active configuration* of a network device (HA failover to a peer with different config, or `config_loss`), mark the F2 results for affected flows as stale. The orchestrator either evaluates the alternative config set in advance (pre-computed variants, preferred) or marks the dependent flows `UNKNOWN` for that interval.
5. Append a log record: `{t, event, cause_event_id, entity, from_state, to_state, assumptions_used[]}`. Every record has a causal parent, so any outcome can be traced back to an input.

### 3.3 Event types (initial)

`fail(entity, mode)`, `restore(entity)`, `drain`, `reboot`, `firmware_upgrade`, `package_update`, `timer_expired(kind, entity)`, `ha_failover(group)`, `plan_step_start/complete`, `recovery_step_start/complete`, `adversary_step` (Phase 6), `inject_note` (prompt only; no state effect).

### 3.4 Plans

A **plan** is an ordered or partially ordered set of steps with explicit prerequisites, durations (assumption references) and success conditions. Change-set execution plans (UC-02, UC-05, UC-06), recovery procedures (UC-08) and wave plans (UC-05) are all plans executed by the same plan executor.

**Wave planner (UC-05)** is a constraint solver, not a simulator. It builds waves greedily by criticality, then verifies each wave with F1 (no service below its requirement). Its output plan is then simulated in F3. If greedy search fails, a small CP-SAT model (OR-Tools, Apache 2.0) is used. This is an optional dependency, introduced only if greedy search proves insufficient on reference cases.

### 3.5 Bounds

Runs are bounded by max events (default 1,000,000), max simulated duration (default 30 days) and wall-clock budget (default 120 s per job). Exceeding a bound ends the run as `INCOMPLETE` with coverage stated.

## 4. Failure propagation summary

| Layer | Mechanism | Fidelity |
|---|---|---|
| Entity → dependents | Requirements (k-of-n), fixpoint | F1 |
| Network element → flows | Batfish with deactivated nodes/interfaces (fork snapshots) → flow verdicts → `edge_ok` | F2 |
| Over time | Lifecycle transitions → incremental F1 → availability intervals | F3 |
| Common mode | Shared upstream prerequisite analysis (existing `common_mode`), plus shared `Location`/`Site`/power feed failure-domain tags | F1 |

## 5. Vulnerability and exposure modeling

| Stage | Computation | Fidelity |
|---|---|---|
| Applicability | `Package`/OS/firmware version against advisory ranges via `univers`. Statuses: `affected`, `fixed`, `not_affected` (VEX), `unknown`. Every observation is kept, and precedence is: exact package evidence > asset-level declared version > unknown (fixes A8). | F0 |
| Exposure | For each affected finding with a network-facing component (`listening_ports` or a service flow), compute **reachable-from zones** using F2 reachability to the host's port. Without configs: declared zone trust plus declared flows, labeled F1. | F2 / F1 |
| Change effect | Exposure diff between baseline and candidate (a firewall change newly exposing a vulnerable service). | F2 |
| Not modeled | Exploitability, exploit reliability, compensating runtime protections beyond declared controls. | – |

Prioritization ranks the **full** population before paging (fixes D4). The ranking formula is published and its inputs listed. There is no opaque composite score: rank keys are shown as separate columns.

## 6. Scenario execution engine

A **scenario** is declarative YAML: initial state modifications, injects on a timeline, optional adversary playbook, success/failure conditions, and the analysis profile to run at checkpoints.

```yaml
id: dc1-loss
kind: dr
revision: rev_…            # or branch:main@head at start
seed: 42
injects:
  - at: PT0S
    event: fail
    target: {site: DC1}
procedures: [payments-recovery]
conditions:
  - id: rto
    check: service.restored_within
    args: {service: payments, within: PT4H}
  - id: rpo
    check: datastore.data_loss_within
    args: {datastore: ledger, within: PT15M}
```

Execution: the orchestrator creates a scenario run, the temporal kernel executes it, and conditions are evaluated against the event log and intervals. Results are wrapped in the envelope.

**Snapshot/rollback of simulation state:** checkpoints every N events (default 10,000) and at each inject. "Branch from checkpoint" creates a new run whose initial state is that checkpoint, with a recorded parent run. This supports "what if we had done X at minute 40".

Legacy exercise runs (incidents, missions) are not executed by this engine. They stay in the frozen `exercises` module until Phase 6 replaces the custom incident with a scenario kind.

## 7. Observability of the engine itself

Each run records engine timings, event counts, Batfish question timings, and memory high-water marks into platform telemetry (job metrics), never into the simulated event log.

## 8. Simulated vs emulated vs real execution

| Behavior | Simulated (F1/F3) | Computed from configs (F2) | Emulated (F4) | Real isolated software (F5 / Phase 7) |
|---|---|---|---|---|
| Service dependency outage | ✔ | | | |
| Routing/ACL/NAT steady state | | ✔ | ✔ (reference and optional) | |
| Protocol session establishment | | ✔ (compatibility) | ✔ (observed) | |
| Convergence timing | declared | | observed (indicative) | |
| Reboot/upgrade sequencing | ✔ (declared durations) | | | VM canary (optional) |
| Kernel/app compatibility | | | | ✔ only via customer image in VM |
| DR data restore | plan consistency | | | evidence import |
| Adversary behavior | ✔ synthetic | reachability | | ✘ (never real malware) |
| Security telemetry | ✔ synthetic OCSF | | | ✘ |
