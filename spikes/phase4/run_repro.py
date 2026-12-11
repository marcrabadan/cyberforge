"""S4 / G4 / G5: three clean runs (fresh container each) on the internal network; normalized answers
must be byte-identical. Timings are excluded from the digest."""
import hashlib, json, os, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bfcontainer

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
res = {"runs": []}
for i in range(1, 4):
    ip, boot = bfcontainer.fresh()
    egress = bfcontainer.egress_probe()
    env = dict(os.environ, BF_HOST=ip)
    subprocess.run([sys.executable, "run_batfish.py", str(out / f"run{i}")], env=env, check=True, capture_output=True)
    ans = json.loads((out / f"run{i}" / "batfish_answers.json").read_text())
    ans.pop("timings")
    norm = json.dumps(ans, sort_keys=True).encode()
    res["runs"].append({"run": i, "sha256": hashlib.sha256(norm).hexdigest(), "egress": egress,
                        "image": subprocess.run("docker inspect -f '{{.Image}} {{.Config.Image}}' bf", shell=True, text=True, capture_output=True).stdout.strip()})
    print(res["runs"][-1], flush=True)
res["identical"] = len({r["sha256"] for r in res["runs"]}) == 1
(out / "repro.json").write_text(json.dumps(res, indent=1))
print("identical:", res["identical"])
