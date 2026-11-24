"""Pure deterministic simulation; no network or production operations."""
import csv
import io
import re

ID = re.compile(r"[A-Za-z0-9_-]{1,64}")

def normalize(assets):
    if not isinstance(assets, list) or not 1 <= len(assets) <= 1000:
        raise ValueError("Expected 1–1000 assets")
    result = {}
    for a in assets:
        if not isinstance(a, dict):
            raise ValueError("Invalid asset")
        ident = a.get("id")
        if not isinstance(ident, str) or not ID.fullmatch(ident) or ident in result:
            raise ValueError("Invalid or duplicate asset ID")
        name, kind = a.get("name"), a.get("type")
        deps = a.get("depends_on", [])
        if not all(isinstance(x, str) and 0 < len(x) <= 200 for x in (name, kind)):
            raise ValueError("Invalid name or type")
        if not isinstance(deps, list) or not all(isinstance(x, str) for x in deps):
            raise ValueError("Invalid dependencies")
        extra = {}
        for key in ("product", "version", "owner", "criticality", "purl"):
            value = a.get(key, "")
            if not isinstance(value, str) or len(value) > 500:
                raise ValueError("Invalid asset metadata")
            extra[key] = value
        result[ident] = {"id": ident, "name": name, "type": kind, "depends_on": sorted(set(deps)), **extra}
    for a in result.values():
        if a["id"] in a["depends_on"] or not set(a["depends_on"]) <= result.keys():
            raise ValueError("Unknown or self dependency: " + a["id"])
    return list(result.values())

def import_csv(raw):
    reader = csv.DictReader(io.StringIO(raw.lstrip("\ufeff")))
    if not reader.fieldnames or not {"id","name","type"} <= set(reader.fieldnames):
        raise ValueError("Required CSV columns: id,name,type")
    rows = []
    for row in reader:
        if None in row or any(row.get(k) is None for k in ("id","name","type")):
            raise ValueError("Malformed CSV row")
        rows.append({k: row[k].strip() for k in ("id","name","type")} |
                    {"depends_on": [x.strip() for x in (row.get("depends_on") or "").split(";") if x.strip()]} | {k: (row.get(k) or "").strip() for k in ("product","version","owner","criticality","purl")})
    return normalize(rows)

def simulate(assets, failures):
    assets = normalize(assets)
    ids = {a["id"] for a in assets}
    if not isinstance(failures, list) or not all(isinstance(x,str) for x in failures) or not set(failures) <= ids:
        raise ValueError("Unknown failure target")
    offline = set(failures)
    affected = set(offline)
    while True:
        new = affected | {a["id"] for a in assets if affected.intersection(a["depends_on"])}
        if new == affected:
            break
        affected = new
    return [a | {"state": "offline" if a["id"] in offline else "degraded" if a["id"] in affected else "healthy"} for a in assets]

def assess(scenario, failures):
    states = {a["id"]: a["state"] for a in simulate(scenario["assets"], failures)}
    results = [{"asset": x, "passed": states[x] == "healthy"} for x in scenario["objectives"]]
    return {"checks": results, "score": round(100 * sum(x["passed"] for x in results) / len(results))}
