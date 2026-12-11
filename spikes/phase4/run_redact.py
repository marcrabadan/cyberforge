"""T-REDACT (G6): redact canary secrets with cf-redact-v1 tokens and check that the engine's parse
coverage and answers do not change. Uses the SEC-04 reference implementation."""
import json, re, sys, tempfile, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bfcommon import REF, build_cfg_snapshot, build_frr_snapshot, frame_records, session
from diagnostics.phase3_1.redaction import token_a
from pybatfish.datamodel.flow import HeaderConstraints

KEY = hashlib.sha256(b"phase4-spike-redaction-key-not-a-secret").digest()
EPOCH = 1
RULES = [  # (kind, regex with one secret group)
    ("enable-secret", r"^(enable (?:secret|password) 0 )(\S+)$"),
    ("user-secret", r"^(username \S+ privilege \d+ secret 0 )(\S+)$"),
    ("snmp-community", r"^(snmp-server community )(\S+)( \S+)$"),
    ("bgp-password", r"^( neighbor \S+ password )(\S+)$"),
    ("ospf-md5", r"^( ip ospf message-digest-key \d+ md5 )(\S+)$"),
]


def redact(text):
    out, n = [], 0
    for line in text.splitlines():
        for kind, rx in RULES:
            m = re.match(rx, line)
            if m:
                tok = token_a(KEY, kind, EPOCH, m.group(2).encode())
                line = m.group(1) + tok + (m.group(3) if m.lastindex and m.lastindex >= 3 else ""); n += 1
                break
        out.append(line)
    return "\n".join(out) + "\n", n


def coverage(bf, snap):
    fps = {r["File_Name"]: r["Status"] for r in frame_records(bf.q.fileParseStatus().answer(snapshot=snap).frame())}
    warns = frame_records(bf.q.parseWarning().answer(snapshot=snap).frame())
    issues = frame_records(bf.q.initIssues().answer(snapshot=snap).frame())
    return {"files": fps, "parse_warnings": len(warns), "init_issues": len(issues),
            "warning_texts": sorted(w["Text"] for w in warns)}


bf = session("phase4-redact")
res = {"redactions": {}, "cases": {}}
tmp = Path(tempfile.mkdtemp(prefix="redact-"))
FLOWS = {"F1": ("10.10.10.10", "10.10.20.10", 443, 0), "F2": ("10.10.20.10", "10.10.30.10", 5432, 1),
         "F3": ("10.10.10.10", "10.10.30.10", 5432, 0), "F4": ("10.10.10.10", "10.10.20.10", 22, 0)}
for dev, ifs in (("fw-iosxe", ["GigabitEthernet1", "GigabitEthernet2"]), ("fw-eos", ["Ethernet1", "Ethernet2"])):
    src = REF / "t-redact" / dev / f"{dev}.cfg"
    red, n = redact(src.read_text()); res["redactions"][dev] = n
    (tmp / dev).mkdir(); (tmp / dev / f"{dev}.cfg").write_text(red)
    case = {}
    for label, f in (("original", src), ("redacted", tmp / dev / f"{dev}.cfg")):
        snap = f"redact-{dev}-{label}"
        bf.init_snapshot(str(build_cfg_snapshot([f])), name=snap, overwrite=True)
        q1 = {}
        for k, (s, d, p, i) in FLOWS.items():
            fr = bf.q.traceroute(startLocation=f"@enter({dev}[{ifs[i]}])", headers=HeaderConstraints(srcIps=s, dstIps=d, ipProtocols=["tcp"], dstPorts=str(p))).answer(snapshot=snap).frame()
            q1[k] = sorted({t.disposition for tr in fr["Traces"] for t in tr})
        case[label] = {"coverage": coverage(bf, snap), "Q1": q1}
    res["cases"][dev] = case
# T-CORE with shared BGP password and OSPF MD5 keys
nodes = ["c1", "c2", "e1", "e2", "isp1", "isp2"]
case = {}
for label in ("original", "redacted"):
    files = {}
    for n in nodes:
        t = (REF / "t-redact/t-core" / n / "frr.conf").read_text()
        if label == "redacted":
            t, k = redact(t); res["redactions"][f"t-core/{n}"] = k
        p = tmp / f"tcore-{label}-{n}.conf"; p.write_text(t); files[n] = p
    snap = f"redact-tcore-{label}"
    bf.init_snapshot(str(build_frr_snapshot(files)), name=snap, overwrite=True)
    q4 = {f"{r['Node']}->{r['Remote_IP']}": r["Established_Status"] for r in frame_records(bf.q.bgpSessionStatus().answer(snapshot=snap).frame())}
    ospf = sorted(f"{r['Interface']}<->{r['Remote_Interface']}:{r['Session_Status']}" for r in frame_records(bf.q.ospfSessionCompatibility().answer(snapshot=snap).frame()))
    case[label] = {"coverage": coverage(bf, snap), "Q4": q4, "ospf_sessions": ospf}
res["cases"]["t-core"] = case
res["canary_in_redacted_answers"] = "CANARY-" in json.dumps([c["redacted"] for c in res["cases"].values()], default=str)
res["canary_in_original_answers"] = "CANARY-" in json.dumps([c["original"] for c in res["cases"].values()], default=str)
redacted_files = [p for p in tmp.rglob("*") if p.is_file() and ("redacted" in p.name or p.parent.name.startswith("fw-"))]
res["redacted_files_checked"] = len(redacted_files)
res["canary_in_redacted_files"] = sorted(p.name for p in redacted_files if "CANARY-" in p.read_text())
for k, c in res["cases"].items():
    o, r = c["original"], c["redacted"]
    c["equal"] = {kk: (o[kk] == r[kk]) if kk != "coverage" else
                  all(o[kk][x] == r[kk][x] for x in ("files", "parse_warnings", "init_issues")) for kk in o}
out = Path(sys.argv[1] if len(sys.argv) > 1 else "out"); out.mkdir(parents=True, exist_ok=True)
(out / "redact_answers.json").write_text(json.dumps(res, indent=1, sort_keys=True, default=str))
print(json.dumps({k: c["equal"] for k, c in res["cases"].items()}), res["redactions"], {k: res[k] for k in res if k.startswith("canary") or k == "redacted_files_checked"})
