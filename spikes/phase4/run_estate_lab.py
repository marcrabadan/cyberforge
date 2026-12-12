"""Run E04 (routing/reply), E05 and E06 observations on the isolated estate lab. Never reads EXPECTED.json."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from estate_lab import EstateLab, ex

R = {"E04": {}, "E05": {}, "E06": {}, "leftovers": {}, "versions": {}}


def session(name, fn, **up):
    lab = EstateLab()
    try:
        lab.up(**up); R_ = fn(lab)
    finally:
        R["leftovers"][name] = lab.down()
    return R_


def e04(lab):
    out = {"baseline": {"c1->a1 tcp/443": lab.http("c1", "10.120.0.11"), "c1->a2 tcp/443": lab.http("c1", "10.120.0.12"),
                        "c1->d1 udp/53": lab.dns("c1", "10.130.0.11"), "c2->a1 tcp/443": lab.http("c2", "10.120.0.11"),
                        "c1->a1 tcp/22 (prohibited)": lab.tcp("c1", "10.120.0.11", 22),
                        "control: fw->a1 tcp/22 listener up": lab.tcp("fw", "10.120.0.11", 22)},
           "r1_routes": lab.r1_routes()}
    lab.policy(rule=False)
    out["fw-rule-removed"] = {"c1->a1 tcp/443": lab.http("c1", "10.120.0.11"), "c2->a1 tcp/443": lab.http("c2", "10.120.0.11"),
                              "c1->d1 udp/53": lab.dns("c1", "10.130.0.11")}
    lab.policy(rule=True)
    ex("fw", "ip route del 10.200.0.0/24 via 10.255.1.2")
    # Forward evidence: a counting rule (no target) in a1's INPUT chain counts c2's SYNs arriving at a1.
    ex("a1", "iptables -I INPUT 1 -s 10.200.0.10 -p tcp --dport 443 --syn")
    out["return-route-removed"] = {"c2->a1 tcp/443": lab.http("c2", "10.120.0.11"), "c1->a1 tcp/443": lab.http("c1", "10.120.0.11")}
    cnt = ex("a1", "iptables -L INPUT 1 -v -n -x", check=False).split()
    out["return-route-removed"]["a1_input_c2_syn_packets"] = int(cnt[0]) if cnt and cnt[0].isdigit() else -1
    return out


def e05(lab):
    obs = lambda: {"a1_reaches_gateway": lab.ping("a1", "10.120.0.1"), "a2_reaches_gateway": lab.ping("a2", "10.120.0.1"),
                   "a1_reaches_a2": lab.ping("a1", "10.120.0.12"), "c1_reaches_gateway": lab.ping("c1", "10.110.0.1"),
                   "d1_reaches_gateway": lab.ping("d1", "10.130.0.1"),
                   "vlan120_bridge_ports": lab.vlan_ports(120), "mode": lab.mode}
    out = {"baseline": obs()}
    lab.prune(120); out["vlan120-pruned"] = obs()
    lab.prune(120, restore=True); out["restored"] = obs()
    return out


def e05_alt(lab):
    return {"a1_reaches_gateway": lab.ping("a1", "10.120.0.1"), "a2_reaches_gateway": lab.ping("a2", "10.120.0.1")}


def e06(lab):
    served = lambda: {"app": lab.http("c1", "10.120.0.11") or lab.http("c1", "10.120.0.12"),
                      "dns": lab.dns("c1", "10.130.0.11") or lab.dns("c1", "10.130.0.12")}
    out = {"baseline": served()}
    ex("a1", "ip link set eth0 down"); out["a1_down_only"] = served(); ex("a1", "ip link set eth0 up"); ex("a1", "ip route add default via 10.120.0.1", check=False)
    ex("d1", "ip link set eth0 down"); out["d1_down_only"] = served()
    ex("d2", "ip link set eth0 down"); out["d1_and_d2_down"] = served()
    ex("d1", "ip link set eth0 up"); ex("d2", "ip link set eth0 up")
    for h in ("d1", "d2"):
        ex(h, "ip route add default via 10.130.0.1", check=False)
    # transport without transaction: replace d1's resolver with a UDP sink that never answers
    import subprocess
    lab.stop_dns("d1")
    sink = subprocess.Popen(f"ip netns exec cfe-d1 nc -u -l -k 53", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    out["sink"] = {"udp53_transport_open": lab.udp_open("c1", "10.130.0.11"), "dns_transaction": lab.dns("c1", "10.130.0.11")}
    sink.kill(); subprocess.run("pkill -f 'nc -u -l -k 53'", shell=True); lab.start_dns("d1"); time.sleep(1)
    lab.policy(rule=False); out["fw-rule-removed"] = served(); lab.policy(rule=True)
    lab.prune(120); out["vlan120-pruned"] = served()
    return out


t0 = time.monotonic()
R["E04"] = session("e04", e04)
R["E05"] = session("e05", e05)
R["E05"]["alternate_trunk"] = session("e05alt", e05_alt, trunk_vlans="110,130", alt_trunk=True)
R["E06"] = session("e06", e06)
from frr_lab import sh
R["versions"] = {"frr": sh("dpkg-query -W -f='${Version}' frr"), "dnsmasq": sh("dnsmasq --version | head -1").strip(), "kernel": sh("uname -r").strip()}
R["seconds"] = round(time.monotonic() - t0, 1)
Path(sys.argv[1]).write_text(json.dumps(R, indent=1, sort_keys=True))
print(json.dumps(R, indent=1)[:3500])
