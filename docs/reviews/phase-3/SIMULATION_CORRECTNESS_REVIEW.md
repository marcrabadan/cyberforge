# Simulation correctness review

**Reviewed baseline** `c8352e1510e51b01e92c2378ad5bc5747f80ea2d`. CyberForge implements a deterministic dependency closure. That is a useful engine to carry into a proof of concept. Its validated input is a set of failed assets and declared relationships. Reproducible forwarding, quorum under uncertain inputs, timed recovery and cross-engine simulation are separate contracts that have yet to be demonstrated. A review of the proposed algorithms can specify when those claims would be warranted. The experiment below exercises the checked-in Python functions. [Implemented graph model](../../../cyberforge/core.py#L386) · [Proposed solver and kernel](../../architecture/SIMULATION_ENGINE.md#L55)

## Fidelity and evidence boundary

| Class | Reviewed baseline | Proposed claim and conditions of use |
|---|---|---|
| F0 · declared | Asset types, addresses, peer attributes and controls are accepted by validators and inspected by rules. Imported or user-entered assertions carry different assurance than a live observation. | Report the declared fact, observation/import time when known, authority and scope. Turn conflicting or missing evidence into a stated uncertainty. An accepted peer address says nothing about whether a session is established. [Field validation](../../../cyberforge/core.py#L86) · [Peer lint](../../../cyberforge/designer.py#L127) |
| F1 · logical | Mandatory edges and any-of groups, including context-only links, produce affected sets with explanations. The probe below checked 31 possible root sets against explicit independent conditions. | Preserve this contract and qualify new k-of-n and three-valued states separately. Show provider identity, surviving alternatives, assumptions and whether the result requires a working network path. [Traversal](../../../cyberforge/core.py#L413) · [Typed requirements](../../architecture/adr/0008-typed-dependency-requirements.md#L11) |
| F2 · configuration-derived | The current outage solver does not inspect a router config, firewall policy, packet header or port state. The logical probe was insensitive to changing a recorded VLAN. | State the exact flow family, direction/transaction, admissible paths, local forwarding/VRF and L2 assumptions for a supported unresolved question. Any output depends on the actually registered engine/profile pair and its calibration. Bounded static load from declared demand is a conditional calculation. [Configuration and path engines](../../architecture/SIMULATION_ENGINE.md#L24) · [Network review](NETWORK_ARCHITECTURE_REVIEW.md) |
| F3 · simulated time | The incident runner advances five authored minutes per decision and inserts an event at revisions one and three. The single-asset probe emitted a symptom on a nonexistent dependent. The current score and timeline cannot calibrate failover, reboot or recovery duration. | Integer time, state-machine rules, explicit assumptions and checkpoint replay can deliver a testable scenario. The duration of an observed production outage, and the usefulness of synthetic activity as a detection metric, require separate evidence. [Current runner](../../../cyberforge/incidents.py#L56) · [Scripted event](../../../cyberforge/incidents.py#L104) · [Design](../../architecture/adr/0005-in-house-deterministic-event-kernel.md#L11) |
| F4 · isolated execution | A focused existing enterprise test exercised real local HTTP and a bounded UDP DNS query. The database, broker and identity profiles only exercise fixtures. The existing per-asset Kubernetes runner scales synthetic deployments and observes readiness. | Record the exact software image, bounded topology, observations and time confidence. Isolate real-world time from simulated time. Customer kernel, DNS, physical-switch or DR results cannot be inferred from a fixture's healthy process. [Local service tests](../../../tests/test_enterprise.py#L41) · [Runtime projection](../../../cyberforge/recovery_runtime.py#L33) · [Proposed isolation](../../architecture/adr/0007-emulation-and-isolated-execution-tier.md#L11) |
| F5 · imported operational evidence | Imported evidence is normalized, timestamped and identified as `imported-unverified`. A digest identifies a submitted record and helps with duplicate detection. | Match observation to service, revision/manifest if known, configuration scope, capture time/window and source. Qualify observation age, independent trust and uncertainty. One past restore readback cannot establish the next run's RTO. [Import path](../../../cyberforge/investigation.py#L36) · [Fidelity rules and limits](../../architecture/SIMULATION_FIDELITY.md#L145) |

## Correctness conditions for the logical engine

For a fixed base state and trusted provider edges, the current “newly failed” traversal computes a monotone closure. Non-propagating links are excluded. It deliberately leaves unforced cycles up. This is the intended legacy result for continued operation and gives an engineering reason to retain the solver. Use the same rule with caution for cold starts. Two services that each require the other to start can sustain an already running pair but cannot necessarily bootstrap after site restoration. Define a startup prerequisite or an initial condition for such a recovery exercise; it is legitimate to report an unresolved startup order. [Cycle semantics](../../../cyberforge/core.py#L413) · [Greatest-fixed-point proposal](../../architecture/SIMULATION_ENGINE.md#L55)

Three-valued k-of-n needs an explicit threshold on distinct providers. For a provider r, combine its availability and edge state first. Let `confirmed` count definitely usable providers and `possible` count providers that are up or unknown after this conjunction. A threshold k is satisfied if `confirmed >= k`, impossible if `possible < k`, and indeterminate otherwise. For k=2, [UP, UNKNOWN, DOWN] yields UNKNOWN, [UP, UP, UNKNOWN] yields UP and [UP, DOWN, DOWN] yields DOWN. Multiple requirements on an entity combine by conjunction. Test permutations, repeated provider IDs, two groups sharing one provider, loss and restoration in cycles, and incomplete member discovery. The current graph oracle verifies none of the new unknown or quorum rules. [Proposed equation](../../architecture/SIMULATION_ENGINE.md#L55) · [Future quorum and migration cases](../../testing/ACCEPTANCE_CRITERIA.md#L44)

F1 permits an explicitly conditional solve when F2 is absent. Such a result must carry the assumption with every downstream use: `UP if the required flow works`. If a profile asks for service viability *including* that flow at F2, missing F2 makes the prerequisite unevaluated. A pure F1 result cannot satisfy the stronger question. Preserve an interpreted but uncertain policy as UNKNOWN and a crashed or unavailable engine as NOT_EVALUATED. Return INCOMPLETE for an applicable gating check that remains unevaluated, unless a gating failure already has a verified witness. [Flow fallback](../../architecture/adr/0008-typed-dependency-requirements.md#L11) · [Verdict distinction and cancellation](../../architecture/SIMULATION_FIDELITY.md#L94)

## Same configuration, different operating state

**SIM-01.** The current specification pins a manifest and executable versions. At each event it re-solves F1 when base availability changes and asks for F2 when the *active configuration* changes. It also offers a `link_down` inject and requires network failures to reach business services through `FlowVerdict`. A link losing carrier leaves both configuration files and their manifest unchanged. The shared effective state on which a forwarding answer depends is missing from this processing rule. Other sections explicitly anticipate node/interface deactivation forks, but do not define the producer, identity, atomic publication or consumer validity interval of those results. [Per-event triggers](../../architecture/SIMULATION_ENGINE.md#L61) · [Propagation layers](../../architecture/SIMULATION_ENGINE.md#L93) · [Run pins](../../architecture/SIMULATION_FIDELITY.md#L133) · [Contract](../../architecture/adr/0014-engine-contract-and-capability-registry.md#L12) · [Findings register](ARCHITECTURAL_FINDINGS.md)

Counterexample, evaluated as a design trace. A healthy application and database communicate only over a single transit link. No endpoint goes down. A scenario cuts that link at t=10 and restores it at t=20. Both events use the same revision and software versions. The intended steady-state F2 answers are permitted → unavailable → permitted. Reusing the first result for the middle interval leaves the F1 service displayed as healthy. If a slow answer to the t=10 query arrives after the t=20 query, applying it according to worker arrival order produces the inverse error. This example does not report an observed engine failure; the proposed F2/F3 integration does not exist in this baseline.

A minimum proof needs a run-local identifier for a settled event boundary: selected revision plus canonical effective topology/config overlay, simulated instant, relevant assumptions and question identity. The kernel owns initiating state changes and simulated time. L2 projects permitted links, L3 consumes their admissible projection and returns qualified flow results, and F1 consumes those results. Publish the decision and its causal events only when matching dependencies are settled; record a provisional unknown/unevaluated interval if that cannot be done within budget. Give a stored result validity bounds and a finite invalidation rule. An alternate route must keep the service up when supported; the identical test with that route removed must show the interruption. Delay replies, duplicate them and compare with the ordered reference run. An acceptable low-cost first experiment precomputes the three immutable variants and runs a single-threaded kernel. It needs no general-purpose engine bus. [Planned execution order](../../architecture/CHANGE_VALIDATION.md#L110) · [F3 example and bounds](../../architecture/SIMULATION_ENGINE.md#L59)

## Time, replay and lifecycle qualification

| Design concern | Discriminating test and required evidence |
|---|---|
| Order and causality | Publish a total ordering by event time, semantic priority and deterministic sequence assignment before enqueue. Concurrent producers must not assign priority by completion or wall-clock arrival. At the same millisecond, restore a primary and lose its standby. Specify the hand-calculated before/after states, whether same-time changes settle as one tick, and whether a zero-length transition is visible as a diagnostic or an outage. Stamp causal parent IDs and interval conventions. Repeat across changed input enumeration order and worker completion order. [Queue contract](../../architecture/adr/0005-in-house-deterministic-event-kernel.md#L11) |
| Timing and failed transitions | Separate requested, effective and observed lifecycle states. Distinguish service recovery, redundancy restoration and restoration of the stored business data. A failed verification cannot move a component to `in_service`. With a finite 30-second declared failover, compare availability intervals and their duration against hand calculations for a surviving provider and a failed survivor. Show the provenance of the 30 seconds; it does not measure customer recovery time. [Lifecycle](../../architecture/DEVICE_CAPABILITY_MODEL.md#L42) · [HA test specification](../../testing/ACCEPTANCE_CRITERIA.md#L57) |
| Checkpoint / rollback | Persist clock, remaining queue, next sequence, component state, input/engine/handler/assumption pins, RNG state including algorithm, causal sequence, outstanding observation IDs and already settled variants. Restoring a checkpoint creates a child run at an unambiguous boundary. A model rollback creates a new revision and retains prior results. Verify a branch on the last tick, equal-time queued events, a pending variant response and previously consumed RNG draws. No duplicate event, omitted interval or history mutation is acceptable. [Queue and checks](../../architecture/SIMULATION_ENGINE.md#L59) · [Branch semantics](../../architecture/SIMULATION_ENGINE.md#L140) |
| Deterministic execution | Compare canonical domain result bodies, event IDs/order and intervals, keeping run IDs, generated timestamps and diagnostic latency outside the checksum as specified by the acceptance suite. Replaying a completed deterministic run requires pinned semantics and canonical inputs. An unresolved version must return a replay refusal. F4/F5 can replay stored observations with their original attribution. A fresh probe is a different observation. [Reference and replay](../../architecture/SIMULATION_FIDELITY.md#L145) · [Canonical exclusions](../../testing/ACCEPTANCE_CRITERIA.md#L9) |
| Cancellation, timeouts and resources | Deterministic event-count limits can select the same prefix; wall-clock deadlines and OS memory pressure can yield different prefixes for identical inputs. Record termination boundary and resource reason separately from the semantic result. Bound same-time event generation, finite queue size and scenario horizon. Exercise cancellation before start, after gating checks but before publication, and during an external call. Require an atomic terminal decision, coverage of unprocessed checks, refusal to use partial data as complete, and disposal of late results. Explicitly give terminal cancellation precedence over a PASS-eligible vector of completed gates, as the planned AC-1.36 requires. [Run states](../../architecture/SIMULATION_ENGINE.md#L150) · [Aggregation and stop rules](../../architecture/SIMULATION_FIDELITY.md#L104) · [Acceptance test](../../testing/ACCEPTANCE_CRITERIA.md#L75) |
| Causally justified telemetry | Assert event-to-cause, object identity, state version, event interval and sensor visibility. Choose an isolated one-asset exercise and an alternate with a real dependent; verify downstream symptoms appear only where a modeled state change and observer exist. Allow authored prompts but identify them as prompts. Treat real sensor silence, failed collection and synthetic sensor unavailability distinctly. Preserve deduplication and source labels for imported records. [Proposed telemetry](../../architecture/adr/0009-state-derived-synthetic-telemetry.md#L11) · [Current event source](../../../cyberforge/incidents.py#L104) |

## Executed on the review branch

Python 3.12 using the repository dependencies on the exact commit above, one disposable local SQLite DB, no customer configuration and no external network simulation service. Command from the repository root, results **25 passed, zero skipped** (14 redundancy, 5 core, 2 training, 4 enterprise). This is a focused subset of the full baseline suite. The enterprise tests include local HTTP and DNS checks and controlled substitutes for external dependencies. These results validate their stated assertions only.

```sh
set -e
export CYBERFORGE_DB="$(mktemp -d)/test.db"
for suite in redundancy core training enterprise; do
    python -m unittest discover -s tests -p "test_${suite}.py"
done
```

The following independently executed probe checks the actual solver against an explicit small model: two providers, an application requiring either provider, an attachment shared by both, and a router linked for context. The hardcoded oracle is derived from these four statements and uses no production propagation routine. It covers every nonempty root set on these five nodes. The second probe changes only a recorded VLAN. The third uses the normal incident state transition to examine a one-asset timeline.

```sh
python - <<'PY'
from itertools import combinations
from cyberforge import core, incidents

ids = ("app", "p", "q", "net", "router")
kinds = ("application", "server", "server", "network_segment", "router")
assets = [core.validate_asset(dict(asset_id=k, hostname=k, type=t, zone="lab", criticality=3))
          for k, t in zip(ids, kinds)]
links = [core.relation("app", n, "depends_on", "pair") for n in ("p", "q")]
links += [core.relation(n, "net", "attached_to") for n in ("p", "q")]
links.append(core.relation("router", "net", "connects_to"))
links = core.normalize_relations(links, {a["asset_id"]: a for a in assets})
cases = mismatches = 0
for size in range(1, len(ids) + 1):
    for roots in combinations(ids, size):
        down = set(roots)
        if "net" in down:
            down.update(("p", "q"))
        if {"p", "q"} <= down:
            down.add("app")
        mismatches += down != set(core.impact(assets, links, roots)["affected"])
        cases += 1
print(cases, mismatches)
net = assets[3]
net["vlan"] = "110"
first = core.impact(assets, links, ["p"])["affected"]
net["vlan"] = "120"
print(first, core.impact(assets, links, ["p"])["affected"])
solo = incidents.start("custom", "run", "auditor", "now",
                       {"assets": assets[:1], "relationships": []}, "app")
v = incidents.decide(solo, 0, "wait")
print(v["metrics"]["affected"],
      [e["event"] for e in v["timeline"] if "dependent" in e["event"].lower()])
PY
```

Observed output:

```text
31 0
['p'] ['p']
['app'] ['A dependent service reports degraded availability.']
```

Thirty-one correct Boolean results establish agreement for this graph. The VLAN result demonstrates that the existing function cannot distinguish those two network configurations. The incident text contradicts the supplied topology. The reference does not exercise hypothetical F2/F3 interfaces. Follow it with independently precomputed timelines, positive and negative network observations, metamorphic checks (permutations, inactive links, changed seed, simultaneous restoration) and injected delays/failures at stage boundaries. A clean replay of an incorrectly computed answer proves repeatability only. [Current dependency tests](../../../tests/test_redundancy.py#L32) · [Proposed acceptance criteria](../../testing/ACCEPTANCE_CRITERIA.md#L36)
