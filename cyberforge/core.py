"""Pure functions for bounded import, evidence and deterministic simulation."""
import csv
import hashlib
import io
import re
from email import policy
from email.parser import BytesParser

MAX_ROWS = 10000
MAX_TEXT = 2_000_000
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
TYPES = {"router", "switch", "server", "pc", "firewall", "service", "application", "other"}

def valid_id(value):
    return isinstance(value, str) and bool(ID.fullmatch(value))

def parse_csv(text, required):
    if len(text.encode("utf-8")) > MAX_TEXT:
        raise ValueError("CSV too large")
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff"), newline=""), strict=True)
    if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames) or not set(required).issubset(reader.fieldnames):
        raise ValueError("Missing or duplicate CSV columns")
    rows, errors = [], []
    try:
        for i, row in enumerate(reader, 2):
            if i > MAX_ROWS + 1:
                raise ValueError("CSV row limit exceeded")
            if None in row or any(v is None or len(v) > 1024 for v in row.values()):
                errors.append({"row": i, "error": "Invalid field count or length"})
                continue
            rows.append((i, {k: v.strip() for k,v in row.items()}))
    except csv.Error as e:
        raise ValueError("Malformed CSV") from e
    return rows, errors

def assets_csv(text):
    rows, errors = parse_csv(text, ["asset_id", "type", "hostname", "zone", "criticality"])
    seen, assets = set(), []
    for i, row in rows:
        try:
            if not valid_id(row["asset_id"]) or row["asset_id"] in seen:
                raise ValueError("Invalid or duplicate asset_id")
            if row["type"].lower() not in TYPES or not row["hostname"] or not row["zone"]:
                raise ValueError("Invalid type, hostname or zone")
            c = int(row["criticality"])
            if not 1 <= c <= 5:
                raise ValueError("Criticality must be 1–5")
            seen.add(row["asset_id"])
            asset = {k: row.get(k, "") for k in ("asset_id","type","hostname","zone","os","os_version","vendor","model","firmware_version")}
            asset.update(type=row["type"].lower(), criticality=c)
            assets.append(asset)
        except ValueError as e:
            errors.append({"row": i, "error": str(e)})
    return assets, errors

RELATIONS = {"depends_on", "connects_to", "hosts"}

def relation(source, target, kind, group=""):
    """Canonical relationship record. The group key is present only for redundant prerequisites."""
    r = {"source_id": source, "target_id": target, "relation_type": kind}
    if group:
        r["group"] = group
    return r

def group_errors(relations):
    """Cross-row checks for redundancy groups; returns {(source, group): message}."""
    members = {}
    for r in relations:
        if r.get("group"):
            members.setdefault((r["source_id"], r["group"]), set()).add(r["target_id"])
    return {k: "Redundancy group needs at least two prerequisites" for k, v in members.items() if len(v) < 2}

def normalize_relations(relations, ids):
    """Validate a complete relationship list (design saves, IaC merges) and return canonical records."""
    out, seen = [], set()
    for r in relations:
        group = (r.get("group") or "").strip()
        key = (r["source_id"], r["target_id"], r["relation_type"])
        if key[0] not in ids or key[1] not in ids or key[0] == key[1] or key[2] not in RELATIONS or key in seen:
            raise ValueError("Invalid or duplicate relationship")
        if group and (key[2] != "depends_on" or not valid_id(group)):
            raise ValueError("Redundancy groups apply only to depends_on links and need a valid group name")
        seen.add(key)
        out.append(relation(*key, group))
    if group_errors(out):
        raise ValueError("Each redundancy group needs at least two prerequisites for the same dependent")
    return out

def relations_csv(text, assets):
    rows, errors = parse_csv(text, ["source_id","target_id","relation_type"])
    ids = {a["asset_id"] for a in assets}
    seen, result, line = set(), [], {}
    for i, row in rows:
        key = tuple(row[k] for k in ("source_id","target_id","relation_type"))
        group = row.get("group", "") or ""
        if key[0] not in ids or key[1] not in ids or key[0] == key[1] or key[2] not in RELATIONS or key in seen:
            errors.append({"row": i, "error": "Unknown endpoint, duplicate, self-edge or invalid relation"})
            continue
        if group and key[2] != "depends_on":
            errors.append({"row": i, "error": "Redundancy groups apply only to depends_on links"})
            continue
        if group and not valid_id(group):
            errors.append({"row": i, "error": "Invalid redundancy group name"})
            continue
        seen.add(key)
        result.append(relation(*key, group))
        line[id(result[-1])] = i
    bad = group_errors(result)
    for r in result:
        if (r["source_id"], r.get("group")) in bad:
            errors.append({"row": line[id(r)], "error": "Redundancy group '" + r["group"] + "' for " + r["source_id"] + " needs at least two prerequisites"})
    errors.sort(key=lambda e: e["row"])
    return result, errors

