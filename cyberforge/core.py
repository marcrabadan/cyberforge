"""Pure functions for bounded import, evidence and deterministic simulation."""
import csv
import hashlib
import io
import ipaddress
import json
import re
from pathlib import Path
from email import policy
from email.parser import BytesParser

MAX_ROWS = 10000
MAX_TEXT = 2_000_000
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
# One asset-type catalog shared with the browser console (served as /static/asset-types.json).
CATALOG = json.loads((Path(__file__).parent / "static" / "asset-types.json").read_text())
TYPES = {t["type"] for t in CATALOG["types"]}
HOSTS = {t["type"] for t in CATALOG["types"] if t.get("host")}
LAYER = {t["type"]: t["layer"] for t in CATALOG["types"]}
ENVIRONMENTS = set(CATALOG["environments"])
ASSET_FIELDS = ("asset_id", "type", "hostname", "zone", "criticality", "os", "os_version", "vendor", "model", "firmware_version",
                "environment", "site", "owner", "ip_address", "vlan", "software", "software_version")
TEXT_LIMITS = {"os": 1024, "os_version": 1024, "vendor": 1024, "model": 1024, "firmware_version": 1024,
               "site": 200, "owner": 200, "software": 200, "software_version": 200}
# Common spellings from other tools, so existing exports keep importing.
ENVIRONMENT_ALIASES = {"prod": "production", "prd": "production", "live": "production", "stage": "staging", "stg": "staging",
                       "preprod": "staging", "pre-production": "staging", "uat": "test", "qa": "test", "tst": "test",
                       "dev": "development", "develop": "development", "disaster recovery": "dr", "disaster-recovery": "dr"}
MAX_IPS = 8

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

def validate_asset(raw):
    """Validate and normalize one inventory record; raises ValueError with a user-facing message."""
    a = {k: raw.get(k, "") for k in ASSET_FIELDS}
    for k in ASSET_FIELDS:
        if k != "criticality":
            a[k] = str(a[k] if a[k] is not None else "").strip()
    if not valid_id(a["asset_id"]):
        raise ValueError("Invalid asset_id")
    a["type"] = a["type"].lower()
    if a["type"] not in TYPES:
        raise ValueError("Unknown asset type " + a["type"][:40])
    if not a["hostname"] or len(a["hostname"]) > 255 or not a["zone"] or len(a["zone"]) > 255:
        raise ValueError("Name and zone are required (up to 255 characters)")
    try:
        a["criticality"] = int(a["criticality"])
    except (TypeError, ValueError):
        raise ValueError("Criticality must be 1–5") from None
    if not 1 <= a["criticality"] <= 5:
        raise ValueError("Criticality must be 1–5")
    a["environment"] = ENVIRONMENT_ALIASES.get(a["environment"].lower(), a["environment"].lower())
    if a["environment"] and a["environment"] not in ENVIRONMENTS:
        raise ValueError("Environment must be one of " + ", ".join(sorted(ENVIRONMENTS)) + " (or prod, stage, uat, qa, dev)")
    for k, limit in TEXT_LIMITS.items():
        if len(a[k]) > limit:
            raise ValueError(k.replace("_", " ").capitalize() + " is longer than " + str(limit) + " characters")
    if a["ip_address"]:
        parts = [x for x in re.split(r"[,;\s]+", a["ip_address"]) if x]
        try:
            if a["type"] == "network_segment":
                a["ip_address"] = ", ".join(str(ipaddress.ip_network(x, strict=False)) for x in parts)
            else:
                for x in parts:
                    ipaddress.ip_interface(x)
                a["ip_address"] = ", ".join(parts)
        except ValueError:
            raise ValueError("IP address must be addresses or address/prefix values (for segments, subnets), separated by commas") from None
        if len(parts) > MAX_IPS:
            raise ValueError("Record at most " + str(MAX_IPS) + " IP addresses per asset")
    vlan = re.sub(r"(?i)^vlan[\s_-]*", "", a["vlan"])
    if vlan and not (vlan.isdigit() and 1 <= int(vlan) <= 4094):
        raise ValueError("VLAN ID must be 1–4094")
    a["vlan"] = str(int(vlan)) if vlan else ""
    return a

def assets_csv(text):
    rows, errors = parse_csv(text, ["asset_id", "type", "hostname", "zone", "criticality"])
    seen, assets = set(), []
    for i, row in rows:
        try:
            if row["asset_id"] in seen:
                raise ValueError("Duplicate asset_id")
            asset = validate_asset(row)
            seen.add(asset["asset_id"])
            assets.append(asset)
        except ValueError as e:
            errors.append({"row": i, "error": str(e)})
    return assets, errors

RELATIONS = {"depends_on", "runs_on", "attached_to", "connects_to", "hosts"}
# Relations whose prerequisite's failure takes the dependent down. connects_to and hosts are context only.
PROPAGATING = {"depends_on", "runs_on", "attached_to"}

def relation(source, target, kind, group=""):
    """Canonical relationship record. The group key is present only for redundant prerequisites."""
    r = {"source_id": source, "target_id": target, "relation_type": kind}
    if group:
        r["group"] = group
    return r

