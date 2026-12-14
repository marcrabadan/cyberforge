"""Entity schemas and the whole-revision validator.

An entity is {"kind", "id", "attrs", "provenance"}. Its key is "<kind>:<id>". Kinds in this increment:

* ``asset``: attrs are the legacy asset record (validated by ``core.validate_asset``).
* ``relationship``: id is "<source>|<target>|<relation_type>"; attrs hold ``group`` for redundancy groups and
  ``k``, the number of group members that must be up (k-of-n; default 1, any one).
* ``invariant``: attrs ``{"type": "service_survives", "service": <asset>, "failures": "any_single",
  "severity": "critical" | "normal"}``.
* ``constraint``: attrs ``{"type": "anti_affinity", "members": [<asset>, ...]}``: members must not share a host.

Presentation (layout) is not part of the model, so moving a node never creates a revision (AC-1.1)."""
from .. import core

KINDS = {"asset", "relationship", "invariant", "constraint"}
INVARIANTS = {"service_survives"}
FAILURE_SETS = {"any_single"}
MAX_ENTITIES = 100_000
# Admission envelope (AC-1.29): checked before anything is written, so no accepted model is too large to edit or
# analyse. The engines are exercised up to these sizes in the Increment 1 suites.
MAX_OPS = 5_000
MAX_ENTITY_BYTES = 65_536
MAX_CHANGE_SET_BYTES = 4 * 1024 * 1024   # equals the HTTP body limit (httpguard.MAX_BODY)

def admit(ops):
    """Reject a change set beyond the declared size envelope, naming the limit."""
    import json
    if len(ops) > MAX_OPS:
        raise ValidationFailed([{"entity": "*", "kind": "admission", "limit": "MAX_OPS", "value": len(ops), "max": MAX_OPS,
                                 "error": "A change set may hold at most " + str(MAX_OPS) + " operations"}])
    total = 0
    for n, op in enumerate(ops):
        size = len(json.dumps(op, separators=(",", ":"), default=str))
        total += size
        if size > MAX_ENTITY_BYTES:
            raise ValidationFailed([{"entity": "op[" + str(n) + "]", "kind": "admission", "limit": "MAX_ENTITY_BYTES", "value": size,
                                     "max": MAX_ENTITY_BYTES, "error": "An operation may be at most " + str(MAX_ENTITY_BYTES) + " bytes"}])
    if total > MAX_CHANGE_SET_BYTES:
        raise ValidationFailed([{"entity": "*", "kind": "admission", "limit": "MAX_CHANGE_SET_BYTES", "value": total,
                                 "max": MAX_CHANGE_SET_BYTES, "error": "A change set may be at most " + str(MAX_CHANGE_SET_BYTES) + " bytes"}])

class ValidationFailed(ValueError):
    def __init__(self, errors):
        super().__init__("; ".join(e["error"] for e in errors[:5]))
        self.errors = errors

def key(kind, ident):
    return kind + ":" + ident

def relationship_id(source, target, relation_type):
    return source + "|" + target + "|" + relation_type

