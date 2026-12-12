"""Spike H1 (TECHNICAL_FEASIBILITY_PLAN §4): FRR and Linux-namespace calibration harness.
Builds a topology from lab.json and per-node frr.conf files, runs real FRR daemons in network
namespaces, waits for convergence and records RIBs, BGP state and TCP probe results.
Requires root (CAP_NET_ADMIN). Every namespace is prefixed 'cf-' and removed on teardown."""
import json, os, shutil, subprocess, sys, time
from pathlib import Path

PFX = "cf-"
DAEMONS = ["zebra", "ospfd", "bgpd"]


def sh(cmd, check=True, capture=True):
    r = subprocess.run(cmd, shell=True, text=True, capture_output=capture)
    if check and r.returncode != 0:
        raise RuntimeError(f"{cmd}: {r.stderr.strip()}")
    return r.stdout


def ns(node):
    return PFX + node


def vtysh(node, cmd):
    return sh(f"vtysh -N {node} -c '{cmd}'")


class Lab:
    def __init__(self, spec, configs):
        self.spec, self.configs, self.procs = spec, configs, []
        self.nodes = list(configs)

    # ---- build ----
    def up(self):
        for n in self.nodes:
            sh(f"ip netns add {ns(n)}")
            sh(f"ip -n {ns(n)} link set lo up")
        for i, (a, ia, b, ib) in enumerate(self.spec.get("links", [])):
            sh(f"ip link add cfv{i}a type veth peer name cfv{i}b")
            sh(f"ip link set cfv{i}a netns {ns(a)} && ip -n {ns(a)} link set cfv{i}a name {ia} && ip -n {ns(a)} link set {ia} up")
            sh(f"ip link set cfv{i}b netns {ns(b)} && ip -n {ns(b)} link set cfv{i}b name {ib} && ip -n {ns(b)} link set {ib} up")
        for n, i in self.spec.get("stubs", []):
            # No dummy driver in this kernel: a veth whose peer stays inside the same namespace gives a carrier-up stub LAN.
            sh(f"ip -n {ns(n)} link add {i} type veth peer name {i}p && ip -n {ns(n)} link set {i} up && ip -n {ns(n)} link set {i}p up")
        for j, h in enumerate(self.spec.get("hosts", [])):
            hn = h["name"]; node, iface = h["attach"]
            sh(f"ip netns add {ns(hn)} && ip -n {ns(hn)} link set lo up")
            sh(f"ip link add cfh{j}a type veth peer name cfh{j}b")
            sh(f"ip link set cfh{j}a netns {ns(node)} && ip -n {ns(node)} link set cfh{j}a name {iface} && ip -n {ns(node)} link set {iface} up")
            sh(f"ip link set cfh{j}b netns {ns(hn)} && ip -n {ns(hn)} link set cfh{j}b name eth0 && ip -n {ns(hn)} link set eth0 up")
            sh(f"ip -n {ns(hn)} addr add {h['address']} dev eth0 && ip -n {ns(hn)} route add default via {h['gateway']}")
            for port in h.get("listen_tcp", []):
                self.procs.append(subprocess.Popen(f"ip netns exec {ns(hn)} nc -lk -p {port} >/dev/null 2>&1", shell=True))
        for n in self.nodes:
            sh(f"ip netns exec {ns(n)} sysctl -qw net.ipv4.ip_forward=1")
            d = Path(f"/etc/frr/{n}"); d.mkdir(parents=True, exist_ok=True)
            (d / "frr.conf").write_text(self.configs[n])
            (d / "vtysh.conf").write_text("service integrated-vtysh-config\n")
            (d / "daemons").write_text("")
            run = Path(f"/var/run/frr/{n}"); run.mkdir(parents=True, exist_ok=True)
            shutil.chown(d, "frr", "frr"); shutil.chown(run, "frr", "frr")
            for f in d.iterdir():
                shutil.chown(f, "frr", "frr")
            for dm in DAEMONS:
                sh(f"ip netns exec {ns(n)} /usr/lib/frr/{dm} -d -N {n} -i /var/run/frr/{n}/{dm}.pid -A 127.0.0.1")
        time.sleep(1)
        for n in self.nodes:
            sh(f"vtysh -N {n} -b", check=False)

    def down(self):
        for p in self.procs:
            p.kill()
        sh("pkill -f 'nc -lk' || true", check=False)
        for n in self.nodes:
            for dm in DAEMONS:
                pid = Path(f"/var/run/frr/{n}/{dm}.pid")
                if pid.exists():
                    sh(f"kill {pid.read_text().strip()} || true", check=False)
        time.sleep(1)
        for line in sh("ip netns list", check=False).splitlines():
            name = line.split()[0] if line else ""
            if name.startswith(PFX):
                sh(f"ip netns del {name}", check=False)
        for n in self.nodes:
            shutil.rmtree(f"/etc/frr/{n}", ignore_errors=True)
            shutil.rmtree(f"/var/run/frr/{n}", ignore_errors=True)
        left = [l for l in sh("ip netns list", check=False).splitlines() if l.startswith(PFX)]
        return left

    # ---- observe ----
    def rib(self, node):
        data = json.loads(vtysh(node, "show ip route json"))
        out = {}
        for prefix, entries in data.items():
            for e in entries:
                if e.get("selected"):
                    hops = sorted({h.get("ip") for h in e.get("nexthops", []) if h.get("ip")})
                    out[prefix] = {"protocol": e["protocol"], "next_hops": hops}
        return out

    def bgp(self, node):
        try:
            data = json.loads(vtysh(node, "show bgp ipv4 unicast summary json"))
        except Exception:
            return {}
        peers = data.get("peers", {}) if isinstance(data, dict) else {}
        return {f"{node}->{ip}": ("ESTABLISHED" if p.get("state") == "Established" else "NOT_ESTABLISHED") for ip, p in peers.items()}

    def converge(self, timeout=60, stable=3):
        last, same, t0 = None, 0, time.monotonic()
        while time.monotonic() - t0 < timeout:
            snap = json.dumps({n: (self.rib(n), self.bgp(n)) for n in self.nodes}, sort_keys=True)
            same = same + 1 if snap == last else 0
            last = snap
            if same >= stable:
                return round(time.monotonic() - t0, 1)
            time.sleep(2)
        return None

    def probe(self, host, dst, port):
        r = subprocess.run(f"ip netns exec {ns(host)} nc -z -w 2 {dst} {port}", shell=True)
        return "PERMIT" if r.returncode == 0 else "DENY"

    def fail_node(self, node):
        for line in sh(f"ip -n {ns(node)} -o link show").splitlines():
            ifn = line.split(":")[1].strip().split("@")[0]
            if ifn != "lo":
                sh(f"ip -n {ns(node)} link set {ifn} down")