def group_errors(relations):
    """Cross-row checks for redundancy groups; returns {(source, group): message}."""
    members, kinds = {}, {}
    for r in relations:
        if r.get("group"):
            members.setdefault((r["source_id"], r["group"]), set()).add(r["target_id"])
            kinds.setdefault((r["source_id"], r["group"]), set()).add(r["relation_type"])
    out = {k: "Redundancy group needs at least two prerequisites" for k, v in members.items() if len(v) < 2}
    out.update({k: "A redundancy group must use one relation type" for k, v in kinds.items() if len(v) > 1})
    return out

def placement_errors(relations, assets):
    """Type-aware rules; returns [(index, message)] for relations in list order."""
    types = {i: a.get("type", "") for i, a in assets.items()}
    out, hosts = [], {}
    for n, r in enumerate(relations):
        kind, target = r["relation_type"], r["target_id"]
        if kind == "runs_on":
            if types.get(target) not in HOSTS:
                out.append((n, "Only servers, hypervisors, virtual machines, Kubernetes clusters or nodes, and assets of type other can host workloads"))
            hosts.setdefault(r["source_id"], []).append((n, r.get("group", "")))
        elif kind == "attached_to" and types.get(target) != "network_segment":
            out.append((n, "Network attachments must point to a network segment"))
    for source, items in hosts.items():
        if len(items) > 1 and (not items[0][1] or len({g for _, g in items}) > 1):
            out.extend((n, "An asset runs on one host at a time; put several hosts in one redundancy group (replicas or failover)") for n, _ in items)
    cyclic = placement_cycle_edges(relations)
    out.extend((n, "Placement loop: an asset cannot run on itself through other assets") for n, r in enumerate(relations)
               if r["relation_type"] == "runs_on" and (r["source_id"], r["target_id"]) in cyclic)
    return out

def placement_cycle_edges(relations):
    """runs_on edges that lie on a cycle (iterative Tarjan SCC, safe for very deep chains)."""
    graph = {}
    for r in relations:
        if r["relation_type"] == "runs_on":
            graph.setdefault(r["source_id"], []).append(r["target_id"])
    index, low, on_stack, stack, comp, counter = {}, {}, set(), [], {}, [0]
    for root in sorted(graph):
        if root in index:
            continue
        work = [(root, iter(graph.get(root, ())))]
        index[root] = low[root] = counter[0]; counter[0] += 1; stack.append(root); on_stack.add(root)
        while work:
            node, it = work[-1]
            for nxt in it:
                if nxt not in index:
                    index[nxt] = low[nxt] = counter[0]; counter[0] += 1; stack.append(nxt); on_stack.add(nxt)
                    work.append((nxt, iter(graph.get(nxt, ()))))
                    break
                if nxt in on_stack:
                    low[node] = min(low[node], index[nxt])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[node])
                if low[node] == index[node]:
                    while True:
                        member = stack.pop(); on_stack.discard(member); comp[member] = node
                        if member == node:
                            break
    return {(s, t) for s, targets in graph.items() for t in targets if comp.get(s) is not None and comp.get(s) == comp.get(t) and (s != t)}

def normalize_relations(relations, ids):
    """Validate a complete relationship list (design saves, IaC merges) and return canonical records.

    ids may be a set of asset IDs or a mapping of asset ID to asset; a mapping also enables the
    type-aware placement and network rules."""
    out, seen = [], set()
    for r in relations:
        group = (r.get("group") or "").strip()
        key = (r["source_id"], r["target_id"], r["relation_type"])
        if key[0] not in ids or key[1] not in ids or key[0] == key[1] or key[2] not in RELATIONS or key in seen:
            raise ValueError("Invalid or duplicate relationship")
        if group and (key[2] not in PROPAGATING or not valid_id(group)):
            raise ValueError("Redundancy groups apply only to depends_on, runs_on and attached_to links and need a valid group name")
        seen.add(key)
        out.append(relation(*key, group))
    bad = group_errors(out)
    if bad:
        raise ValueError(next(iter(bad.values())) + " (" + "/".join(next(iter(bad))) + ")")
    if isinstance(ids, dict):
        problems = placement_errors(out, ids)
        if problems:
            n, message = problems[0]
            raise ValueError(message + " (" + out[n]["source_id"] + " → " + out[n]["target_id"] + ")")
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
        if group and key[2] not in PROPAGATING:
            errors.append({"row": i, "error": "Redundancy groups apply only to depends_on, runs_on and attached_to links"})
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
            message = bad[(r["source_id"], r["group"])]
            errors.append({"row": line[id(r)], "error": "Redundancy group '" + r["group"] + "' for " + r["source_id"] + ": " + message[0].lower() + message[1:]})
    for n, message in placement_errors(result, {a["asset_id"]: a for a in assets}):
        errors.append({"row": line[id(result[n])], "error": message})
    errors.sort(key=lambda e: e["row"])
    return result, errors

def dependency_model(relations, ids=None):
    """Split failure-carrying links (depends_on, runs_on, attached_to) into mandatory prerequisites
    and any-of redundancy groups per dependent."""
    mandatory, groups = {}, {}
    for r in relations:
        if r["relation_type"] not in PROPAGATING:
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

ASSUMPTIONS = ["Assets fail with what they depend on, the host they run on and the network they attach to; links without a redundancy group are mandatory, and a redundancy group fails only when all of its members fail.",
               "connects_to and hosts links are context and do not propagate failure.",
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
            field = {"os": ("os", "os_version"), "firmware": ("model", "firmware_version"), "software": ("software", "software_version")}[v["component"]]
            product, version = a.get(field[0], ""), a.get(field[1], "")
            if not product:
                continue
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
