"""S2 / G3: snapshot initialization time and engine peak memory at 100, 200 and 300 devices."""
import json, os, statistics, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bfcontainer
from gen_scale import generate

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
MEM = os.environ.get("BF_MEM", "12g"); SIZES = [int(x) for x in os.environ.get("BF_SIZES", "100,200,300").split(",")]
res = {"cap": MEM, "runs": {}}
for n in SIZES:
    ip, boot = bfcontainer.fresh(mem=MEM)
    os.environ["BF_HOST"] = ip
    from bfcommon import session, frame_records
    bf = session("phase4-scale")
    base_mem = bfcontainer.peak_bytes()
    meta = generate(n, f"/tmp/scale{n}")
    t = time.monotonic(); bf.init_snapshot(f"/tmp/scale{n}", name=f"scale{n}", overwrite=True); init_s = round(time.monotonic() - t, 1)
    t = time.monotonic(); bgp = frame_records(bf.q.bgpSessionStatus().answer().frame()); bgp_s = round(time.monotonic() - t, 1)
    t = time.monotonic(); routes = len(bf.q.routes(nodes="spine0").answer().frame()); routes_s = round(time.monotonic() - t, 1)
    t = time.monotonic(); fps = frame_records(bf.q.fileParseStatus().answer().frame()); fps_s = round(time.monotonic() - t, 1)
    est = sum(r["Established_Status"] == "ESTABLISHED" for r in bgp)
    res["runs"][n] = {**meta, "container_boot_s": boot, "init_s": init_s, "bgpSessionStatus_s": bgp_s, "routes_spine0_s": routes_s,
                      "routes_spine0": routes, "fileParseStatus_s": fps_s, "bgp_rows": len(bgp), "bgp_established": est,
                      "parse_status": {s: sum(r["Status"] == s for r in fps) for s in {r["Status"] for r in fps}},
                      "peak_mem_GiB": round(bfcontainer.peak_bytes() / 2**30, 2), "idle_mem_GiB": round(base_mem / 2**30, 2)}
    print(n, res["runs"][n], flush=True)
(out / "scale_answers.json").write_text(json.dumps(res, indent=1))
