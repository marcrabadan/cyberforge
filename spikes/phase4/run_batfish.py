"""Spikes S1-S5 (TECHNICAL_FEASIBILITY_PLAN §2): run the fixed question set against the pinned
Batfish image and write normalized answers to an output directory. Comparison with the hand-written
oracle is a separate step (compare.py), so this script never reads EXPECTED.json."""
import json, statistics, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from bfcommon import REF, Timer, build_cfg_snapshot, build_frr_snapshot, frame_records, session
from pybatfish.datamodel.flow import HeaderConstraints, PathConstraints

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "out"); OUT.mkdir(parents=True, exist_ok=True)
RESULT = {"timings": {}, "coverage": {}}
PERMIT = {"ACCEPTED", "DELIVERED_TO_SUBNET", "EXITS_NETWORK"}
bf = session("phase4-spikes")


def init(name, path):
    with Timer() as t:
        bf.init_snapshot(str(path), name=name, overwrite=True)
    RESULT["timings"][f"init:{name}"] = t.s
    fps = frame_records(bf.q.fileParseStatus().answer(snapshot=name).frame())
    warns = frame_records(bf.q.parseWarning().answer(snapshot=name).frame())
    issues = frame_records(bf.q.initIssues().answer(snapshot=name).frame())
    RESULT["coverage"][name] = {
        "files": {r["File_Name"]: {"status": r["Status"], "format": r["File_Format"]} for r in fps},
        "parse_warnings": [{"file": w["Filename"], "line": w["Line"], "text": w["Text"]} for w in warns],
        "init_issues": [{"type": i["Type"], "details": i["Details"], "line_text": i.get("Line_Text")} for i in issues],
    }
    return name


def timed(key, fn, reps=5):
    times, ans = [], None
    for _ in range(reps):
        t = time.monotonic(); ans = fn(); times.append(time.monotonic() - t)
    RESULT["timings"][key] = round(statistics.median(times), 3)
    return ans


def decision(snapshot, start, src, dst, dport):
    hc = HeaderConstraints(srcIps=src, dstIps=dst, ipProtocols=["tcp"], srcPorts="49152", dstPorts=str(dport))
    fr = bf.q.traceroute(startLocation=start, headers=hc).answer(snapshot=snapshot).frame()
    disps = sorted({t.disposition for traces in fr["Traces"] for t in traces})
    return ("PERMIT" if disps and all(d in PERMIT for d in disps) else "DENY" if disps and not any(d in PERMIT for d in disps) else "MIXED"), disps


# ---------- T-FW (Q1, Q2, Q3) ----------
FLOWS = {"F1": ("10.10.10.10", "10.10.20.10", 443, "users"), "F2": ("10.10.20.10", "10.10.30.10", 5432, "app"),
         "F3": ("10.10.10.10", "10.10.30.10", 5432, "users"), "F4": ("10.10.10.10", "10.10.20.10", 22, "users")}
IFACES = {"iosxe": ("fw-iosxe", {"users": "GigabitEthernet1", "app": "GigabitEthernet2"}),
          "eos": ("fw-eos", {"users": "Ethernet1", "app": "Ethernet2"}),
          "panos": ("fw-panos", {"users": "ethernet1/1", "app": "ethernet1/2"})}