def normalize(entity):
    """Validated canonical entity, or ValueError with a message naming it."""
    kind, ident = entity.get("kind"), entity.get("id")
    if kind not in KINDS or not isinstance(ident, str) or not ident:
        raise ValueError("Unknown entity kind or missing id")
    attrs = dict(entity.get("attrs") or {})
    provenance = entity.get("provenance") or {}
    if not isinstance(provenance, dict):
        raise ValueError(key(kind, ident) + ": provenance must be an object")
    if kind == "asset":
        try:
            a = core.validate_asset({**attrs, "asset_id": ident})
        except ValueError as e:
            raise ValueError(key(kind, ident) + ": " + str(e)) from None
        attrs = {k: v for k, v in a.items() if k != "asset_id"}
    elif kind == "invariant":
        if attrs.get("type") not in INVARIANTS or attrs.get("failures", "any_single") not in FAILURE_SETS or not core.valid_id(str(attrs.get("service", ""))):
            raise ValueError(key(kind, ident) + ": invariant needs type service_survives, a service asset and failures any_single")
        if attrs.get("severity", "normal") not in ("critical", "normal"):
            raise ValueError(key(kind, ident) + ": severity must be critical or normal")
        attrs = {"type": attrs["type"], "service": attrs["service"], "failures": attrs.get("failures", "any_single"), "severity": attrs.get("severity", "normal")}
    elif kind == "constraint":
        members = attrs.get("members")
        if attrs.get("type") != "anti_affinity" or not isinstance(members, list) or len(set(members)) < 2 or not all(core.valid_id(str(m)) for m in members):
            raise ValueError(key(kind, ident) + ": anti_affinity needs at least two member assets")
        attrs = {"type": "anti_affinity", "members": sorted(set(members))}
    else:
        parts = ident.split("|")
        if len(parts) != 3 or parts[2] not in core.RELATIONS or parts[0] == parts[1]:
            raise ValueError(key(kind, ident) + ": relationship id must be source|target|relation_type")
        group = (attrs.get("group") or "").strip()
        if group and (parts[2] not in core.PROPAGATING or not core.valid_id(group)):
            raise ValueError(key(kind, ident) + ": invalid redundancy group")
        k = attrs.get("k")
        if k not in (None, "") and (not group or type(k) is not int or k < 1):
            raise ValueError(key(kind, ident) + ": k needs a redundancy group and must be a whole number of at least 1")
        attrs = ({"group": group} if group else {}) | ({"k": k} if group and k not in (None, "", 1) else {})
    return {"kind": kind, "id": ident, "attrs": attrs, "provenance": provenance}

def legacy_view(entities):
    """(assets, relationships) in the legacy shapes the F1 engine and core validators use."""
    assets, rels = [], []
    for e in entities.values():
        if e["kind"] == "asset":
            assets.append({"asset_id": e["id"], **e["attrs"]})
        elif e["kind"] == "relationship":
            s, t, kind = e["id"].split("|")
            rels.append(core.relation(s, t, kind, e["attrs"].get("group", "")))
    assets.sort(key=lambda a: a["asset_id"])
    rels.sort(key=lambda r: (r["source_id"], r["target_id"], r["relation_type"]))
    return assets, rels

def validate(entities):
    """Whole-revision validator on the prospective model; raises ValidationFailed with entity-level errors."""
    if len(entities) > MAX_ENTITIES:
        raise ValidationFailed([{"entity": "*", "kind": "admission", "limit": "MAX_ENTITIES", "value": len(entities), "max": MAX_ENTITIES,
                                 "error": "Model exceeds " + str(MAX_ENTITIES) + " entities"}])
    assets, rels = legacy_view(entities)
    errors = core.model_errors(assets, rels)
    ids = {a["asset_id"] for a in assets}
    quorum = {}
    for e in entities.values():
        if e["kind"] == "relationship" and e["attrs"].get("group"):
            s, _, kind = e["id"].split("|")
            quorum.setdefault((s, e["attrs"]["group"]), []).append((e["id"], e["attrs"].get("k", 1)))
        elif e["kind"] == "invariant" and e["attrs"]["service"] not in ids:
            errors.append({"entity": key("invariant", e["id"]), "kind": "invariant", "error": "Invariant refers to a missing asset " + e["attrs"]["service"]})
        elif e["kind"] == "constraint" and not set(e["attrs"]["members"]) <= ids:
            errors.append({"entity": key("constraint", e["id"]), "kind": "constraint", "error": "Constraint refers to missing assets"})
    for (source, group), members in sorted(quorum.items()):
        ks = {k for _, k in members}
        if len(ks) > 1:
            errors.append({"entity": source, "kind": "redundancy_group", "group": group, "error": "Members of one redundancy group must declare the same k"})
        elif max(ks) > len(members):
            errors.append({"entity": source, "kind": "redundancy_group", "group": group, "error": "k is larger than the number of group members"})
    if errors:
        raise ValidationFailed(errors)

def quorums(entities):
    """{(dependent, group): k} for redundancy groups."""
    out = {}
    for e in entities.values():
        if e["kind"] == "relationship" and e["attrs"].get("group"):
            out[(e["id"].split("|")[0], e["attrs"]["group"])] = e["attrs"].get("k", 1)
    return out
