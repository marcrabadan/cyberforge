"""Per-attribute-group provenance (AC-1.24, FR-006).

The provenance of an attribute group at a revision is the change set, in that revision's ancestry, that last
changed the group's values: its authenticated author, the adapter its operation declared (``via``), the change set
and the revision. It is derived from history, not stored in entity bodies, so

* content addressing is untouched: equal content is one manifest whoever wrote it (AC-1.11, 1.31, 1.53), and
* nothing an operation writes can forge it: the author comes from the committed change set, never from the
  operation, and ``via`` is only a label for the adapter, validated as ``"<system>/<instance>"``.

Groups of an asset are ``ASSET_GROUPS``; other kinds have one group, ``definition``. A group whose values are all
empty has no provenance: an import that does not know a value does not claim it. Removing an entity removes its
provenance; adding it again starts fresh.
"""
import re

from . import entities as E

ASSET_GROUPS = {
    "identity": ("type", "hostname"),
    "placement": ("zone", "site", "environment"),
    "network": ("ip_address", "vlan"),
    "platform": ("os", "os_version", "vendor", "model", "firmware_version"),
    "software": ("software", "software_version"),
    "ownership": ("owner", "criticality"),
}
DEFINITION = "definition"
VIA = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,99}/[A-Za-z0-9][A-Za-z0-9_.:-]{0,99}$")


def groups_of(entity):
    """{group: {attr: value}} of an entity, by its kind."""
    if entity is None:
        return {}
    attrs = entity["attrs"]
    if entity["kind"] == "asset":
        return {g: {a: attrs.get(a, "") for a in names} for g, names in ASSET_GROUPS.items()}
    return {DEFINITION: dict(attrs)}


def empty(values):
    return all(v in ("", None) for v in values.values())


def validate_via(ops):
    """Refuse a malformed adapter label before anything is written."""
    errors = []
    for n, op in enumerate(ops):
        via = op.get("via") if isinstance(op, dict) else None
        if via is not None and (not isinstance(via, str) or not VIA.match(via)):
            errors.append({"entity": "op[" + str(n) + "]", "kind": "operation", "error": "via must name an adapter as <system>/<instance>"})
    if errors:
        raise E.ValidationFailed(errors)


def ops_by_key(ops):
    """{entity key: [operation, ...]} in change-set order."""
    out = {}
    for op in ops or []:
        if op.get("op") == "put":
            ent = op.get("entity") or {}
            k = E.key(str(ent.get("kind")), str(ent.get("id")))
        else:
            k = E.key(str(op.get("kind")), str(op.get("id")))
        out.setdefault(k, []).append(op)
    return out


def via_by_group(key, before, ops, apply):
    """{group: adapter} for one entity: replays the change set's operations on that entity in order, and each group
    takes the ``via`` of the last operation that changed its values (review follow-up: one change set may hold
    operations from several adapters on one entity)."""
    cur = {key: before} if before is not None else {}
    out = {}
    for op in ops:
        nxt = apply(cur, [op])
        old, new = groups_of(cur.get(key)), groups_of(nxt.get(key))
        for g in set(old) | set(new):
            if old.get(g) != new.get(g):
                out[g] = op.get("via")
        cur = nxt
    return out


def advance(state, key, before, after, stamp, via=None):
    """Fold one entity change into ``state`` ({key: {group: stamp}}): every group whose values changed is stamped
    with ``via[group]`` as its adapter, every other group keeps its stamp; a removed entity loses its provenance."""
    if after is None:
        state.pop(key, None)
        return
    via = via or {}
    old, new = groups_of(before), groups_of(after)
    cur = dict(state.get(key, {})) if before is not None else {}
    for g, values in new.items():
        if empty(values):
            cur.pop(g, None)
        elif old.get(g) != values:
            cur[g] = {**stamp, "via": via.get(g)}
    state[key] = dict(sorted(cur.items()))


def diff(a, b, pa, pb):
    """Per-group diff of two entity maps with their provenance maps: {key: {group: {"attrs": {attr: [old, new]},
    "before": stamp, "after": stamp}}} for every group whose values or provenance differ."""
    out = {}
    for k in sorted(set(a) | set(b)):
        ga, gb = groups_of(a.get(k)), groups_of(b.get(k))
        sa, sb = pa.get(k, {}), pb.get(k, {})
        per = {}
        for g in sorted(set(ga) | set(gb)):
            va, vb = ga.get(g, {}), gb.get(g, {})
            attrs = {n: [va.get(n), vb.get(n)] for n in sorted(set(va) | set(vb)) if va.get(n) != vb.get(n)}
            if attrs or sa.get(g) != sb.get(g):
                per[g] = {"attrs": attrs, "before": sa.get(g), "after": sb.get(g)}
        if per:
            out[k] = per
    return out