tfw = RESULT["T-FW"] = {"Q1": {}, "Q2": {}, "Q3": {}}
for vendor, (node, ifs) in IFACES.items():
    cands = sorted(p.name for p in (REF / "t-fw" / vendor).iterdir())
    for c in cands:
        snap = init(f"tfw-{vendor}-{c}", build_cfg_snapshot(sorted((REF / "t-fw" / vendor / c).iterdir())))
        row = {}
        for f, (s, d, p, ing) in FLOWS.items():
            dec, disps = timed(f"Q1:{snap}:{f}", lambda: decision(snap, f"@enter({node}[{ifs[ing]}])", s, d, p), reps=1)
            row[f] = {"decision": dec, "dispositions": disps}
        tfw["Q1"].setdefault(c, {})[vendor] = row
    for c in ("cand-a", "cand-b", "cand-c"):
        def diff():
            return list(bf.q.differentialReachability(headers=HeaderConstraints(ipProtocols=["tcp"]),
                pathConstraints=PathConstraints(startLocation=f"@enter({node}[{ifs['users']}]) , @enter({node}[{ifs['app']}])"))
                .answer(snapshot=f"tfw-{vendor}-{c}", reference_snapshot=f"tfw-{vendor}-base").frame().itertuples())
        rows = timed(f"Q2:{vendor}:{c}", diff)
        tfw["Q2"].setdefault(f"base_vs_{c}", {})[vendor] = [{
            "flow": {k: getattr(r.Flow, k) for k in ("srcIp", "dstIp", "ipProtocol", "dstPort", "ingressInterface")},
            "base": sorted({t.disposition for t in r.Reference_Traces}), "candidate": sorted({t.disposition for t in r.Snapshot_Traces})}
            for r in rows]
    def sf():
        return [{"filter": r.Filter_Name, "flow": {k: getattr(r.Flow, k) for k in ("srcIp", "dstIp", "ipProtocol", "dstPort")},
                 "base_action": r.Reference_Action, "candidate_action": r.Snapshot_Action,
                 "base_line": str(r.Reference_Line_Content), "candidate_line": str(r.Snapshot_Line_Content)} for r in bf.q.searchFilters(headers=HeaderConstraints(srcIps="10.10.10.0/24", dstIps="10.10.30.0/24", ipProtocols=["tcp"]),
                                                 action="permit", nodes=node)
                             .answer(snapshot=f"tfw-{vendor}-cand-b", reference_snapshot=f"tfw-{vendor}-base").frame().itertuples()]
    tfw["Q3"][vendor] = timed(f"Q3:{vendor}", sf)

# ---------- T-CORE (Q4, Q5, Q8) ----------
CORE = ["c1", "c2", "e1", "e2", "isp1", "isp2"]
tcore = RESULT["T-CORE"] = {"Q4": {}, "Q5": {}, "Q8": {}}
for c in ("base", "cand-missing-neighbour", "cand-dangling-ref"):
    nodes = {n: (REF / "t-core" / c / n / "frr.conf") if (REF / "t-core" / c / n / "frr.conf").exists() else (REF / "t-core/base" / n / "frr.conf") for n in CORE}
    snap = init(f"tcore-{c}", build_frr_snapshot(nodes))
    q4 = timed(f"Q4:{snap}", lambda: frame_records(bf.q.bgpSessionStatus().answer(snapshot=snap).frame()))
    tcore["Q4"][c] = {f"{r['Node']}->{r['Remote_IP']}": r["Established_Status"] for r in q4}
    q5 = timed(f"Q5:{snap}", lambda: frame_records(bf.q.routes(rib="main").answer(snapshot=snap).frame()))
    rib = {}
    for r in q5:
        rib.setdefault(r["Node"], {}).setdefault(r["Network"], set()).add(f"{r['Next_Hop']}|{r['Protocol']}")
    tcore["Q5"][c] = {n: {p: sorted(v) for p, v in sorted(ps.items())} for n, ps in sorted(rib.items())}
    q8 = timed(f"Q8:{snap}", lambda: frame_records(bf.q.undefinedReferences().answer(snapshot=snap).frame()))
    tcore["Q8"][c] = [{"file": r["File_Name"], "type": r["Struct_Type"], "name": r["Ref_Name"], "context": r["Context"]} for r in q8]

