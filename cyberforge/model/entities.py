"""Entity schemas and the whole-revision validator.

An entity is {"kind", "id", "attrs", "provenance"}. Its key is "<kind>:<id>". Kinds in this increment:

* ``asset``: attrs are the legacy asset record (validated by ``core.validate_asset``).
* ``relationship``: id is "<source>|<target>|<relation_type>"; attrs hold ``group`` for redundancy groups.

Presentation (layout) is not part of the model, so moving a node never creates a revision (AC-1.1)."""
from .. import core

KINDS = {"asset", "relationship"}
MAX_ENTITIES = 100_000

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
    else:
        parts = ident.split("|")
        if len(parts) != 3 or parts[2] not in core.RELATIONS or parts[0] == parts[1]:
            raise ValueError(key(kind, ident) + ": relationship id must be source|target|relation_type")
        group = (attrs.get("group") or "").strip()
        if group and (parts[2] not in core.PROPAGATING or not core.valid_id(group)):
            raise ValueError(key(kind, ident) + ": invalid redundancy group")
        attrs = {"group": group} if group else {}
    return {"kind": kind, "id": ident, "attrs": attrs, "provenance": provenance}

def legacy_view(entities):
    """(assets, relationships) in the legacy shapes the F1 engine and core validators use."""
    assets, rels = [], []
    for e in entities.values():
        if e["kind"] == "asset":
            assets.append({"asset_id": e["id"], **e["attrs"]})
        else:
            s, t, kind = e["id"].split("|")
            rels.append(core.relation(s, t, kind, e["attrs"].get("group", "")))
    assets.sort(key=lambda a: a["asset_id"])
    rels.sort(key=lambda r: (r["source_id"], r["target_id"], r["relation_type"]))
    return assets, rels

def validate(entities):
    """Whole-revision validator on the prospective model; raises ValidationFailed with entity-level errors."""
    if len(entities) > MAX_ENTITIES:
        raise ValidationFailed([{"entity": "*", "kind": "model", "error": "Model exceeds " + str(MAX_ENTITIES) + " entities"}])
    assets, rels = legacy_view(entities)
    errors = core.model_errors(assets, rels)
    if errors:
        raise ValidationFailed(errors)
