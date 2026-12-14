"""Conservative scoping of network-scoped checks (AC-1.22, CHANGE_VALIDATION §3).

A network-scoped check (``reachability.*``) is NOT_APPLICABLE only when the planner can prove that the change cannot
touch the network: every changed entity is an existing, non-network asset whose changed attributes are all host-local
(installed software, ownership, criticality), or an invariant or constraint. Anything else makes the check applicable:
an added or removed asset, any change to a network-layer asset (firewall, router, switch, load balancer, network
segment) or to a host's type, zone, addresses or VLAN, and any relationship change other than a ``depends_on`` between
two non-network assets. The proof names what the change touched, so the reason is listed in the report.

When in doubt the check stays applicable: a wrong NOT_APPLICABLE would hide a broken flow (AC-1.47), a wrong
"applicable" only costs an evaluation or an INCOMPLETE.
"""
from .. import core

NETWORK_SCOPED = ("reachability.",)
HOST_LOCAL = {"software", "software_version", "owner", "criticality"}


def is_network_scoped(check):
    return check.startswith(NETWORK_SCOPED)


def _network_asset(e):
    return e is not None and e["kind"] == "asset" and core.LAYER.get(e["attrs"].get("type")) == "network"


def changed(baseline, candidate):
    """[(key, before, after)] for every entity that differs between the two models."""
    baseline = baseline or {}
    return [(k, baseline.get(k), candidate.get(k)) for k in sorted(set(baseline) | set(candidate))
            if baseline.get(k) != candidate.get(k)]


def network_scope(baseline, candidate):
    """(total, scope_proof): total is the number of changed entities that can affect the network (0 with a proof
    when none can). Without a baseline every entity is new, so the check applies."""
    if baseline is None:
        return max(len(candidate), 1), None
    diff = changed(baseline, candidate)
    if not diff:
        return 0, "no entity changed"
    relevant, local = [], []
    for key, before, after in diff:
        e = after or before
        if e["kind"] in ("invariant", "constraint"):
            continue
        if e["kind"] == "relationship":
            source, target, relation = e["id"].split("|")
            ends = [baseline.get("asset:" + a) or candidate.get("asset:" + a) for a in (source, target)]
            if relation != "depends_on" or any(x is None or _network_asset(x) for x in ends):
                relevant.append(key)
            continue
        if before is None or after is None or _network_asset(before) or _network_asset(after):
            relevant.append(key)
            continue
        attrs = {a for a in set(before["attrs"]) | set(after["attrs"]) if before["attrs"].get(a) != after["attrs"].get(a)}
        if attrs <= HOST_LOCAL:
            local.append(key + " (" + ", ".join(sorted(attrs)) + ")" if attrs else key)
        else:
            relevant.append(key)
    if relevant:
        return len(relevant), None
    return 0, "change touches no network-scoped entity: " + ("; ".join(local) if local else "only invariants or constraints")
