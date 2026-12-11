"""T-SCALE generator (S2): leaf-spine plus border routers in EOS syntax. Load input only; the
correctness smoke is that every generated eBGP session is ESTABLISHED."""
import ipaddress, sys
from pathlib import Path


def generate(n, out):
    out = Path(out); (out / "configs").mkdir(parents=True, exist_ok=True)
    spines = 4 if n <= 100 else 6 if n <= 200 else 8
    borders = 2
    leaves = n - spines - borders
    per_leaf = max(1, -(-2000 // leaves))
    p2p = ipaddress.ip_network("10.200.0.0/16").subnets(new_prefix=31)
    cfg = {f"spine{s}": [] for s in range(spines)}
    cfg.update({f"leaf{l}": [] for l in range(leaves)}); cfg.update({f"border{b}": [] for b in range(borders)})
    asn = {f"spine{s}": 65000 for s in range(spines)}
    asn.update({f"leaf{l}": 66000 + l for l in range(leaves)}); asn.update({f"border{b}": 65500 + b for b in range(borders)})
    ifcount = {k: 0 for k in cfg}; neigh = {k: [] for k in cfg}; nets = {k: [] for k in cfg}
    def link(a, b):
        net = next(p2p); ia, ib = ifcount[a] + 1, ifcount[b] + 1; ifcount[a] += 1; ifcount[b] += 1
        cfg[a] += [f"interface Ethernet{ia}", "   no switchport", f"   ip address {net[0]}/31", "!"]
        cfg[b] += [f"interface Ethernet{ib}", "   no switchport", f"   ip address {net[1]}/31", "!"]
        neigh[a].append((str(net[1]), asn[b])); neigh[b].append((str(net[0]), asn[a]))
    for s in range(spines):
        for l in range(leaves):
            link(f"spine{s}", f"leaf{l}")
        for b in range(borders):
            link(f"spine{s}", f"border{b}")
    pfx = ipaddress.ip_network("10.0.0.0/9").subnets(new_prefix=24)
    for l in range(leaves):
        for i in range(per_leaf):
            p = next(pfx); nets[f"leaf{l}"].append(str(p))
            cfg[f"leaf{l}"] += [f"interface Loopback{100 + i}", f"   ip address {p[1]}/24", "!"]
    acl_lines = 250
    for b in range(borders):
        cfg[f"border{b}"] += [f"ip access-list EDGE_IN_{b}"] + [f"   {10 * (i + 1)} permit tcp 10.{i // 250}.{i % 250}.0/24 any eq {1000 + i}" for i in range(acl_lines - 1)] + [f"   {10 * acl_lines} deny ip any any", "!"]
        cfg[f"border{b}"] += ["interface Ethernet100", "   no switchport", f"   ip address 192.0.2.{b * 4 + 1}/30", f"   ip access-group EDGE_IN_{b} in", "!"]
    for idx, (name, lines) in enumerate(cfg.items()):
        body = [f"hostname {name}", "!", "ip routing", "!"] + lines + [f"router bgp {asn[name]}", f"   router-id 10.255.{idx // 250}.{idx % 250 + 1}", "   maximum-paths 8"]
        body += [f"   neighbor {ip} remote-as {a}" for ip, a in neigh[name]]
        body += [f"   network {p}" for p in nets[name]] + ["!", "end"]
        (out / "configs" / f"{name}.cfg").write_text("! device: " + name + " (vEOS, EOS-4.32.2F)\n" + "\n".join(body) + "\n")
    return {"devices": len(cfg), "spines": spines, "leaves": leaves, "borders": borders, "prefixes": sum(len(v) for v in nets.values()),
            "acl_lines": acl_lines * borders, "ebgp_sessions": sum(len(v) for v in neigh.values())}


if __name__ == "__main__":
    print(generate(int(sys.argv[1]), sys.argv[2]))
