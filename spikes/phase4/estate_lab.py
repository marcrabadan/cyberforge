"""Isolated reference lab for the Project Phase 4 estate (E04 routing and return path, E05 VLAN
forwarding, E06 service transactions). Linux namespaces only; fixture addresses only.

- s1: a VLAN-filtering Linux bridge (the 802.1Q oracle) with access ports per the s1 config and a
  tagged trunk to fw.
- fw: a Linux router with 802.1Q sub-interfaces and a stateful netfilter policy that states the
  *intent* of fw1's PAN-OS rules. It is an oracle for forwarding, routing and reply behaviour, not
  for PAN-OS semantics.
- r1: real FRR (zebra + staticd) with the estate's r1.frr.conf.
- a1/a2 serve a token-free HTTP success marker on tcp/443; d1/d2 run dnsmasq with one record.
Steady states only: real observations qualify before/after states, not sub-second timing.
"""
import json, os, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from frr_lab import sh

ROOT = Path(__file__).resolve().parents[2]
EST = ROOT / "tests/reference/phase4/estate"
P = "cfe-"
HOSTS = {"c1": ("10.110.0.10/24", "10.110.0.1", 110), "a1": ("10.120.0.11/24", "10.120.0.1", 120), "a2": ("10.120.0.12/24", "10.120.0.1", 120),
         "d1": ("10.130.0.11/24", "10.130.0.1", 130), "d2": ("10.130.0.12/24", "10.130.0.1", 130)}
POLICY = """*filter
:INPUT ACCEPT [0:0]
:FORWARD DROP [0:0]
:OUTPUT ACCEPT [0:0]
-A FORWARD -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
-A FORWARD -i tr110 -o tr120 -p tcp --dport 22 -j DROP
{client_to_app}-A FORWARD -i tr110 -o tr130 -s 10.110.0.0/24 -d 10.130.0.11,10.130.0.12 -p udp --dport 53 -j ACCEPT
-A FORWARD -i transit -o tr120 -s 10.200.0.0/24 -d 10.120.0.11,10.120.0.12 -p tcp --dport 443 -j ACCEPT
COMMIT
"""
C2A = "-A FORWARD -i tr110 -o tr120 -s 10.110.0.0/24 -d 10.120.0.11,10.120.0.12 -p tcp --dport 443 -j ACCEPT\n"


def ns(n):
    return P + n


def ex(n, cmd, check=True):
    return sh(f"ip netns exec {ns(n)} {cmd}", check=check)


def dot1q_probe():
    """802.1Q needs the 8021q module and bridge vlan_filtering. Returns (ok, diagnostic output)."""
    sh("ip netns add cfe-probe", check=False)
    r = subprocess.run("ip netns exec cfe-probe sh -c 'ip link add name cfbr type bridge && ip link set dev cfbr type bridge vlan_filtering 1 && "
                       "ip link add name cfv type veth peer name cfw && ip link add link cfv name cfv.5 type vlan id 5' && echo yes",
                       shell=True, capture_output=True, text=True)
    sh("ip netns del cfe-probe", check=False)
    return r.stdout.strip().endswith("yes"), (r.stdout + r.stderr).strip()


def dot1q_available():
    return dot1q_probe()[0]


def select_mode(mode=None):
    """ESTATE_LAB_MODE=8021q makes the lab fail instead of falling back (CI); unset, it probes."""
    want = mode or os.environ.get("ESTATE_LAB_MODE")
    ok, diag = dot1q_probe()
    if want == "8021q" and not ok:
        raise SystemExit(f"802.1Q required but unavailable: {diag}")
    return want or ("8021q" if ok else "per-vlan")


