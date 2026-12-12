"""E04 (+E10 semantics): the product L3 adapter (cyberforge.twin.engines.l3.BatfishAdapter) on the
reference estate, baseline and three candidates, original and redacted configurations."""
import json, os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).parent))
from bfcommon import session, frr_concatenated
from cyberforge.twin.engines.l3 import BatfishAdapter
from cyberforge.twin import redaction

EST = ROOT / "tests/reference/phase4/estate"
LOC = {"c1": ("fw1", "ethernet1/1.110", "10.110.0.10"), "a1": ("fw1", "ethernet1/1.120", "10.120.0.11"),
       "a2": ("fw1", "ethernet1/1.120", "10.120.0.12"), "d1": ("fw1", "ethernet1/1.130", "10.130.0.11"), "d2": ("fw1", "ethernet1/1.130", "10.130.0.12"),
       "c2": ("r1", "eth1", "10.200.0.10")}
FLOWS = {"c1->a1 tcp/443": ("c1", "a1", "tcp", 443), "c1->a2 tcp/443": ("c1", "a2", "tcp", 443), "c1->d1 udp/53": ("c1", "d1", "udp", 53), "c1->d2 udp/53": ("c1", "d2", "udp", 53),
         "c2->a1 tcp/443": ("c2", "a1", "tcp", 443), "c1->a1 tcp/22 (prohibited)": ("c1", "a1", "tcp", 22)}


def configs(cand):
    c = {"s1": (EST / "configs/s1.cfg").read_text(), "fw1": (EST / "configs/fw1.cfg").read_text(), "r1": (EST / "configs/r1.frr.conf").read_text()}
    d = EST / "candidates" / cand
    if cand != "baseline":
        for f in d.iterdir():
            c[f.name.split(".")[0]] = f.read_text()
    return c


def snapshot(bf, name, cfg):
    d = Path(tempfile.mkdtemp()); (d / "configs").mkdir()
    (d / "configs/s1.cfg").write_text(cfg["s1"]); (d / "configs/fw1.cfg").write_text(cfg["fw1"])
    (d / "configs/r1.cfg").write_text(frr_concatenated("r1", cfg["r1"]))
    bf.init_snapshot(str(d), name=name, overwrite=True)
    return name


bf = session("phase4-e04")
out = {"answers": {}, "redacted_equal": {}}
key = os.urandom(32)
for cand in ("baseline", "fw-rule-removed", "return-route-removed", "app-id"):
    cfg = configs(cand)
    ad = BatfishAdapter(bf, snapshot(bf, f"e04-{cand}", cfg), cfg, LOC)
    out["answers"][cand] = {fid: ad.flow(*f) for fid, f in FLOWS.items()}
    out.setdefault("coverage", {})[cand] = {"red_flags": ad.red_flag, "unrecognized_used": ad.bad_lines, "undefined": ad.undefined,
                                            "app_id_rules": sorted(ad.app_id_rules)}
    if cand == "baseline":
        red = {k: redaction.redact(v, key, 1)[0] for k, v in cfg.items()}
        ad2 = BatfishAdapter(bf, snapshot(bf, "e04-baseline-redacted", red), red, LOC)
        out["redacted_equal"] = {fid: ad2.flow(*f) == out["answers"]["baseline"][fid] for fid, f in FLOWS.items()}
exp = json.loads((EST / "EXPECTED.json").read_text())["E04"]["flows"]
rows = [{"flow": f, "candidate": c, "expected": e, "got": out["answers"][c][f]["verdict"], "witness": out["answers"][c][f]["witness"]}
        for f, byc in exp.items() for c, e in byc.items()]
out["comparison"] = {"match": sum(r["expected"] == r["got"] for r in rows), "total": len(rows), "rows": rows}
Path(sys.argv[1]).write_text(json.dumps(out, indent=1, sort_keys=True))
print(out["comparison"]["match"], "/", out["comparison"]["total"]); [print(r) for r in rows if r["expected"] != r["got"]]
print(out["coverage"]["baseline"]); print(out["redacted_equal"])
