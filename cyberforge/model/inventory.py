"""Source identity, completeness and import proposals on the versioned model (Increment 1 slice 4;
AC-1.4, AC-1.50, AC-1.51). Product port of the Project Phase 3.1 reference model (DOM-01, DOM-02).

Every function here is pure: it reads entities (a revision's ``{key: entity}``) and returns change-set
operations for ``ModelStore.commit`` plus a report. Nothing is deleted by an import:

* **Identity (DOM-01).** A source asset's ID derives from (system, instance, native ID), never from a display
  name. A name is an attribute with validity intervals; a physical incarnation (serial, interfaces) has its own
  interval, and so do interface links. A record without a native ID is queued for review. A serial change
  without an explicit replacement is queued for review; a replacement needs a port map covering every linked
  interface. ``at(entity, t)`` reconstructs the asset at any past instant.
* **Completeness and authority (DOM-02).** A deletion is *proposed* only from an explicit tombstone of an
  authoritative source, or from a complete collection over a scope that covers the entity by a source
  authoritative for that scope. Otherwise an absent entity becomes ``unobserved``. A proposal is an operation
  that still needs approval (``approve``).
* **IaC re-import (AC-1.4).** Entity IDs are qualified by the source instance. A requirement the source no longer
  declares is proposed as ``remove_requirement`` when the source is authoritative for it, and is a warning otherwise.
* An observation older than the latest one already folded into an asset is queued for review and changes nothing.
"""
import copy
import uuid

from . import entities as E

NS = uuid.UUID("0b8e6a54-55f4-4c0b-9a56-3f1f3a6d2c11")


def source_asset_id(system, instance, native_id):
    return "src-" + uuid.uuid5(NS, system + "\x00" + instance + "\x00" + native_id).hex


def _assets(model):
    return {e["id"]: e for e in model.values() if e["kind"] == "asset"}


def _put(e):
    return {"op": "put", "entity": {"kind": e["kind"], "id": e["id"], "attrs": e["attrs"], "provenance": e["provenance"]}}


def _changed_ops(before, after):
    return [_put(e) for k, e in sorted(after.items()) if before.get(k) != e]


# ------------------------------------------------------------------------------------------- identity
def observe(model, records, *, review=None):
    """Fold source records into the model. Returns (ops, review, collisions)."""
    review = list(review or [])
    work = copy.deepcopy(model)
    for rec in records:
        t = rec["t"]
        if not rec.get("native_id"):
            review.append({"t": t, "reason": "no-native-identity", "name": rec.get("name")})
            continue
        aid = source_asset_id(rec["system"], rec["instance"], rec["native_id"])
        k = E.key("asset", aid)
        cur = work.get(k)
        if cur is None:
            work[k] = E.normalize({"kind": "asset", "id": aid,
                                   "attrs": {"hostname": rec["name"], "type": rec.get("type") or "server",
                                             "zone": rec.get("site") or rec["instance"], "criticality": rec.get("criticality", 3)},
                                   "provenance": {"source": {"system": rec["system"], "instance": rec["instance"], "native_id": rec["native_id"]},
                                                  "scope": rec.get("site") or rec["instance"], "observation": "observed",
                                                  "names": [[rec["name"], t, None]],
                                                  "incarnations": [{"serial": rec.get("serial"), "interfaces": list(rec.get("interfaces", [])), "from": t, "to": None}],
                                                  "links": [], "evidence": [], "last_observed": t}})
            continue
        p = copy.deepcopy(cur["provenance"])
        attrs = dict(cur["attrs"])
        last = p.get("last_observed", p["names"][-1][1])
        if t < last:
            # An observation older than what the model already holds never rewrites history.
            review.append({"t": t, "reason": "stale-observation", "asset_id": aid, "latest": last})
            continue
        p["last_observed"] = t
        if p["names"][-1][0] != rec["name"]:
            p["names"][-1][2] = t
            p["names"].append([rec["name"], t, None])
            attrs["hostname"] = rec["name"]
        inc = p["incarnations"][-1]
        if rec.get("serial") and inc["serial"] and rec["serial"] != inc["serial"]:
            review.append({"t": t, "reason": "possible-replacement", "asset_id": aid, "observed_serial": rec["serial"]})
        p["observation"] = "observed"
        work[k] = {**cur, "attrs": attrs, "provenance": p}
    return _changed_ops(model, work), review, name_collisions(work)


def name_collisions(model):
    seen = {}
    for a in _assets(model).values():
        if "source" in a["provenance"]:
            seen.setdefault(a["attrs"]["hostname"], set()).add(a["id"])
    return {n: len(ids) for n, ids in sorted(seen.items()) if len(ids) > 1}