class EstateLab:
    """mode '8021q': one VLAN-filtering bridge and tagged trunks (the real oracle).
    mode 'per-vlan': one plain bridge per VLAN and one wire per VLAN on each trunk, for kernels
    without 8021q; it checks membership and topology, not 802.1Q tagging."""

    def __init__(self, mode=None):
        self.procs = []
        self.mode = select_mode(mode)

    def up(self, trunk_vlans="110,120,130", alt_trunk=False):
        for n in ["s1", "fw", "r1", "c2"] + list(HOSTS):
            sh(f"ip netns add {ns(n)}"); ex(n, "ip link set lo up")
        if self.mode == "8021q":
            ex("s1", "ip link add br0 type bridge vlan_filtering 1 stp_state 0"); ex("s1", "ip link set br0 up")
        else:
            for v in (110, 120, 130):
                ex("s1", f"ip link add br{v} type bridge stp_state 0"); ex("s1", f"ip link set br{v} up")
        for h, (addr, gw, vlan) in HOSTS.items():
            sh(f"ip link add {h}p type veth peer name {h}e")
            sh(f"ip link set {h}p netns {ns('s1')}"); sh(f"ip link set {h}e netns {ns(h)}")
            if self.mode == "8021q":
                ex("s1", f"ip link set {h}p master br0"); ex("s1", f"ip link set {h}p up")
                ex("s1", f"bridge vlan del dev {h}p vid 1"); ex("s1", f"bridge vlan add dev {h}p vid {vlan} pvid untagged")
            else:
                ex("s1", f"ip link set {h}p master br{vlan}"); ex("s1", f"ip link set {h}p up")
            ex(h, f"ip link set {h}e name eth0"); ex(h, f"ip addr add {addr} dev eth0"); ex(h, "ip link set eth0 up")
            ex(h, f"ip route add default via {gw}")
        self._trunk("trunk", trunk_vlans, gateways=not alt_trunk)
        if alt_trunk:
            self._trunk("trunk2", "120", gateways=False)
            ex("fw", "ip link add br120 type bridge"); ex("fw", "ip link set br120 up")
            for t in ("tr120", "t2r120"):
                if ex("fw", f"ip -o link show {t}", check=False):
                    ex("fw", f"ip link set {t} master br120")
            ex("fw", "ip addr add 10.120.0.1/24 dev br120")
            for v in (110, 130):
                ex("fw", f"ip addr add 10.{v}.0.1/24 dev tr{v}")
        sh(f"ip link add fwt type veth peer name r1t")
        sh(f"ip link set fwt netns {ns('fw')}"); sh(f"ip link set r1t netns {ns('r1')}")
        ex("fw", "ip link set fwt name transit"); ex("fw", "ip addr add 10.255.1.1/30 dev transit"); ex("fw", "ip link set transit up")
        ex("r1", "ip link set r1t name eth0"); ex("r1", "ip link set eth0 up")
        sh(f"ip link add r1c type veth peer name c2e")
        sh(f"ip link set r1c netns {ns('r1')}"); sh(f"ip link set c2e netns {ns('c2')}")
        ex("r1", "ip link set r1c name eth1"); ex("r1", "ip link set eth1 up")
        ex("c2", "ip link set c2e name eth0"); ex("c2", "ip addr add 10.200.0.10/24 dev eth0"); ex("c2", "ip link set eth0 up")
        ex("c2", "ip route add default via 10.200.0.1")
        ex("fw", "sysctl -qw net.ipv4.ip_forward=1"); ex("r1", "sysctl -qw net.ipv4.ip_forward=1")
        # The fixture firewall and router declare no reverse-path check (PAN-OS has no uRPF unless a
        # zone protection profile enables it). Pin it off: a new namespace may inherit the host's
        # rp_filter, which differs between hosts (GitHub runners use loose mode).
        for n in ("fw", "r1"):
            ex(n, "sh -c 'for f in /proc/sys/net/ipv4/conf/*/rp_filter; do echo 0 > $f; done'")
        ex("fw", "ip route add 10.200.0.0/24 via 10.255.1.2")
        self.policy(rule=True)
        self._frr()
        for h in ("a1", "a2"):
            Path(f"/tmp/cfe-www-{h}").mkdir(exist_ok=True); Path(f"/tmp/cfe-www-{h}/index.html").write_text(f"ok-marker {h}\n")
            self.procs.append(subprocess.Popen(f"ip netns exec {ns(h)} python3 -m http.server 443 --bind 0.0.0.0 --directory /tmp/cfe-www-{h}",
                                               shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        self.procs.append(subprocess.Popen(f"exec ip netns exec {ns('a1')} nc -lk -p 22", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        self.dns_procs = {}
        for h in ("d1", "d2"):
            self.start_dns(h)
        time.sleep(2)

    def start_dns(self, h):
        self.dns_procs[h] = subprocess.Popen(f"exec ip netns exec {ns(h)} dnsmasq --no-daemon --no-resolv --no-hosts --port=53 "
                                             f"--address=/app.branch.test/10.120.0.11 --listen-address=0.0.0.0 --bind-interfaces --user=root",
                                             shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.procs.append(self.dns_procs[h])

    def stop_dns(self, h):
        p = self.dns_procs.pop(h); p.kill(); p.wait()

    def _trunk(self, name, vlans, gateways=True):
        pre = "tr" if name == "trunk" else "t2r"
        if self.mode == "8021q":
            sh(f"ip link add {name}s type veth peer name {name}f")
            sh(f"ip link set {name}s netns {ns('s1')}"); sh(f"ip link set {name}f netns {ns('fw')}")
            ex("s1", f"ip link set {name}s master br0"); ex("s1", f"ip link set {name}s up"); ex("s1", f"bridge vlan del dev {name}s vid 1")
            for v in vlans.split(","):
                ex("s1", f"bridge vlan add dev {name}s vid {v}")
            ex("fw", f"ip link set {name}f name {name}"); ex("fw", f"ip link set {name} up")
            for v in vlans.split(","):
                ex("fw", f"ip link add link {name} name {pre}{v} type vlan id {v}"); ex("fw", f"ip link set {pre}{v} up")
        else:
            for v in vlans.split(","):
                sh(f"ip link add {pre}{v}s type veth peer name {pre}{v}f")
                sh(f"ip link set {pre}{v}s netns {ns('s1')}"); sh(f"ip link set {pre}{v}f netns {ns('fw')}")
                ex("s1", f"ip link set {pre}{v}s master br{v}"); ex("s1", f"ip link set {pre}{v}s up")
                ex("fw", f"ip link set {pre}{v}f name {pre}{v}"); ex("fw", f"ip link set {pre}{v} up")
        if gateways:
            for v in vlans.split(","):
                ex("fw", f"ip addr add 10.{v}.0.1/24 dev {pre}{v}")

    def prune(self, vlan, restore=False):
        """Remove (or restore) one VLAN from the s1-fw trunk."""
        if self.mode == "8021q":
            ex("s1", f"bridge vlan {'add' if restore else 'del'} dev trunks vid {vlan}")
        else:
            ex("s1", f"ip link set tr{vlan}s {'master br' + str(vlan) if restore else 'nomaster'}")
        time.sleep(1)

    def vlan_ports(self, vlan):
        if self.mode == "8021q":
            rows = json.loads(ex("s1", "bridge -j vlan show") or "[]")
            return sorted(r["ifname"] for r in rows if r["ifname"] != "br0" and any(v.get("vlan") == vlan for v in r.get("vlans", [])))
        return sorted(l.split(":")[1].strip().split("@")[0] for l in ex("s1", f"ip -o link show master br{vlan}").splitlines())

    def _frr(self):
        d = Path("/etc/frr/r1e"); d.mkdir(parents=True, exist_ok=True)
        (d / "frr.conf").write_text((EST / "configs/r1.frr.conf").read_text())
        (d / "vtysh.conf").write_text("service integrated-vtysh-config\n"); (d / "daemons").write_text("")
        run = Path("/var/run/frr/r1e"); run.mkdir(parents=True, exist_ok=True)
        sh(f"chown -R frr:frr {d} {run}")
        for dm in ("zebra", "staticd"):
            ex("r1", f"/usr/lib/frr/{dm} -d -N r1e -i /var/run/frr/r1e/{dm}.pid -A 127.0.0.1")
        time.sleep(1); sh("vtysh -N r1e -b", check=False); time.sleep(1)

    def policy(self, rule=True):
        Path("/tmp/cfe-policy").write_text(POLICY.format(client_to_app=C2A if rule else ""))
        ex("fw", "iptables-restore < /tmp/cfe-policy")
        ex("fw", "conntrack -F", check=False)

    # ---- observations ---------------------------------------------------------------------
    def http(self, src, dst):
        r = subprocess.run(f"ip netns exec {ns(src)} timeout 4 python3 -c \"import urllib.request;print(urllib.request.urlopen('http://{dst}:443/', timeout=3).read().decode().strip())\"",
                           shell=True, capture_output=True, text=True)
        return r.stdout.strip().startswith("ok-marker")

    def dns(self, src, server):
        r = subprocess.run(f"ip netns exec {ns(src)} dig +time=2 +tries=1 +short @{server} app.branch.test A", shell=True, capture_output=True, text=True)
        return r.stdout.strip() == "10.120.0.11"

    def udp_open(self, src, server):
        """Transport-only evidence: an ICMP port-unreachable would make the send fail."""
        r = subprocess.run(f"ip netns exec {ns(src)} timeout 3 nc -u -z -w 2 {server} 53", shell=True)
        return r.returncode == 0

    def tcp(self, src, dst, port):
        return subprocess.run(f"ip netns exec {ns(src)} nc -z -w 2 {dst} {port}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0

    def ping(self, src, dst):
        return subprocess.run(f"ip netns exec {ns(src)} ping -c 2 -W 1 {dst}", shell=True, stdout=subprocess.DEVNULL).returncode == 0

    def r1_routes(self):
        data = json.loads(sh("vtysh -N r1e -c 'show ip route json'"))
        return sorted(p for p, es in data.items() if any(e.get("selected") for e in es))

    def down(self):
        for p in self.procs:
            p.kill()
        sh("pkill -f 'http.server 443' || true; pkill -f 'dnsmasq --no-daemon' || true; pkill -f 'nc -lk -p 22' || true", check=False)
        for dm in ("zebra", "staticd"):
            f = Path(f"/var/run/frr/r1e/{dm}.pid")
            if f.exists():
                sh(f"kill {f.read_text().strip()} || true", check=False)
        time.sleep(0.5)
        for l in sh("ip netns list", check=False).splitlines():
            if l.startswith(P):
                sh(f"ip netns del {l.split()[0]}", check=False)
        return [l for l in sh("ip netns list", check=False).splitlines() if l.startswith(P)]
