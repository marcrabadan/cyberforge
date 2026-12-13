"""Pure functions for bounded import, evidence and deterministic simulation."""
import csv
import hashlib
import io
import ipaddress
import json
import re
from datetime import date, timedelta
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
ATTRIBUTES = CATALOG["attributes"]
BGP_AUTH = {"none", "md5", "tcp-ao"}
TRUE, FALSE = {"true", "yes", "1", "y"}, {"false", "no", "0", "n"}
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

LONG_FIELD = 65_536  # attribute columns hold lists such as installed patches or BGP peers

def parse_csv(text, required, long_columns=()):
    """Rows as (line number, stripped dict). Fields are limited to 1,024 characters, or LONG_FIELD for columns
    whose name starts with one of `long_columns`."""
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
            if None in row or any(v is None or len(v) > (LONG_FIELD if k.lower().startswith(long_columns) else 1024) for k, v in row.items()):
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
    a["attributes"] = validate_attributes(raw.get("attributes"))
    return a

def _flag(value, label):
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in TRUE:
        return True
    if text in FALSE:
        return False
    raise ValueError(label + " must be true or false")

def _number(value, label, low, high):
    try:
        n = int(str(value).strip())
    except ValueError:
        raise ValueError(label + " must be a whole number") from None
    if not low <= n <= high:
        raise ValueError(label + " must be between " + str(low) + " and " + str(high))
    return n

def _bgp_peers(value):
    peers = json.loads(value) if isinstance(value, str) else value
    if not isinstance(peers, list) or len(peers) > 64:
        raise ValueError("BGP peers must be a list of at most 64 peers")
    out = []
    for p in peers:
        if not isinstance(p, dict):
            raise ValueError("Each BGP peer must be an object")
        try:
            neighbor = str(ipaddress.ip_address(str(p.get("neighbor", "")).strip()))
        except ValueError:
            raise ValueError("BGP peer neighbor must be an IP address") from None
        auth = str(p.get("auth") or "none").lower()
        if auth not in BGP_AUTH:
            raise ValueError("BGP session authentication must be none, md5 or tcp-ao")
        description = str(p.get("description") or "").strip()
        if len(description) > 100:
            raise ValueError("BGP peer description is longer than 100 characters")
        max_prefix = p.get("max_prefix")
        out.append({"neighbor": neighbor, "remote_asn": _number(p.get("remote_asn"), "Remote AS number", 1, 4294967295),
                    "description": description, "auth": auth,
                    "max_prefix": _number(max_prefix, "Maximum prefixes", 1, 10_000_000) if max_prefix not in (None, "") else None,
                    "rpki_rov": _flag(p.get("rpki_rov", False), "RPKI origin validation"),
                    "inbound_filter": _flag(p.get("inbound_filter", False), "Inbound prefix filter")})
    return out

def validate_attributes(raw):
    """Validate security and operations attributes against the shared catalog; empty values are dropped."""
    if raw in (None, ""):
        return {}
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raise ValueError("Attributes must be a JSON object") from None
    if not isinstance(raw, dict):
        raise ValueError("Attributes must be an object")
    out = {}
    for key, value in raw.items():
        spec = ATTRIBUTES.get(key)
        if spec is None:
            raise ValueError("Unknown attribute " + str(key)[:40])
        if value is None or value == "" or value == []:
            continue
        label, kind = spec["label"], spec["kind"]
        if kind not in ("list", "bgp_peers") and isinstance(value, (dict, list)):
            raise ValueError(label + " must be a single value")
        if kind == "list" and (isinstance(value, dict) or isinstance(value, list) and any(isinstance(x, (dict, list)) for x in value)):
            raise ValueError(label + " must be a list of values")
        if kind == "text":
            value = str(value).strip()
            if len(value) > spec.get("max", 200) or ("pattern" in spec and not re.fullmatch(spec["pattern"], value)):
                raise ValueError(label + " is not valid" + (" (" + spec["help"] + ")" if spec.get("help") else ""))
        elif kind == "enum":
            value = str(value).strip().lower()
            if value not in spec["options"]:
                raise ValueError(label + " must be one of " + ", ".join(spec["options"]))
        elif kind == "bool":
            value = _flag(value, label)
        elif kind == "int":
            value = _number(value, label, spec.get("min", 0), spec.get("max", 2**31))
        elif kind == "date":
            try:
                value = date.fromisoformat(str(value).strip()[:10])
            except ValueError:
                raise ValueError(label + " must be a date (YYYY-MM-DD)") from None
            if value > date.today() + timedelta(days=1):
                raise ValueError(label + " cannot be in the future")
            value = value.isoformat()
        elif kind == "list":
            items = value if isinstance(value, list) else re.split(r"[,;\n]+", str(value))
            items = list(dict.fromkeys(str(x).strip().lower() if spec.get("lower") else str(x).strip() for x in items if str(x).strip()))
            if len(items) > spec.get("max_items", 50) or any(len(x) > spec.get("item_max", 64) for x in items) or ("item_pattern" in spec and not all(re.fullmatch(spec["item_pattern"], x) for x in items)):
                raise ValueError(label + " is not valid" + (" (" + spec["help"] + ")" if spec.get("help") else ""))
            value = items
        elif kind == "bgp_peers":
            value = _bgp_peers(value)
        if value != [] and value != "":
            out[key] = value
    return out

LOOKS_LIKE_ATTRIBUTE = re.compile(r"(?i)attr(?:ibutes?)?[_:\-. ]|attributes\.")