def _with(model, aid, change):
    k = E.key("asset", aid)
    if k not in model:
        raise ValueError("Unknown asset " + aid)
    e = copy.deepcopy(model[k])
    change(e["provenance"])
    return [_put(e)]


def link(model, aid, interface, peer, t):
    return _with(model, aid, lambda p: p["links"].append([interface, peer, t, None]))


def attach_evidence(model, aid, t, what):
    serial = at(model[E.key("asset", aid)], t)["serial"]
    return _with(model, aid, lambda p: p["evidence"].append({"t": t, "what": what, "serial": serial}))


def replace_hardware(model, aid, new_serial, port_map, t, review=(), new_interfaces=None):
    """Explicit replacement. Returns (ops, result, review); a refusal returns no ops."""
    p = model[E.key("asset", aid)]["provenance"]
    linked = {l[0] for l in p["links"] if l[3] is None}
    missing = sorted(linked - set(port_map))
    if missing:
        return [], {"accepted": False, "reason": "unmapped linked interface " + ", ".join(missing)}, list(review)

    def change(p):
        cur = p["incarnations"][-1]
        cur["to"] = t
        p["incarnations"].append({"serial": new_serial, "interfaces": new_interfaces or [port_map.get(i, i) for i in cur["interfaces"]],
                                  "from": t, "to": None})
        for l in [l for l in p["links"] if l[3] is None]:
            l[3] = t
            p["links"].append([port_map[l[0]], l[1], t, None])
    review = [r for r in review if not (r.get("asset_id") == aid and r.get("observed_serial") == new_serial)]
    return _with(model, aid, change), {"accepted": True}, review


def _within(f, to, t):
    return f <= t and (to is None or t < to)


def at(entity, t):
    """The asset as it was at instant ``t``: name, incarnation and links."""
    p = entity["provenance"]
    name = next(n for n, f, to in p["names"] if _within(f, to, t))
    inc = next(i for i in p["incarnations"] if _within(i["from"], i["to"], t))
    links = sorted([l[0], l[1]] for l in p["links"] if _within(l[2], l[3], t))
    return {"asset_id": entity["id"], "name": name, "serial": inc["serial"], "interfaces": inc["interfaces"], "links": links}


# ------------------------------------------------------------------------------------------- completeness
def completeness(batch):
    """COMPLETE only for a terminal, fully paged, uniquely identified collection of one source snapshot."""
    c = batch.get("completeness")
    if not isinstance(c, dict):
        return "PARTIAL"
    source, snapshot = batch.get("source_instance"), batch.get("snapshot_id")
    expected, total = c.get("pages_expected"), c.get("declared_total")
    pages, scopes, items = c.get("pages_received"), c.get("scope"), batch.get("items")
    if (not all(isinstance(v, str) and v.strip() for v in (source, snapshot))
            or c.get("terminal_marker") is not True or type(expected) is not int or expected < 1
            or type(total) is not int or total < 0 or not isinstance(pages, list) or len(pages) != expected
            or not isinstance(scopes, list) or not scopes
            or not all(isinstance(s, str) and s.strip() for s in scopes) or not isinstance(items, list)):
        return "PARTIAL"
    numbers, identities = set(), set()
    for page in pages:
        if not isinstance(page, dict) or page.get("source_instance") != source or page.get("snapshot_id") != snapshot:
            return "PARTIAL"
        n, ids = page.get("number"), page.get("in_scope_ids")
        if type(n) is not int or not 1 <= n <= expected or n in numbers or not isinstance(ids, list):
            return "PARTIAL"
        numbers.add(n)
        for eid in ids:
            if not isinstance(eid, str) or not eid.strip() or eid in identities:
                return "PARTIAL"
            identities.add(eid)
    observed = []
    for item in items:
        if not isinstance(item, dict) or not all(isinstance(item.get(k), str) and item[k].strip() for k in ("id", "scope")):
            return "PARTIAL"
        if item["scope"] in scopes:
            observed.append(item["id"])
    if len(identities) != total or len(observed) != total:
        return "PARTIAL"
    return "COMPLETE" if identities == set(observed) else "PARTIAL"


