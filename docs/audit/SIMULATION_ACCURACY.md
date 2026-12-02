# Simulation accuracy

**Overall classification — PARTIALLY FUNCTIONAL as an infrastructure simulator.** CyberForge computes repeatable answers to a specific question. Given the recorded prerequisites and a selected outage, which assets lose a required dependency? A change to a relationship changed the calculated result by **56 percentage points** on a five-asset fixture. A VLAN and site change left it unchanged. The graph therefore supports genuine dependency analysis independent of its visualization. Deployment decisions that depend on routing, time to recover, data integrity, capacity or application correctness require other evidence.

Audited at `19ef49f` on Python 3.12. The results below distinguish local execution, code inspection and infrastructure-dependent checks. Run the reproducer from the checkout with the development dependencies installed.

## Capability and evidence

| Capability | Classification | Mechanism and consequence | Evidence |
| --- | --- | --- | --- |
| Asset and device representation | FULLY FUNCTIONAL for declared inventory | The catalog covers 21 types across six layers, including routers, switches, firewalls, VMs, Kubernetes and OT devices. Validation normalizes attributes such as peer ASN and RPKI flags. These attributes support inventory and design review. The outage computation consumes IDs, link semantics and criticality. | [Catalog](../../cyberforge/static/asset-types.json#L28), [validation](../../cyberforge/core.py#L125), [review](../../cyberforge/designer.py#L101), metadata control below |
| Packet, device and protocol behavior in an imported topology | MISSING | The graph has no routing table, packet forwarding, BGP convergence, firewall rule evaluation, queue discipline, link latency or bandwidth model. A context-only connection preserves visual adjacency when its peer fails. The controller chooses a service fixture from the hostname/ID, so two assets declared as routers received different profiles in the probe. | [Graph inputs](../../cyberforge/core.py#L386), [profile selection](../../cyberforge/service_lab.py#L16), observer/profile probes below |
| Deterministic failure propagation | FULLY FUNCTIONAL within declared edge semantics | Unavailable mandatory prerequisites propagate to their dependents through `depends_on`, `runs_on` and `attached_to`. `connects_to` and legacy `hosts` carry context. Affected IDs include the seed. Paths record one trigger per affected asset. For an exhausted group the separate group result lists all members. A dependency cycle receives the least fixed point seeded by the requested failures. | [Engine](../../cyberforge/core.py#L413), [snapshot API persistence](../../cyberforge/api.py#L370), [API/engine tests](../../tests/test_redundancy.py), five-asset probe |
| Redundancy and common cause | PARTIALLY FUNCTIONAL | Any member can sustain its group indefinitely. A missing member records reduced redundancy, with zero failover delay. Common-mode analysis traces shared prerequisites and checks whether their individual failures remove the entire group. The defaults inspect up to 150 groups and 500 candidate propagations. A two-of-three quorum, a saturated surviving link and staggered recovery cannot be expressed with this rule. | [Reduced/exhausted states](../../cyberforge/core.py#L436), [common causes and bounds](../../cyberforge/designer.py#L66), shared-segment probe |
| Maintenance and design change | PARTIALLY FUNCTIONAL | Patch planning treats maintenance as taking one candidate asset offline, subject to operator approval. Baseline/candidate analysis compares the fraction of total criticality retained after the same failure. A numeric delta requires the same IDs and criticality weights. Scheduled regression evaluates each seed individually against configured thresholds. Changing a real device configuration, updating packages, measuring rollback or validating a post-change transaction falls outside these calculations. | [Patch rows](../../cyberforge/training.py#L66), [comparison](../../cyberforge/resilience.py#L48), [regression](../../cyberforge/regression.py#L9), group vs metadata probe |
| Recovery, DR and training scores | PARTIALLY FUNCTIONAL for rehearsal, MOCKED for restoring modeled assets | In the local recovery API the operator supplies the current failure set. A dependency-affected service gets a “degraded” label and fails its objective. Score is the healthy-objective percentage. Checkpoints retain the failed IDs. Incident actions advance an authored clock by five minutes and restoration requires specified prior decisions. The assessed service can return to 100 without restoring any bytes or verifying replica lag. The separate CI backup script dumps and restores CyberForge’s own PostgreSQL data and compares table contents. | [Scoring](../../cyberforge/training.py#L38), [checkpoint](../../cyberforge/api.py#L811), [decision and restore rules](../../cyberforge/incidents.py#L63), [database drill](../../scripts/verify_database.sh#L7), recovery probe |
| Controller and connected range | PARTIALLY FUNCTIONAL | The controller implements Kubernetes reconciliation with fixed Deployments, desired replicas 0/1 and readiness observations. Most health checks are per-pod fixtures. The connected-range template adds a fixed gateway-to-backend HTTP request and matching policies. Fixture readiness observes a real process when deployed. Originating hardware, full enterprise topology and service data are outside that measurement. The scoped test run below used a mock Kubernetes API for scaling and ownership. | [Controller](../../cyberforge/recovery_runtime.py#L15), [fixed connection](../../cyberforge/range_runtime.py#L5), [probe](../../cyberforge/service_lab.py#L55), [mock scope](../../tests/test_recovery_runtime.py#L9) |
| Protocol exercises | PARTIALLY FUNCTIONAL | Five local HTTP health profiles responded 200. DNS exercised one UDP query on loopback. The database fixture runs a real ephemeral SQLite query. Broker and identity profiles use an in-process deque and dictionary and qualify as MOCKED. A separate Compose exercise implements real PostgreSQL, AMQP acknowledgment and OIDC discovery/token verification with fixed services. Its wiring was inspected here. A completed Compose run is required to claim those transactions passed. | [Local fixtures](../../cyberforge/service_lab.py#L24), [local socket test](../../tests/test_enterprise.py#L41), [Compose exercise](../../labs/protocols/exercise.py#L19) |
| Telemetry and evidence | PARTIALLY FUNCTIONAL | The API exports real route counters and latency histograms, with optional sampled OTLP trace export. Incident timeline records are generated by the scenario. User-imported evidence is deduplicated and labeled with an unverified origin. The local probe obtained both source labels and a real metric increment. Asset utilization, packet loss, replicated bytes and SLOs for the modeled customer's infrastructure are MISSING from the simulator. | [Route metrics](../../cyberforge/telemetry.py#L6), [event sources](../../cyberforge/investigation.py#L9), [import semantics](../../cyberforge/investigation.py#L36), telemetry probe |

## Local results

The fixture has one application of criticality 5 and four other assets of criticality 1. Its two providers attach to one shared network segment. An observer has only a context link to that segment. The `availability` result is the rounded fraction of surviving criticality out of **9**. It has no time denominator. [Calculation](../../cyberforge/resilience.py#L20)

| Intervention | Observed affected assets or result | Interpretation |
| --- | --- | --- |
| Fail provider `a` | `a`; 89% surviving weight | App stays up. The group reports `a` unavailable and `b` available. |
| Fail both providers | `a, app, b`; 22% | App loses its last alternative. |
| Fail shared segment `switch` | `a, app, b, switch`; 11% | Common-mode review identified `switch`. Observer stays up. |
| Remove both attachment records, repeat segment failure | Only `switch` | Missing inventory silently changes the answer from four affected assets to one. |
| Fail `a` and compare mandatory vs grouped prerequisites | +56 percentage points | Changing two link group fields changes the decision. |
| Change segment VLAN/site only, repeat provider failure | 0 percentage points | The logical engine cannot establish safety of this configuration change. |
| Evaluate `service-continuity` with DNS failed, then clear the failed set | 20 → 100 out of 100 | Four objectives fail transitively or directly. Clearing the set is sufficient to pass all five. RPO, RTO and data loss are unmeasured. |
| Select runtime profile for two routers named `edge01` and `dns-edge` | `http`, `dns` | A naming heuristic affects the synthetic process. |
| Import the same record twice alongside a generated timeline event | One added, one duplicate. Sources `simulation` and `imported-unverified`. | Record provenance stays distinguishable. |
| Count one local API observation | Exported counter increment found | The metric describes the application request. |

### Reproduction

From the repository root, activate the Python environment described in the README. The following probe runs in memory and needs no external services.

```bash
python - <<'PY'
from copy import deepcopy
from cyberforge import core, designer, resilience, training, service_lab, investigation, telemetry

ids = ("app", "a", "b", "switch", "observer")
assets = [{"asset_id": i, "type": "server", "hostname": i, "zone": "demo",
           "criticality": 5 if i == "app" else 1} for i in ids]
def edge(source, target, kind="depends_on", group=""):
    return dict(source_id=source, target_id=target, relation_type=kind, group=group)
rels = [edge("app", n, group="pair") for n in ("a", "b")]
rels += [edge(n, "switch", "attached_to") for n in ("a", "b")]
rels += [edge("observer", "switch", "connects_to")]
# Use a network segment for the attachment target, as required by normal imports.
assets[3]["type"] = "network_segment"
s = dict(assets=assets, relationships=rels)
for failed in (["a"], ["a", "b"], ["switch"]):
    out = core.impact(assets, rels, failed)
    print(failed, out["affected"], out["redundancy"]["reduced"],
          resilience.impact(s, failed)["availability"])
print("shared", designer.common_mode(ids, rels))
flat = deepcopy(s)
for row in flat["relationships"]:
    row["group"] = ""
print("new group delta", resilience.compare(flat, s, ["a"], [])["availability_delta"])
changed = deepcopy(s)
changed["assets"][3].update(vlan=4094, site="recovery")
print("metadata-only delta", resilience.compare(s, changed, ["a"], [])["availability_delta"])
missing = [r for r in rels if r["relation_type"] != "attached_to"]
print("omitted attachments", core.impact(assets, missing, ["switch"])["affected"])
spec = training.scenario("service-continuity")
print("recovery", [training.evaluate(spec, f)["score"] for f in (["dns"], [])])
print("runtime profiles", [service_lab.profile({"asset_id": i, "type": "router"})
                           for i in ("edge01", "dns-edge")])
run = {"id":"demo", "target":"app", "timeline":[{"minute":0,"event":"training event"}]}
record = dict(timestamp="2025-01-01T04:00:00Z", asset="app", category="context", message="fixture")
print("import", investigation.ingest(run, [record, record], "auditor", "now"))
print("sources", [e["source"] for e in investigation.events(run)])
telemetry.observe("GET", "/audit-fixture", 200, 0.02)
print("API metric", 'route="/audit-fixture",status="200"} 1.0' in telemetry.metrics().decode())
PY
```

The following four test files were also executed in this audit. **22 passed, 0 failed, 0 skipped** (14 redundancy, 2 controller, 4 enterprise, 2 training). The redundancy API test includes import, simulate, design and review. The enterprise fixture test exercised HTTP and UDP on loopback. Controller tests validated calls against a mock. None of these test outcomes establish packet fidelity or measured production availability.

```bash
for suite in redundancy recovery_runtime enterprise training; do
    python -m unittest discover -s tests -p "test_${suite}.py" -v || exit 1
done
```

## Independent oracle and a contradictory incident event

**Failure propagation — FULLY FUNCTIONAL for the tested Boolean rules.** A separate synchronous fixed-point algorithm evaluated **3,024 failure cases with zero affected-set mismatches**. Each of 48 seeded six-asset graphs contained a mandatory cycle, two independent redundancy groups on one dependent, a mandatory link alongside those groups, and a context-only link. Each graph was accepted by the relationship validator and tested with all 63 nonempty subsets of initially failed assets. The oracle operates on the original prerequisites and evaluates all nodes in rounds. CyberForge walks a reverse dependency index and enqueues newly affected nodes. This comparison checks the final affected set. It supplies no accuracy estimate for outages in a customer's unobserved infrastructure. [Implementation](../../cyberforge/core.py#L402)

**Custom incident event consistency — BROKEN for an isolated target.** A one-asset model with zero relationships reported exactly one affected asset, `a`. At simulated minute five the timeline nevertheless stated, “A dependent service reports degraded availability.” The custom template supplies this sentence and the decision handler appends it at revision 1 without checking for a dependent. Incident investigation then includes it as a synthetic event. An analyst can therefore see a symptom contradicted by the same run's topology while the computed affected set is correct. [Custom event](../../cyberforge/incidents.py#L12), [insertion](../../cyberforge/incidents.py#L106), [event attribution](../../cyberforge/investigation.py#L9)

```bash
python - <<'PY'
from itertools import combinations
from random import Random
from cyberforge import core, incidents

rng = Random(1501)
ids = list("abcdef")
assets = [{"asset_id": i, "type": "server", "hostname": i,
           "zone": "demo", "criticality": 1} for i in ids]
checks = mismatches = 0
for graph in range(48):
    # Each tuple is one clause: losing all its members disables the dependent.
    rules = {i: [] for i in ids}
    order = ids.copy()
    rng.shuffle(order)
    a, b, c, d, e, f = order
    rules[a] = [(b,), (c, d), (e, f)]
    rules[b] = [(a,)]
    for node in order[2:]:
        candidates = [i for i in ids if i != node]
        rng.shuffle(candidates)
        for width in (2, 1, 2):
            part, candidates = candidates[:width], candidates[width:]
            if rng.randrange(2):
                rules[node].append(tuple(part))
    edges = [core.relation(node, member, "depends_on", f"g{j}" if len(clause) > 1 else "")
             for node in ids for j, clause in enumerate(rules[node]) for member in clause]
    edges.append(core.relation(c, a, "connects_to"))
    edges = core.normalize_relations(edges, {x["asset_id"]: x for x in assets})
    for n in range(1, len(ids) + 1):
        for seeds in combinations(ids, n):
            down = set(seeds)
            while True:
                following = down | {s for s in ids if any(set(g) <= down for g in rules[s])}
                if following == down:
                    break
                down = following
            got = core.impact(assets, edges, list(seeds))
            checks += 1
            mismatches += down != set(got["affected"])
print("cases", checks, "mismatches", mismatches)
assert checks == 3024 and mismatches == 0

run = incidents.start("custom", "solo", "auditor", "now",
                      {"assets": assets[:1], "relationships": []}, ids[0])
state = incidents.decide(run, 0, "wait")
print("assets", len(state["assets"]), "affected", state["metrics"]["affected"])
print([x["event"] for x in state["timeline"] if "dependent" in x["event"].lower()])
PY
```


## Priorities and acceptance criteria

1. **P0 — Make the denominator and evidence source visible wherever a decision is made.** A design comparison, report and export for the fixture above should all identify surviving criticality as 8/9 after losing one member, disclose the instant failover assumption, and distinguish logical, imported and observed results. Project readiness should not imply that failover has been observed. In a one-asset custom incident, suppress the scripted dependent symptom. On a two-asset case, name the affected dependent only when the current model supports that assertion. Check both cases in incident state and exported events.
2. **P1 — Test capacity, quorum and time if the product promises continuity prediction.** An explicitly configured two-of-three service must remain available after one loss and become unavailable after two. A surviving undersized link must report partial service. A configured 30-second failover must appear as an interruption in the result. Legacy models must retain their documented any-of behavior.
3. **P1 — Anchor DR results to disposable restore evidence.** For a supported service profile, record a last committed marker, a recovery-point marker, elapsed restoration time and an application readback. A stale snapshot must fail the configured RPO even when the process becomes ready. Logical recovery should continue to work when no runtime is attached.
4. **P2 — Validate protocol-specific claims on fixed lab topologies.** For every protocol marketed as supported, publish the topology, input change, expected transaction and measured outcome. A synthetic name lookup or HTTP 200 should qualify only its specified profile. Replay a healthy case and a known broken dependency, and keep both results with the run ID.