# ---------- T-DUAL (Q6) ----------
tdual = RESULT["T-DUAL"] = {"Q6": {}}
for v, kill in (("dual", ["a1", "a2"]), ("shared", ["a1", "a2", "core"])):
    nodes = {p.name: p / "frr.conf" for p in sorted((REF / "t-dual" / v).iterdir()) if p.is_dir()}
    snap = init(f"tdual-{v}", build_frr_snapshot(nodes))
    res = {"none": decision(snap, "@enter(acc[swp3])", "10.3.0.10", "10.2.0.10", 443)}
    for k in kill:
        fork = f"{snap}-no-{k}"
        with Timer() as t:
            bf.fork_snapshot(snap, fork, deactivate_nodes=[k], overwrite=True)
        RESULT["timings"][f"fork:{fork}"] = t.s
        res[f"deactivate {k}"] = decision(fork, "@enter(acc[swp3])", "10.3.0.10", "10.2.0.10", 443)
    tdual["Q6"][v] = {k: {"decision": d, "dispositions": ds} for k, (d, ds) in res.items()}

# ---------- T-VLAN (Q7, S3) ----------
tvlan = RESULT["T-VLAN"] = {"Q7": {}, "switched_vlans": {}, "stp_properties": None}
for c in ("base", "cand-prune", "cand-native"):
    files = {p.name: p for p in sorted((REF / "t-vlan/base").iterdir())}
    if c != "base":
        files.update({p.name: p for p in (REF / "t-vlan" / c).iterdir()})
    snap = init(f"tvlan-{c}", build_cfg_snapshot(list(files.values())))
    props = ["Switchport", "Switchport_Mode", "Access_VLAN", "Allowed_VLANs", "Native_VLAN", "Channel_Group", "Channel_Group_Members", "Active"]
    ip = timed(f"Q7:{snap}", lambda: frame_records(bf.q.interfaceProperties(properties=",".join(props)).answer(snapshot=snap).frame()))
    tvlan["Q7"][c] = {f"{r['Interface']['hostname']}[{r['Interface']['interface']}]" if isinstance(r["Interface"], dict) else str(r["Interface"]):
                      {k: r.get(k) for k in props} for r in ip}
    sv = frame_records(bf.q.switchedVlanProperties().answer(snapshot=snap).frame())
    tvlan["switched_vlans"][c] = sv
    if c == "base":
        allprops = frame_records(bf.q.interfaceProperties().answer(snapshot=snap).frame())
        tvlan["stp_properties"] = sorted(k for k in (allprops[0].keys() if allprops else []) if "stp" in k.lower() or "spanning" in k.lower())
        tvlan["all_interface_properties"] = sorted(allprops[0].keys()) if allprops else []

# ---------- T-AWS (Q9, S5) ----------
taws = RESULT["T-AWS"] = {"Q9": {}}
snap = init("taws", REF / "t-aws")
nodes = frame_records(bf.q.nodeProperties().answer(snapshot=snap).frame())
taws["nodes"] = sorted(n["Node"] for n in nodes)
AWS = {"app1->db1 tcp/5432": ("i-app1", "10.50.2.10", "10.50.3.10", 5432), "web1->db1 tcp/5432": ("i-web1", "10.50.1.10", "10.50.3.10", 5432),
       "app1->db1 tcp/22": ("i-app1", "10.50.2.10", "10.50.3.10", 22), "web1->app1 tcp/8443": ("i-web1", "10.50.1.10", "10.50.2.10", 8443),
       "web1->app1 tcp/22": ("i-web1", "10.50.1.10", "10.50.2.10", 22), "internet->web1 tcp/443": ("internet", "8.8.8.8", "54.0.0.10", 443)}
for k, (start, s, d, p) in AWS.items():
    try:
        dec, disps = decision(snap, start, s, d, p)
        taws["Q9"][k] = {"decision": dec, "dispositions": disps}
    except Exception as e:  # an unresolvable location is itself a result
        taws["Q9"][k] = {"decision": "ERROR", "error": str(e)[:300]}

(OUT / "batfish_answers.json").write_text(json.dumps(RESULT, indent=1, sort_keys=True, default=str))
print("wrote", OUT / "batfish_answers.json")