def dependency_model(relations, ids=None):
    """Split depends_on links into mandatory prerequisites and any-of redundancy groups per dependent."""
    mandatory, groups = {}, {}
    for r in relations:
        if r["relation_type"] != "depends_on":
            continue
        s, t = r["source_id"], r["target_id"]
        if ids is not None and (s not in ids or t not in ids):
            continue
        if r.get("group"):
            groups.setdefault((s, r["group"]), set()).add(t)
        else:
            mandatory.setdefault(s, set()).add(t)
    return mandatory, groups

def dependents_index(mandatory, groups):
    """Reverse index: prerequisite -> sorted (dependent, group) pairs; group is "" for mandatory links."""
    dependents = {}
    for s, targets in mandatory.items():
        for t in targets:
            dependents.setdefault(t, set()).add((s, ""))
    for (s, g), targets in groups.items():
        for t in targets:
            dependents.setdefault(t, set()).add((s, g))
    return {t: sorted(v) for t, v in dependents.items()}

def propagate(mandatory, groups, failed, dependents=None):
    """Deterministic outage propagation.

    A dependent fails when any mandatory prerequisite fails, or when every member of one of its
    redundancy groups fails. Returns failure paths, the group that caused each group-triggered
    failure, and dependents that lost part of a group but keep running (reduced redundancy).
    This is a least fixpoint: members of a dependency cycle that are each other's only remaining
    redundancy stay up, because nothing outside the cycle forces them down."""
    if dependents is None:
        dependents = dependents_index(mandatory, groups)
    paths = {a: [a] for a in sorted(set(failed))}
    via = {}
    queue = list(paths)
    for node in queue:
        for child, g in dependents.get(node, ()):
            if child in paths:
                continue
            if g and not all(m in paths for m in groups[(child, g)]):
                continue
            paths[child] = paths[node] + [child]
            if g:
                via[child] = {"group": g, "members": sorted(groups[(child, g)])}
            queue.append(child)
    reduced = []
    for (s, g), targets in sorted(groups.items()):
        down = sorted(t for t in targets if t in paths)
        if down and s not in paths:
            reduced.append({"asset_id": s, "group": g, "unavailable": down, "available": sorted(t for t in targets if t not in paths)})
    return paths, via, reduced

ASSUMPTIONS = ["depends_on links without a redundancy group are mandatory; a redundancy group fails only when all of its members fail.",
               "Connectivity/hosts edges do not propagate failure.",
               "Redundancy assumes members have enough capacity and fail over instantly.",
               "Logical estimate, not a production availability test."]

def impact(assets, relations, failed):
    ids = {a["asset_id"] for a in assets}
    if not failed or not set(failed) <= ids:
        raise ValueError("Select known failed assets")
    # Reverse dependency direction; connectivity is not availability dependency.
    paths, via, reduced = propagate(*dependency_model(relations), failed)
    return {"failed": sorted(set(failed)), "affected": sorted(paths), "paths": paths,
            "critical_affected": sorted(a["asset_id"] for a in assets if a["asset_id"] in paths and a["criticality"] >= 4),
            "redundancy": {"exhausted": via, "reduced": reduced},
            "assumptions": ASSUMPTIONS}

def findings(assets, advisories):
    out = []
    for a in assets:
        for v in advisories:
            product = a["os"] if v["component"] == "os" else a["model"]
            version = a["os_version"] if v["component"] == "os" else a["firmware_version"]
            if product.casefold() != v["product"].casefold():
                continue
            if version and version != v["affected_version"]:
                continue
            status = "candidate" if version else "unknown_version"
            score = min(100, round(v["severity"] * 5 + a["criticality"] * 8 + (10 if v["known_exploited"] else 0)))
            out.append({"asset_id": a["asset_id"], "advisory_id": v["id"], "status": status, "score": score,
                        "source": v["source"], "fixed_version": v["fixed_version"], "product": product,
                        "version": version, "evidence": "Exact product/version match; verify vendor applicability" if version else "Version unavailable"})
    return sorted(out, key=lambda x: (-x["score"], x["asset_id"], x["advisory_id"]))

def evidence(data, kind):
    if len(data) > 250_000:
        raise ValueError("Evidence too large")
    result = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "kind": kind,
              "limitations": "Offline metadata only; no execution, network requests or malware verdict."}
    if kind == "email":
        message = BytesParser(policy=policy.default).parsebytes(data)
        result.update(subject=str(message.get("Subject", ""))[:500], sender=str(message.get("From", ""))[:500],
                      reply_to=str(message.get("Reply-To", ""))[:500],
                      attachments=[str(p.get_filename() or "(unnamed)")[:250] for p in message.iter_attachments()][:100])
    return result
