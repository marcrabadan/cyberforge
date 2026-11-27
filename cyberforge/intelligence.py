"""Bounded public lookups: explicit CVE ID or package coordinates, never asset hostnames."""
import json
import re
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen

CVE = re.compile(r"CVE-[0-9]{4}-[0-9]{4,19}\Z")
ECOSYSTEMS = {"PyPI", "npm", "Go", "Maven", "crates.io", "NuGet", "RubyGems", "Packagist"}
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
    if ecosystem not in ECOSYSTEMS or not name.strip() or not version.strip() or len(name)>200 or len(version)>100:
        raise ValueError("Invalid public package coordinates")
    url="https://api.osv.dev/v1/query"
    raw=fetch(url,{"package":{"ecosystem":ecosystem,"name":name},"version":version})
    vulns=[{"id":v["id"],"aliases":v.get("aliases",[]),"summary":v.get("summary","")[:1000],"modified":v.get("modified")} for v in raw.get("vulns",[])[:100]]
    return {"ecosystem":ecosystem,"name":name,"version":version,"source":url,"checked_at":datetime.now(timezone.utc).isoformat(),"findings":vulns,"truncated":bool(raw.get("next_page_token")) or len(raw.get("vulns",[]))>100,"limitations":"OSV package-version candidates; absence of results is not proof of safety."}
