"""Domain model and import with identity and completeness (contracts C10, C11; E01).

* Logical asset identity is derived from (source, source key), never from display name, address
  or input order. A display name is an attribute with a history of intervals.
* An unkeyed observation is bound by its identity hint only when exactly one asset matches;
  otherwise the import asks for a resolution and changes nothing for that item.
* Imports never delete. A removal is *proposed* only from a complete, authoritative, scoped
  collection (all pages of one snapshot exactly once, item count equal to the declared total,
  no duplicate keys). A partial collection marks unseen facts UNOBSERVED.
* Mass-removal guard: when a complete collection would remove more than MASS_ITEMS facts or more
  than MASS_FRACTION of the scope, the removals are listed but not proposed until confirmed.
"""
import copy
import uuid

from .canon import digest

NS = uuid.UUID("6f1c8e1e-9a52-4b8e-8d5e-2f7b0c3a4d10")
MASS_ITEMS = 10
MASS_FRACTION = 0.20
KINDS = {"device", "interface", "link", "service", "config"}


def asset_id(source, key):
    return str(uuid.uuid5(NS, f"{source}\x00{key}"))


class State:
    """Workspace content at one revision: facts by asset ID plus per-fact metadata."""

    def __init__(self, facts=None, meta=None):
        self.facts = facts or {}
        self.meta = meta or {}

    def copy(self):
        return State(copy.deepcopy(self.facts), copy.deepcopy(self.meta))

    def content(self):
        """Content subject to revisioning: facts and their observation state."""
        return {"facts": self.facts, "meta": {k: {"state": v.get("state", "OBSERVED"), "names": v.get("names", [])}
                                               for k, v in self.meta.items()}}

    def manifest_digest(self):
        return digest(self.facts)

    def content_digest(self):
        return digest(self.content())

    @classmethod
    def from_content(cls, c):
        return cls(copy.deepcopy(c["facts"]), copy.deepcopy(c["meta"]))

    def by_source_key(self, source, key):
        return self.facts.get(asset_id(source, key))

    def find_by_hint(self, address):
        return sorted(a for a, f in self.facts.items() if f["attrs"].get("address") == address)


def collection_status(pages):
    """COMPLETE or PARTIAL for one delivered set of pages (contract C11)."""
    if not pages:
        return "PARTIAL", "no pages"
    first = pages[0]
    same = all(p["source"] == first["source"] and p["snapshot"] == first["snapshot"] and p["scope"] == first["scope"]
               and p.get("pages") == first.get("pages") and p.get("total") == first.get("total") for p in pages)
    if not same:
        return "PARTIAL", "pages from different sources, snapshots or scopes"
    numbers = [p["page"] for p in pages]
    if sorted(numbers) != list(range(1, (first.get("pages") or 0) + 1)):
        return "PARTIAL", "missing or repeated pages"
    keys = [i["key"] for p in pages for i in p["items"]]
    if len(keys) != len(set(keys)):
        return "PARTIAL", "duplicate keys across pages"
    if not isinstance(first.get("total"), int) or len(keys) != first["total"]:
        return "PARTIAL", "item count differs from declared total"
    if not first.get("authoritative"):
        return "PARTIAL", "source is not authoritative for this scope"
    return "COMPLETE", "all pages of one authoritative snapshot exactly once"


def import_pages(state, pages, *, revision_label, confirm_mass_removal=False, hints=None):
    """Apply one collection to a copy of `state`. Returns (new_state, report). Never deletes."""
    new = state.copy()
    status, why = collection_status(pages)
    report = {"status": status, "reason": why, "created": [], "updated": [], "renamed": [], "unobserved": [],
              "removal_proposals": [], "resolution_required": [], "listed_removals": []}
    if not pages:
        return new, report
    source, scope = pages[0]["source"], pages[0]["scope"]
    seen = set()
    for p in pages:
        for item in p["items"]:
            if item.get("kind") not in KINDS:
                raise ValueError(f"unknown kind {item.get('kind')!r}")
            if item.get("key"):
                aid = asset_id(source, item["key"])
            else:
                matches = new.find_by_hint(item["attrs"].get("address"))
                if len(matches) != 1:
                    report["resolution_required"].append({"item": item, "candidates": matches})
                    continue
                aid = matches[0]
            seen.add(aid)
            fact = {"kind": item["kind"], "name": item["name"], "attrs": item["attrs"], "source": source,
                    "source_key": item.get("key"), "scope": scope}
            meta = new.meta.setdefault(aid, {"names": []})
            old = new.facts.get(aid)
            if old is None:
                report["created"].append(aid)
                meta["names"] = [[item["name"], revision_label, None]]
            elif old != fact:
                report["updated"].append(aid)
                if old["name"] != item["name"]:
                    report["renamed"].append(aid)
                    meta["names"][-1][2] = revision_label
                    meta["names"].append([item["name"], revision_label, None])
            new.facts[aid] = fact
            meta["state"] = "OBSERVED"
    in_scope = sorted(a for a, f in new.facts.items() if f["source"] == source and f["scope"] == scope)
    missing = [a for a in in_scope if a not in seen]
    if status == "PARTIAL":
        for a in missing:
            new.meta.setdefault(a, {"names": []})["state"] = "UNOBSERVED"
        report["unobserved"] = missing
    elif missing:
        mass = len(missing) > MASS_ITEMS or len(missing) > MASS_FRACTION * max(len(in_scope), 1)
        if mass and not confirm_mass_removal:
            report["status"] = "CONFIRMATION_REQUIRED"
            report["listed_removals"] = missing
        else:
            report["removal_proposals"] = missing
            for a in missing:
                new.meta.setdefault(a, {"names": []})["state"] = "REMOVAL_PROPOSED"
    return new, report


def approve_removal(state, asset_ids):
    """Apply approved removal proposals; only proposed facts can be removed."""
    new = state.copy()
    for a in asset_ids:
        if new.meta.get(a, {}).get("state") != "REMOVAL_PROPOSED":
            raise ValueError(f"{a} has no approved-able removal proposal")
        new.facts.pop(a); new.meta.pop(a)
    return new


def manual_build(items, *, source, scope, revision_label="manual"):
    """Manual construction through the same identity rules as import (E01 manual equivalence)."""
    page = {"source": source, "snapshot": "manual", "scope": scope, "page": 1, "pages": 1, "authoritative": False,
            "total": len(items), "items": items}
    return import_pages(State(), [page], revision_label=revision_label)[0]


def view(state):
    """Resolved view: names, interfaces and links by asset name for the engines."""
    by_key = {f["source_key"]: (a, f) for a, f in state.facts.items() if f.get("source_key")}
    devices = {f["name"]: f["attrs"] for a, f in state.facts.items() if f["kind"] == "device"}
    ifname = {}
    for a, f in state.facts.items():
        if f["kind"] == "interface":
            dev = by_key.get(f["attrs"]["device"])
            if dev:
                ifname[f["source_key"]] = f"{dev[1]['name']}:{f['name']}"
    links = sorted(sorted([ifname.get(f["attrs"]["a"], "?"), ifname.get(f["attrs"]["b"], "?")])
                   for f in state.facts.values() if f["kind"] == "link")
    services = {f["name"]: {**f["attrs"], "providers": [by_key[p][1]["name"] for p in f["attrs"]["providers"] if p in by_key]}
                for f in state.facts.values() if f["kind"] == "service"}
    return {"devices": devices, "links": links, "services": services}
