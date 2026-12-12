"""In-house layer-2 engine (ADR-0015, minimum VLAN model for E05).

Normalized facts: ports {"dev:port": {"mode": access|trunk|subifs|host|unknown, ...}} and links
[["dev:port", "dev:port"]]. Ports of one switch that carry a VLAN are bridged. A link carries a VLAN
when both ends carry it compatibly: untagged (access, host) or tagged (trunk allowed list, routed
sub-interface tags). An unrecognized port mode makes every VLAN through that port UNKNOWN.
Reachability is three-valued: YES (a definite path), UNKNOWN (only through unknown carriage), NO.
No STP, no timing, no MAC learning: Project Phase 4 claims none of these.
"""
import re
from collections import deque

VERSION = "l2-vlan@1"
YES, NO, UNKNOWN = "YES", "NO", "UNKNOWN"


def extract_eos(device, text):
    """Profile extractor for EOS switchport configuration (spike S3: Batfish exposes VLAN data but no STP)."""
    ports, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^interface (\S+)", line)
        if m:
            cur = f"{device}:{m.group(1)}"; ports[cur] = {"mode": "access", "vlan": 1}; continue
        if cur is None or not line.startswith("   "):
            if not line.startswith(" "):
                cur = None
            continue
        s = line.strip()
        if s.startswith("switchport mode "):
            mode = s.split()[-1]
            ports[cur]["mode"] = mode if mode in ("access", "trunk") else "unknown"
            if mode == "trunk":
                ports[cur].setdefault("allowed", list(range(1, 4095)))
        elif s.startswith("switchport access vlan "):
            ports[cur]["vlan"] = int(s.split()[-1])
        elif s.startswith("switchport trunk allowed vlan "):
            ports[cur]["allowed"] = parse_vlans(s.split()[-1])
    return ports


def extract_panos_subifs(device, text):
    ports = {}
    for m in re.finditer(r"set network interface ethernet (\S+) layer3 units \S+\.(\d+) tag (\d+)", text):
        p = ports.setdefault(f"{device}:{m.group(1)}", {"mode": "subifs", "vlans": []})
        p["vlans"] = sorted(set(p["vlans"]) | {int(m.group(3))})
    return ports


def parse_vlans(spec):
    out = []
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-"); out += range(int(a), int(b) + 1)
        elif part.strip():
            out.append(int(part))
    return sorted(set(out))


def carriage(port, vlan):
    """('untagged'|'tagged'|None|'unknown') for one port and VLAN."""
    m = port.get("mode")
    if m == "down":
        return None
    if m == "unknown":
        return "unknown"
    if m == "access":
        return "untagged" if port.get("vlan") == vlan else None
    if m == "host":
        return "untagged-host"
    if m == "trunk":
        return "tagged" if vlan in port.get("allowed", []) else None
    if m == "subifs":
        return "tagged" if vlan in port.get("vlans", []) else None
    return "unknown"


def _compatible(a, b):
    if "unknown" in (a, b):
        return UNKNOWN
    if a is None or b is None:
        return NO
    ta = "tagged" if a == "tagged" else "untagged"
    tb = "tagged" if b == "tagged" else "untagged"
    return YES if ta == tb else NO


def apply_overlay(ports, overlay):
    """overlay: {"pruned": [[port, vlan]], "down_ports": [port], "down_nodes": [dev]}"""
    out = {k: dict(v) for k, v in ports.items()}
    for port, vlan in overlay.get("pruned", []):
        if port in out and "allowed" in out[port]:
            out[port]["allowed"] = [v for v in out[port]["allowed"] if v != vlan]
    for port in overlay.get("down_ports", []):
        if port in out:
            out[port] = {"mode": "down"}
    for dev in overlay.get("down_nodes", []):
        for port in out:
            if port.split(":")[0] == dev:
                out[port] = {"mode": "down"}
    return out


def reach(ports, links, src_port, dst_port, vlan):
    """Three-valued reachability between two ports on one VLAN. Host ports are untagged members."""
    def carries(p):
        c = carriage(ports.get(p, {"mode": "unknown"}), vlan)
        return c
    if carries(src_port) is None or carries(dst_port) is None:
        return NO
    adj = {}
    for a, b in links:
        e = _compatible(carries(a), carries(b))
        if e != NO:
            adj.setdefault(a, []).append((b, e)); adj.setdefault(b, []).append((a, e))
    by_dev = {}
    for p in ports:
        c = carries(p)
        if c is not None and ports[p].get("mode") in ("access", "trunk", "unknown"):
            by_dev.setdefault(p.split(":")[0], []).append((p, UNKNOWN if c == "unknown" else YES))
    for dev, members in by_dev.items():
        for p, e in members:
            for q, f in members:
                if p != q:
                    adj.setdefault(p, []).append((q, UNKNOWN if UNKNOWN in (e, f) else YES))
    best = {src_port: YES}
    dq = deque([src_port])
    while dq:
        p = dq.popleft()
        for q, e in adj.get(p, []):
            val = YES if (best[p] == YES and e == YES) else UNKNOWN
            if best.get(q) == YES or (best.get(q) == UNKNOWN and val == UNKNOWN):
                continue
            best[q] = val; dq.append(q)
    return best.get(dst_port, NO)


def members(ports, vlan, device):
    return sorted(p.split(":", 1)[1] for p in ports if p.startswith(device + ":") and carriage(ports[p], vlan) in ("untagged", "tagged"))
