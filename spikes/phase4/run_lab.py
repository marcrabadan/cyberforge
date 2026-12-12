"""Run the H1 oracle for T-CORE, T-DUAL and the T-FW Linux control. Writes lab_answers.json.
Never reads EXPECTED.json."""
import json, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from bfcommon import REF
from frr_lab import Lab, sh, ns

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "out"); OUT.mkdir(parents=True, exist_ok=True)
R = {"T-CORE": {"Q4": {}, "Q5": {}}, "T-DUAL": {"Q6": {}}, "T-FW": {"Q1": {}}, "timings": {}, "teardown_leftovers": {}, "raw": {}}
t_all = time.monotonic()

CORE = ["c1", "c2", "e1", "e2", "isp1", "isp2"]
spec = json.loads((REF / "t-core/lab.json").read_text())
for cand in ("base", "cand-missing-neighbour", "cand-dangling-ref"):
    cfg = {n: ((REF / "t-core" / cand / n / "frr.conf") if (REF / "t-core" / cand / n / "frr.conf").exists() else (REF / "t-core/base" / n / "frr.conf")).read_text() for n in CORE}
    lab = Lab(spec, cfg)
    try:
        lab.up(); time.sleep(8)
        R["timings"][f"converge:t-core/{cand}"] = lab.converge()
        R["T-CORE"]["Q4"][cand] = {k: v for n in CORE for k, v in lab.bgp(n).items()}
        ribs = {n: lab.rib(n) for n in CORE}
        R["raw"][f"t-core/{cand}"] = ribs
        R["T-CORE"]["Q5"][cand] = {n: {p: ",".join(e["next_hops"]) or "connected" for p, e in rib.items()} for n, rib in ribs.items()}
    finally:
        R["teardown_leftovers"][f"t-core/{cand}"] = lab.down()

for v, kill in (("dual", ["a1", "a2"]), ("shared", ["a1", "a2", "core"])):
    spec = json.loads((REF / "t-dual" / v / "lab.json").read_text())
    nodes = spec["nodes"]
    res = {}
    for k in [None] + kill:
        cfg = {n: (REF / "t-dual" / v / n / "frr.conf").read_text() for n in nodes}
        lab = Lab(spec, cfg)
        try:
            lab.up(); time.sleep(5); lab.converge()
            if k:
                lab.fail_node(k); time.sleep(6); lab.converge()
            res["none" if k is None else f"deactivate {k}"] = lab.probe("client", "10.2.0.10", 443)
        finally:
            R["teardown_leftovers"][f"t-dual/{v}/{k}"] = lab.down()
    R["T-DUAL"]["Q6"][v] = res

# T-FW Linux control: one router namespace with real netfilter.
fw = json.loads((REF / "t-fw/linux/lab.json").read_text())
FLOWS = {"F1": ("hu", "10.10.20.10", 443), "F2": ("ha", "10.10.30.10", 5432), "F3": ("hu", "10.10.30.10", 5432), "F4": ("hu", "10.10.20.10", 22)}
for cand in ("base", "cand-b", "cand-c"):
    procs = []
    try:
        sh(f"ip netns add {ns('fw')}")
        sh(f"ip netns exec {ns('fw')} sysctl -qw net.ipv4.ip_forward=1")
        for j, i in enumerate(fw["interfaces"]):
            h = ns(i["host"])
            sh(f"ip netns add {h} && ip -n {h} link set lo up")
            sh(f"ip link add cff{j}a type veth peer name cff{j}b")
            sh(f"ip link set cff{j}a netns {ns('fw')} && ip -n {ns('fw')} link set cff{j}a name {i['name']} && ip -n {ns('fw')} addr add {i['address']} dev {i['name']} && ip -n {ns('fw')} link set {i['name']} up")
            sh(f"ip link set cff{j}b netns {h} && ip -n {h} link set cff{j}b name eth0 && ip -n {h} addr add {i['host_address']} dev eth0 && ip -n {h} link set eth0 up")
            sh(f"ip -n {h} route add default via {i['address'].split('/')[0]}")
            for p in i.get("listen_tcp", []):
                procs.append(subprocess.Popen(f"ip netns exec {h} nc -lk -p {p} >/dev/null 2>&1", shell=True))
        sh(f"ip netns exec {ns('fw')} iptables-restore < {REF / 't-fw/linux' / (cand + '.rules')}")
        time.sleep(1)
        R["T-FW"]["Q1"][cand] = {f: ("PERMIT" if subprocess.run(f"ip netns exec {ns(h)} nc -z -w 2 {d} {p}", shell=True).returncode == 0 else "DENY")
                                 for f, (h, d, p) in FLOWS.items()}
    finally:
        for p in procs:
            p.kill()
        sh("pkill -f 'nc -lk' || true", check=False)
        for n in ["fw", "hu", "ha", "hd"]:
            sh(f"ip netns del {ns(n)}", check=False)

R["timings"]["total_s"] = round(time.monotonic() - t_all, 1)
R["versions"] = {"frr": sh("dpkg-query -W -f='${Version}' frr"), "iproute2": sh("dpkg-query -W -f='${Version}' iproute2"), "kernel": sh("uname -r").strip()}
(OUT / "lab_answers.json").write_text(json.dumps(R, indent=1, sort_keys=True))
print("wrote", OUT / "lab_answers.json", R["timings"])
