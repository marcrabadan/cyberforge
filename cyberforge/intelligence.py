"""Bounded public lookups: explicit CVE ID or package coordinates, never asset hostnames."""
import json
import re
from datetime import datetime, timezone
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

CVE = re.compile(r"CVE-[0-9]{4}-[0-9]{4,19}\Z")
ECOSYSTEMS = {"PyPI", "npm", "Go", "Maven", "crates.io", "NuGet", "RubyGems", "Packagist"}
# OS package ecosystems as OSV names them, optionally scoped to a release (Debian:12, Alpine:v3.20, Ubuntu:22.04:LTS).
OS_ECOSYSTEM = re.compile(r"(Debian(:\d+)?|Alpine(:v\d+\.\d+)?|Ubuntu(:\d\d\.\d\d(:LTS)?)?)\Z")
VULN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,99}\Z")
BATCH = 500

def osv_ecosystem(ecosystem):
    """Ecosystems OSV can be queried for."""
    return ecosystem in ECOSYSTEMS or bool(OS_ECOSYSTEM.fullmatch(ecosystem or ""))

def valid_ecosystem(ecosystem):
    """Ecosystems accepted in component inventories; Application covers installed software matched by local advisories."""
    return ecosystem == "Application" or osv_ecosystem(ecosystem)

MAX_BYTES = 8_000_000

def request_json(url, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = Request(url, data=data, headers={"Accept":"application/json","Content-Type":"application/json","User-Agent":"CyberForge/0.2"})
    with urlopen(req, timeout=12) as response:
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES: raise ValueError("Source response exceeds limit")
        return json.loads(raw)

def lookup_cve(cve, fetch=request_json):
    cve = cve.strip().upper()
    if not CVE.fullmatch(cve): raise ValueError("Invalid CVE identifier")
    result = {"id":cve,"checked_at":datetime.now(timezone.utc).isoformat(),"sources":{},
              "limitations":"Public advisory evidence only; does not establish exposure of an asset."}
    queries = [
        ("nvd","https://services.nvd.nist.gov/rest/json/cves/2.0?"+urlencode({"cveId":cve})),
        ("epss","https://api.first.org/data/v1/epss?"+urlencode({"cve":cve})),
        ("kev","https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"),
    ]
    for name,url in queries:
        try:
            raw=fetch(url)
            if name=="nvd":
                v=next((x["cve"] for x in raw["vulnerabilities"] if x["cve"]["id"]==cve),None)
                value=None if v is None else {"status":v.get("vulnStatus"),"description":next((d["value"] for d in v.get("descriptions",[]) if d.get("lang")=="en"),"")[:4000],"metrics":v.get("metrics",{})}
            elif name=="epss":
                value=next((x for x in raw["data"] if x.get("cve")==cve),None)
            else:
                value=next((x for x in raw["vulnerabilities"] if x.get("cveID")==cve),None)
            result["sources"][name]={"status":"found" if value is not None else "not_listed","data":value,"url":url}
        except (OSError,ValueError,KeyError,TypeError):
            result["sources"][name]={"status":"unavailable","data":None,"url":url}
    return result

def lookup_package(ecosystem,name,version,fetch=request_json):
    if not osv_ecosystem(ecosystem) or not name.strip() or not version.strip() or len(name)>200 or len(version)>100:
        raise ValueError("Invalid public package coordinates")
    url="https://api.osv.dev/v1/query"
    raw=fetch(url,{"package":{"ecosystem":ecosystem,"name":name},"version":version})
    vulns=[{"id":v["id"],"aliases":v.get("aliases",[]),"summary":v.get("summary","")[:1000],"modified":v.get("modified")} for v in raw.get("vulns",[])[:100]]
    return {"ecosystem":ecosystem,"name":name,"version":version,"source":url,"checked_at":datetime.now(timezone.utc).isoformat(),"findings":vulns,"truncated":bool(raw.get("next_page_token")) or len(raw.get("vulns",[]))>100,"limitations":"OSV package-version candidates; absence of results is not proof of safety."}

def lookup_batch(packages, fetch=request_json):
    """One OSV querybatch call for up to BATCH (ecosystem, name, version) tuples; returns vulnerability IDs per package."""
    if not packages or len(packages) > BATCH or any(not osv_ecosystem(e) for e, _, _ in packages):
        raise ValueError("Invalid OSV batch")
    raw = fetch("https://api.osv.dev/v1/querybatch", {"queries": [{"package": {"ecosystem": e, "name": n}, "version": v} for e, n, v in packages]})
    results = raw.get("results") if isinstance(raw, dict) else None
    if not isinstance(results, list) or len(results) != len(packages):
        raise ValueError("Unexpected OSV batch response")
    out = []
    for r in results:
        r = r if isinstance(r, dict) else {}
        vulns = r.get("vulns") if isinstance(r.get("vulns"), list) else []
        ids = [str(v["id"]) for v in vulns if isinstance(v, dict) and VULN_ID.fullmatch(str(v.get("id", "")))]
        out.append({"ids": ids[:100], "truncated": bool(r.get("next_page_token")) or len(ids) > 100})
    return out

CVE_IN_ID = re.compile(r"(?:^|-)(CVE-[0-9]{4}-[0-9]{4,19})\Z")

def lookup_vuln(ident, fetch=request_json):
    """Summary and related identifiers of one OSV record. Distribution records (DEBIAN-CVE-*, UBUNTU-CVE-*,
    ALPINE-CVE-*) name their CVE in `upstream` rather than `aliases`, so both are kept."""
    if not VULN_ID.fullmatch(ident or ""):
        raise ValueError("Invalid vulnerability ID")
    raw = fetch("https://api.osv.dev/v1/vulns/" + quote(ident, safe=""))
    if not isinstance(raw, dict):
        raise ValueError("Unexpected OSV record")
    related = []
    for field in ("aliases", "upstream"):
        values = raw.get(field)
        related += [str(a) for a in values if isinstance(a, (str, int))] if isinstance(values, list) else []
    m = CVE_IN_ID.search(ident)
    if m:
        related.append(m.group(1))
    related = [a for a in dict.fromkeys(related) if a != ident and VULN_ID.fullmatch(a)]
    return {"id": ident, "aliases": related[:20], "summary": str(raw.get("summary") or raw.get("details") or "")[:1000], "modified": raw.get("modified")}