def asset_columns(text):
    """Classify an assets CSV header: asset fields, attr.<name> columns, the attributes JSON column, and ignored ones."""
    header = next(csv.reader(io.StringIO(text.lstrip("\ufeff"), newline="")), [])
    info = {"fields": set(), "attributes": {}, "all_attributes": False, "ignored": [], "errors": []}
    for column in header:
        name = column.strip()
        if name in ASSET_FIELDS:
            info["fields"].add(name)
        elif name == "attributes":
            info["all_attributes"] = True
        elif name.lower().startswith("attr."):
            key = name[5:].strip().lower()
            if key in ATTRIBUTES:
                info["attributes"][column] = key
            else:
                info["errors"].append({"row": 1, "error": "Column " + name[:60] + ": unknown attribute " + key[:40]})
        elif LOOKS_LIKE_ATTRIBUTE.match(name):
            info["errors"].append({"row": 1, "error": "Column " + name[:60] + ": name attribute columns attr.<attribute>, for example attr.base_os"})
        elif name:
            info["ignored"].append(name[:60])
    return info

def assets_csv(text, info=None):
    """Validated assets from CSV. `info`, when given, receives the column classification from asset_columns."""
    rows, errors = parse_csv(text, ["asset_id", "type", "hostname", "zone", "criticality"], long_columns=("attr.", "attributes"))
    columns = asset_columns(text)
    if info is not None:
        info.update(columns)
    errors = columns["errors"] + errors
    seen, assets = set(), []
    for i, row in rows:
        try:
            if row["asset_id"] in seen:
                raise ValueError("Duplicate asset_id")
            extra = {key: row[column] for column, key in columns["attributes"].items() if row.get(column)}
            asset = validate_asset({**row, "attributes": {**validate_attributes(row.get("attributes")), **extra}} if extra else row)
            seen.add(asset["asset_id"])
            assets.append(asset)
            if info is not None:
                info.setdefault("lines", {})[asset["asset_id"]] = i
        except ValueError as e:
            errors.append({"row": i, "error": str(e)})
    return assets, errors

def merge_asset(old, new, info):
    """Update an existing asset from an import row: columns missing from the file keep their stored values,
    and attributes keep their values unless the file has their attr.<name> column or an attributes column."""
    merged = {**old, **{k: new[k] for k in ASSET_FIELDS if k in info["fields"]}}
    kept = {} if info["all_attributes"] else {k: v for k, v in (old.get("attributes") or {}).items() if k not in set(info["attributes"].values())}
    merged["attributes"] = {**kept, **(new.get("attributes") or {})}
    return validate_asset(merged)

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

def build_number(text):
    """Dotted numeric build such as 10.0.17763.6293 as a tuple, or None."""
    parts = str(text or "").strip().split(".")
    return tuple(int(p) for p in parts) if parts and all(p.isdigit() for p in parts) else None

def patched(asset, advisory):
    """True when the asset records the advisory's fixing patch (for example a Windows KB) as installed, or reports an
    OS build at or above the advisory's fixed build. Builds are compared only when both are dotted numbers of the
    same release (same leading parts), because cumulative updates replace each other and only the build shows the level."""
    attrs = asset.get("attributes") or {}
    fix = (advisory.get("fixed_patch") or "").casefold()
    if fix and fix in {p.casefold() for p in attrs.get("installed_patches", [])}:
        return True
    have, need = build_number(attrs.get("os_build")), build_number(advisory.get("fixed_build"))
    return bool(have and need and len(have) == len(need) and have[:-1] == need[:-1] and have >= need)

RANGE = re.compile(r"[<>=!~^*|,]|\s-\s|^vers:|\.x\b|\bx\b", re.I)

def looks_like_range(version):
    """True for range syntax (<2.0, >=1,<2, 1.x, ^1.2, vers:...). Matching compares exact text, so a range
    would be compared literally and give a wrong answer; it is rejected instead (audit A8, ADR-0010)."""
    return bool(RANGE.search(str(version).strip()))

def findings(assets, advisories):
    out = []
    for a in assets:
        for v in advisories:
            if patched(a, v):
                continue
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
                        "version": version, "evidence": "Exact product/version match; verify vendor applicability" if version else "Version unavailable",
                        "observations": [{"basis": "asset." + field[0], "product": product, "version": version, "status": status}]})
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

def model_errors(assets, relations):
    """Whole-model check on a prospective model, used by every legacy writer before it commits
    (Increment 0, audit D1). Returns entity-level errors; an empty list means the model is valid.

    Each error names the entity it concerns: an asset ID, or a relationship as source, target and type."""
    by_id, errors = {}, []
    for a in assets:
        if a["asset_id"] in by_id:
            errors.append({"entity": a["asset_id"], "kind": "asset", "error": "Duplicate asset"})
        by_id[a["asset_id"]] = a
    seen = set()
    for r in relations:
        key = (r["source_id"], r["target_id"], r["relation_type"])
        entity = {"entity": r["source_id"] + " → " + r["target_id"], "kind": "relationship", "relation_type": r["relation_type"]}
        if key[0] not in by_id or key[1] not in by_id:
            missing = [x for x in key[:2] if x not in by_id]
            errors.append({**entity, "error": "Relationship refers to a missing asset: " + ", ".join(missing)})
        elif key[0] == key[1] or key[2] not in RELATIONS or key in seen:
            errors.append({**entity, "error": "Invalid or duplicate relationship"})
        seen.add(key)
    if errors:
        return errors
    for (source, group), message in sorted(group_errors(relations).items()):
        errors.append({"entity": source, "kind": "redundancy_group", "group": group, "error": message})
    for n, message in placement_errors(relations, by_id):
        r = relations[n]
        target = by_id[r["target_id"]]
        errors.append({"entity": r["source_id"] + " → " + r["target_id"], "kind": "relationship", "relation_type": r["relation_type"],
                       "error": message + " (" + r["target_id"] + " is type " + target["type"] + ")"})
    return errors
