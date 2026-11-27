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

def relations_csv(text, assets):
    rows, errors = parse_csv(text, ["source_id","target_id","relation_type"])
    ids = {a["asset_id"] for a in assets}
    seen, result = set(), []
    for i, row in rows:
        key = tuple(row[k] for k in ("source_id","target_id","relation_type"))
        if key[0] not in ids or key[1] not in ids or key[0] == key[1] or key[2] not in {"depends_on","connects_to","hosts"} or key in seen:
            errors.append({"row": i, "error": "Unknown endpoint, duplicate, self-edge or invalid relation"})
            continue
        seen.add(key)
        result.append(dict(zip(("source_id","target_id","relation_type"), key)))
    return result, errors

def impact(assets, relations, failed):
    ids = {a["asset_id"] for a in assets}
    if not failed or not set(failed) <= ids:
        raise ValueError("Select known failed assets")
    # Reverse dependency direction; connectivity is not availability dependency.
    dependents = {}
    for r in relations:
        if r["relation_type"] == "depends_on":
            dependents.setdefault(r["target_id"], set()).add(r["source_id"])
    paths = {a: [a] for a in sorted(set(failed))}
    queue = list(paths)
    for node in queue:
        for child in sorted(dependents.get(node, ())):
            if child not in paths:
                paths[child] = paths[node] + [child]
                queue.append(child)
    return {"failed": sorted(set(failed)), "affected": sorted(paths), "paths": paths,
            "critical_affected": sorted(a["asset_id"] for a in assets if a["asset_id"] in paths and a["criticality"] >= 4),
            "assumptions": ["All depends_on edges are mandatory; redundancy not modeled.",
                            "Connectivity/hosts edges do not propagate failure.", "Logical estimate, not a production availability test."]}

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
