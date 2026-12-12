"""S4 version pairing: run the full question set with a given client/image pair and digest the
normalized answers (timings excluded) for comparison with the reference pair."""
import hashlib, json, os, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bfcontainer
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
ip, _ = bfcontainer.fresh()
r = subprocess.run([sys.executable, "run_batfish.py", str(out)], env=dict(os.environ, BF_HOST=ip), capture_output=True, text=True)
res = {"image": bfcontainer.IMAGE, "client": subprocess.run([sys.executable, "-c", "import pybatfish;print(pybatfish.__version__)"], capture_output=True, text=True).stdout.strip(),
       "returncode": r.returncode, "stderr_tail": r.stderr[-800:]}
if r.returncode == 0:
    ans = json.loads((out / "batfish_answers.json").read_text()); ans.pop("timings")
    res["sha256"] = hashlib.sha256(json.dumps(ans, sort_keys=True).encode()).hexdigest()
(out / "pairing.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res)[:600])