def plan_batch(model, batch):
    """Compare one source's collection with the model's scoped assets under the source's granted authority.

    Returns {"completeness", "proposed_deletions", "unobserved", "warnings", "ops"}. ``ops`` only mark absent
    entities ``unobserved``; proposed deletions are ``delete_entity`` operations that need ``approve``."""
    existing = {a["id"]: a["provenance"]["scope"] for a in _assets(model).values() if isinstance(a["provenance"].get("scope"), str)}
    status = completeness(batch)
    items = batch.get("items") if isinstance(batch.get("items"), list) else []
    seen = {i["id"] for i in items if isinstance(i, dict) and isinstance(i.get("id"), str)}
    auth = set(batch.get("authority_scope") or [])
    evidence = batch.get("completeness")
    scopes = evidence.get("scope") if isinstance(evidence, dict) else None
    cscope = {s for s in scopes if isinstance(s, str)} if isinstance(scopes, list) else set()
    source = batch.get("source_instance")
    tombstones = {(t["id"], t["scope"]) for t in batch.get("tombstones", [])
                  if isinstance(t, dict) and isinstance(t.get("id"), str) and isinstance(t.get("scope"), str)
                  and isinstance(source, str) and source.strip() and t.get("source_instance") == source}
    out = {"completeness": status, "proposed_deletions": [], "unobserved": [], "warnings": [], "ops": []}
    for eid, scope in sorted(existing.items()):
        if eid in seen:
            continue
        if (eid, scope) in tombstones and scope in auth:
            out["proposed_deletions"].append({"op": "delete_entity", "kind": "asset", "id": eid, "rule": "explicit-tombstone",
                                              "batch": batch.get("id"), "needs_approval": True})
        elif scope in auth and status == "COMPLETE" and scope in cscope:
            out["proposed_deletions"].append({"op": "delete_entity", "kind": "asset", "id": eid, "rule": "complete-scoped-absence",
                                              "batch": batch.get("id"), "needs_approval": True})
        elif scope in cscope and scope in auth:
            out["unobserved"].append(eid)
            if model[E.key("asset", eid)]["provenance"].get("observation") != "unobserved":
                out["ops"].append({"op": "update", "kind": "asset", "id": eid, "provenance": {"observation": "unobserved"}})
        elif scope in cscope:
            out["warnings"].append(eid)
    return out


def approve(proposals, ids):
    """Change-set operations for the approved proposals (``delete_entity`` and ``remove_requirement``)."""
    by_id = {p["id"]: p for p in proposals}
    unknown = sorted(set(ids) - set(by_id))
    if unknown:
        raise ValueError("No proposal for " + ", ".join(unknown))
    return [{"op": "remove", "kind": by_id[i]["kind"], "id": i} for i in ids]


# ------------------------------------------------------------------------------------------- IaC re-import
def iac_asset_id(source, parsed_id):
    import hashlib
    return "iac-" + hashlib.sha256((source + "\x00" + parsed_id).encode()).hexdigest()[:24]


def plan_iac(model, parsed, *, source, authoritative):
    """Operations for an IaC preview (``iac.parse`` output) and proposals for requirements it no longer declares.

    Returns {"ops", "proposals", "warnings"}. New assets and requirements are put with ``provenance.source``; a
    requirement this source created earlier and no longer declares becomes ``remove_requirement`` (needs
    approval) when the source is authoritative, otherwise a warning."""
    ops, declared = [], set()
    # Entity IDs are qualified by the source instance: identically named resources of two sources stay distinct.
    ids = {a["asset_id"]: iac_asset_id(source, a["asset_id"]) for a in parsed["assets"]}
    for a in parsed["assets"]:
        aid = ids[a["asset_id"]]
        if E.key("asset", aid) not in model:
            ops.append({"op": "put", "entity": {"kind": "asset", "id": aid, "attrs": {x: v for x, v in a.items() if x != "asset_id"},
                                                "provenance": {"source": source}}})
    for r in parsed["relationships"]:
        rid = E.relationship_id(ids[r["source_id"]], ids[r["target_id"]], r["relation_type"])
        declared.add(rid)
        if E.key("relationship", rid) not in model:
            ops.append({"op": "put", "entity": {"kind": "relationship", "id": rid, "attrs": {}, "provenance": {"source": source}}})
    proposals, warnings = [], []
    for e in sorted(model.values(), key=lambda e: e["id"]):
        if e["kind"] != "relationship" or e["provenance"].get("source") != source or e["id"] in declared:
            continue
        if authoritative:
            proposals.append({"op": "remove_requirement", "kind": "relationship", "id": e["id"], "authority": source, "needs_approval": True})
        else:
            warnings.append(e["id"] + " is no longer declared by " + source + ", which is not authoritative; kept")
    return {"ops": ops, "proposals": proposals, "warnings": warnings + list(parsed.get("warnings", []))}
