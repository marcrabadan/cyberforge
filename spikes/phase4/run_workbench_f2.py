"""F2 answers for the configuration combinations the E08 Workbench offers, computed with the product
Batfish adapter on the pinned image (same procedure and flows as E04, run_e04.py). The Workbench looks
answers up by the digest of the full configuration set; a combination that is not in this table gets
L3 UNKNOWN ("F2 not evaluated for this configuration"), never a guessed answer.

Usage: python spikes/phase4/run_workbench_f2.py cyberforge/twin/workbench_f2.json"""
import json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).parent))
from bfcommon import session, frr_concatenated
from cyberforge.twin.canon import digest
from cyberforge.twin.engines.l3 import BatfishAdapter

EST = ROOT / "tests/reference/phase4/estate"
LOC = {"c1": ("fw1", "ethernet1/1.110", "10.110.0.10"), "a1": ("fw1", "ethernet1/1.120", "10.120.0.11"),
       "a2": ("fw1", "ethernet1/1.120", "10.120.0.12"), "d1": ("fw1", "ethernet1/1.130", "10.130.0.11"), "d2": ("fw1", "ethernet1/1.130", "10.130.0.12"),
       "c2": ("r1", "eth1", "10.200.0.10")}
FLOWS = {"c1->a1 tcp/443": ("c1", "a1", "tcp", 443), "c1->a2 tcp/443": ("c1", "a2", "tcp", 443), "c1->d1 udp/53": ("c1", "d1", "udp", 53), "c1->d2 udp/53": ("c1", "d2", "udp", 53),
         "c2->a1 tcp/443": ("c2", "a1", "tcp", 443), "c1->a1 tcp/22 (prohibited)": ("c1", "a1", "tcp", 22)}
COMBOS = [[], ["fw-rule-removed"], ["app-id"], ["return-route-removed"], ["vlan120-pruned"],
          ["fw-rule-removed", "vlan120-pruned"], ["app-id", "vlan120-pruned"]]


def configs(cands):
    c = {"s1": (EST / "configs/s1.cfg").read_text(), "fw1": (EST / "configs/fw1.cfg").read_text(), "r1": (EST / "configs/r1.frr.conf").read_text()}
    for cand in cands:
        for f in (EST / "candidates" / cand).iterdir():
            c[f.name.split(".")[0]] = f.read_text()
    return c


def snapshot(bf, name, cfg):
    d = Path(tempfile.mkdtemp()); (d / "configs").mkdir()
    (d / "configs/s1.cfg").write_text(cfg["s1"]); (d / "configs/fw1.cfg").write_text(cfg["fw1"])
    (d / "configs/r1.cfg").write_text(frr_concatenated("r1", cfg["r1"]))
    bf.init_snapshot(str(d), name=name, overwrite=True)
    return name


if __name__ == "__main__":
    bf = session("phase4-workbench")
    table = {}
    for combo in COMBOS:
        cfg = configs(combo)
        name = "wb-" + ("_".join(combo) or "baseline")
        ad = BatfishAdapter(bf, snapshot(bf, name, cfg), cfg, LOC)
        table[digest(cfg)] = {"label": "+".join(combo) or "baseline", "answers": {fid: ad.flow(*f) for fid, f in FLOWS.items()},
                              "coverage": {"red_flags": ad.red_flag, "unrecognized_used": ad.bad_lines, "undefined": ad.undefined,
                                           "app_id_rules": sorted(ad.app_id_rules)}}
        print(name, {f: a["verdict"] for f, a in table[digest(cfg)]["answers"].items()}, flush=True)
    Path(sys.argv[1]).write_text(json.dumps({"source": "spikes/phase4/run_workbench_f2.py", "table": table}, indent=1, sort_keys=True))
