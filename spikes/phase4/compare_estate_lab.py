"""Compare estate-lab observations with the hand-written oracle (E04 reply path, E05, E06).
Exit 1 on any mismatch so CI shows it."""
import json, sys
from pathlib import Path
EXP = json.loads((Path(__file__).resolve().parents[2] / "tests/reference/phase4/estate/EXPECTED.json").read_text())
L = json.loads(Path(sys.argv[1]).read_text())
B = {True: "YES", False: "NO"}
P = {True: "PERMIT", False: "DENY"}
rows = []
for cand in ("baseline", "fw-rule-removed", "return-route-removed"):
    for flow, got in L["E04"][cand].items():
        if flow in EXP["E04"]["flows"]:
            rows.append((f"E04/{cand}/{flow}", EXP["E04"]["flows"][flow][cand], P[got]))
rows.append(("E04/return-route-removed/forward reached a1 (packet counter)", True, L["E04"]["return-route-removed"]["a1_input_c2_syn_packets"] > 0))
rows.append(("E04/baseline/control listener on a1:22", True, L["E04"]["baseline"]["control: fw->a1 tcp/22 listener up"]))
for case in ("baseline", "vlan120-pruned"):
    for k, want in EXP["E05"][case].items():
        if k == "vlan120_members_s1":
            continue
        rows.append((f"E05/{case}/{k}", want, B[L["E05"][case][k]]))
rows.append(("E05/restored/a1_reaches_gateway", "YES", B[L["E05"]["restored"]["a1_reaches_gateway"]]))
rows.append(("E05/alternate_trunk/a1_reaches_gateway", EXP["E05"]["alternate_trunk"]["a1_reaches_gateway"], B[L["E05"]["alternate_trunk"]["a1_reaches_gateway"]]))
served = lambda o: "UP" if o["app"] and o["dns"] else "DOWN"
for case in ("a1_down_only", "d1_down_only", "d1_and_d2_down", "fw-rule-removed"):
    rows.append((f"E06/{case}/served_c1", EXP["E06"][case]["served_c1"], served(L["E06"][case])))
rows.append(("E06/transport_vs_transaction: transport open", True, L["E06"]["sink"]["udp53_transport_open"]))
rows.append(("E06/transport_vs_transaction: no DNS", False, L["E06"]["sink"]["dns_transaction"]))
rows.append(("E06/vlan120-pruned/served_c1 (E03 [2,3))", "DOWN", served(L["E06"]["vlan120-pruned"])))
rows.append(("teardown leaves no namespaces", True, all(not v for v in L["leftovers"].values())))
bad = [r for r in rows if r[1] != r[2]]
print(json.dumps({"mode": L["E05"]["baseline"].get("mode"), "match": len(rows) - len(bad), "total": len(rows), "mismatches": bad}, indent=1))
sys.exit(1 if bad else 0)
