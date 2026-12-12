"""E08 headless repeat: start the Workbench with uvicorn, drive it with e08_headless.js (Playwright),
write the result JSON and screenshots. Usage: python spikes/phase4/run_e08.py OUT.json SHOT_DIR"""
import os, subprocess, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
out, shots = sys.argv[1], sys.argv[2]
os.makedirs(shots, exist_ok=True)
port = "8765"
srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "cyberforge.twin.workbench:app", "--port", port, "--log-level", "warning"], cwd=ROOT)
try:
    for _ in range(100):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1); break
        except OSError:
            time.sleep(0.1)
    r = subprocess.run(["node", str(Path(__file__).parent / "e08_headless.js"), f"http://127.0.0.1:{port}", out, shots,
                        str(ROOT / "tests/reference/phase4/estate/EXPECTED.json")], cwd="/tmp")
    sys.exit(r.returncode)
finally:
    srv.terminate(); srv.wait()
