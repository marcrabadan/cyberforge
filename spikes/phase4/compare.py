"""Compare normalized engine (and lab) answers with the hand-written oracle in EXPECTED.json.
Usage: compare.py batfish_answers.json [lab_answers.json] > comparison.json"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from bfcommon import REF

E = json.loads((REF / "EXPECTED.json").read_text())
B = json.loads(Path(sys.argv[1]).read_text())
L = json.loads(Path(sys.argv[2]).read_text()) if len(sys.argv) > 2 else {}
rows = []


def add(case, expected, engine, lab=None, note=""):
    rows.append({"case": case, "expected": expected, "batfish": engine, "lab": lab,
                 "batfish_match": None if engine is None else engine == expected,
                 "lab_match": None if lab is None else lab == expected, "note": note})


def nh(entries):
    """Batfish next hop strings -> set of IPs ('interface swp1 ip 10.0.12.2' -> 10.0.12.2)."""
    out = set()
    for e in entries:
        hop = e.split("|")[0]
        if " ip " in hop or hop.startswith("ip "):
            out.add(hop.split("ip ")[-1].strip())
    return out


# T-FW Q1
for cand, flows in E["T-FW"]["Q1"].items():
    for vendor in ("iosxe", "eos", "panos", "linux"):
        if cand == "cand-d" and vendor != "panos":
            continue
        eng = B["T-FW"]["Q1"].get(cand, {}).get(vendor)
        lab = L.get("T-FW", {}).get("Q1", {}).get(cand) if vendor == "linux" else None
        if vendor == "linux" and lab is None:
            continue
        for f in ("F1", "F2", "F3", "F4"):
            add(f"T-FW/Q1/{vendor}/{cand}/{f}", flows[f], eng[f]["decision"] if eng else None, lab.get(f) if lab else None)
# T-FW Q2: compare the set of (src subnet, dst subnet) pairs that changed, and the direction
for k, exp in E["T-FW"]["Q2"].items():
    for vendor in ("iosxe", "eos", "panos"):
        got = B["T-FW"]["Q2"][k][vendor]
        perm = sorted({(r["flow"]["srcIp"].rsplit(".", 1)[0], r["flow"]["dstIp"].rsplit(".", 1)[0]) for r in got
                       if any(d in ("EXITS_NETWORK", "DELIVERED_TO_SUBNET", "ACCEPTED") for d in r["candidate"])})
        deny = sorted({(r["flow"]["srcIp"].rsplit(".", 1)[0], r["flow"]["dstIp"].rsplit(".", 1)[0]) for r in got
                       if not any(d in ("EXITS_NETWORK", "DELIVERED_TO_SUBNET", "ACCEPTED") for d in r["candidate"])})
        e_perm = sorted({(x["src"].rsplit(".", 1)[0], x["dst"].rsplit(".", 1)[0]) for x in exp["newly_permitted"]})
        e_deny = sorted({(x["src"].rsplit(".", 1)[0], x["dst"].rsplit(".", 1)[0]) for x in exp["newly_denied"]})
        add(f"T-FW/Q2/{vendor}/{k}", {"newly_permitted": e_perm, "newly_denied": e_deny},
            {"newly_permitted": perm, "newly_denied": deny},
            note="differentialReachability returns one example flow per changed header space")
# T-FW Q3
for vendor, resp in E["T-FW"]["Q3"]["cand-b"]["responsible"].items():
    got = B["T-FW"]["Q3"][vendor]
    lines = [r["candidate_line"] for r in got if r["candidate_action"] == "PERMIT"]
    ok = any(("15 permit" in l) if vendor != "panos" else (l == "users-to-db-broad") for l in lines)
    add(f"T-FW/Q3/{vendor}/cand-b", resp, resp if ok else lines)
# T-CORE Q4
for cand, sessions in E["T-CORE"]["Q4"].items():
    for s, st in sessions.items():
        got = B["T-CORE"]["Q4"][cand].get(s)
        got = None if got is None else ("ESTABLISHED" if got == "ESTABLISHED" else "NOT_ESTABLISHED")
        lab = L.get("T-CORE", {}).get("Q4", {}).get(cand, {}).get(s)
        add(f"T-CORE/Q4/{cand}/{s}", st, got, lab)
# T-CORE Q5
for cand, nodes in E["T-CORE"]["Q5"].items():
    for node, prefixes in nodes.items():
        if node == "reason":
            continue
        for p, hop in prefixes.items():
            entries = B["T-CORE"]["Q5"][cand].get(node, {}).get(p)
            got = "absent" if not entries else ",".join(sorted(nh(entries)))
            labn = L.get("T-CORE", {}).get("Q5", {}).get(cand, {}).get(node)
            lab = None if labn is None else labn.get(p, "absent")
            add(f"T-CORE/Q5/{cand}/{node}/{p}", hop, got, lab)
# T-CORE Q8
for cand, refs in E["T-CORE"]["Q8"].items():
    got = sorted(r["name"] for r in B["T-CORE"]["Q8"][cand])
    add(f"T-CORE/Q8/{cand}", sorted(r["name"] for r in refs), got)
# T-DUAL Q6
for v, cases in E["T-DUAL"]["Q6"].items():
    for k, exp in cases.items():
        lab = L.get("T-DUAL", {}).get("Q6", {}).get(v, {}).get(k)
        add(f"T-DUAL/Q6/{v}/{k}", exp, B["T-DUAL"]["Q6"][v][k]["decision"], lab)
# T-VLAN Q7
KEYMAP = {"mode": "Switchport_Mode", "allowed": "Allowed_VLANs", "native": "Native_VLAN", "access_vlan": "Access_VLAN", "channel_group": "Channel_Group"}
for cand in ("base", "cand-prune", "cand-native"):
    for node, ifs in E["T-VLAN"]["Q7"][cand].items():
        for i, props in ifs.items():
            got_all = B["T-VLAN"]["Q7"][cand].get(f"{node}[{i}]", {})
            got = {k: got_all.get(KEYMAP[k]) for k in props}
            add(f"T-VLAN/Q7/{cand}/{node}[{i}]", props, got)
stp = [f for f in B["T-VLAN"]["stp_properties"] if "priority" in f.lower() or "cost" in f.lower()]
add("T-VLAN/Q7/stp-priority-and-cost", "not exposed", stp or "not exposed",
    note="exposed STP-related fields: " + ", ".join(B["T-VLAN"]["stp_properties"]))
# T-AWS Q9
for k, exp in E["T-AWS"]["Q9"].items():
    add(f"T-AWS/Q9/{k}", exp["expect"], B["T-AWS"]["Q9"][k]["decision"])

summary = {"batfish": {"match": sum(r["batfish_match"] is True for r in rows), "mismatch": sum(r["batfish_match"] is False for r in rows)},
           "lab": {"match": sum(r["lab_match"] is True for r in rows), "mismatch": sum(r["lab_match"] is False for r in rows)}}
print(json.dumps({"summary": summary, "mismatches": [r for r in rows if r["batfish_match"] is False or r["lab_match"] is False], "rows": rows}, indent=1, default=list))
