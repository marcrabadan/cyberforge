"""Example 8: a regional internet provider's network edge."""
from .common import Env, ago


def peer(ip, asn, desc, auth, max_prefix, rov, filt):
    return {"neighbor": ip, "remote_asn": asn, "description": desc, "auth": auth, "max_prefix": max_prefix, "rpki_rov": rov, "inbound_filter": filt}


def build():
    e = Env(site="pop-1", owner="NOC")
    good = dict(mgmt_access="out_of_band", mgmt_protocols=["ssh", "netconf"], snmp_version="v3", aaa="tacacs", config_backup=True)
    for i, name, zone, crit, ip, owner in (
            ("net-transit-a", "Transit A 100G circuit", "Edge", 5, "192.0.2.0/31", "Transit A"),
            ("net-transit-b", "Transit B 100G circuit", "Edge", 5, "192.0.2.2/31", "Transit B"),
            ("net-ixp", "IXP peering LAN", "Edge", 4, "198.51.100.0/24", "Internet exchange"),
            ("net-upstream", "Internet reachability", "Edge", 5, "", "NOC"),
            ("net-core", "Backbone", "Core", 5, "10.0.0.0/16", "NOC"),
            ("net-mgmt", "Out-of-band management", "Management", 4, "172.16.0.0/24", "NOC"),
            ("net-ftth", "FTTH customers", "Access", 5, "100.64.0.0/16", "NOC"),
            ("net-biz", "Business customers", "Access", 5, "203.0.113.0/24", "NOC")):
        e.asset(i, "network_segment", name, zone, crit, ip=ip, owner=owner)
    e.asset("br-01", "router", "border-01", "Edge", 5, ip="192.0.2.1", vendor="Juniper Networks", model="MX204", fw="21.4R3-S4",
            routing_protocols=["bgp", "isis"], bgp_asn=64500, last_patched=ago(1000), internet_facing=True,
            bgp_peers=[peer("192.0.2.0", 64496, "Transit A", "tcp-ao", 1200000, True, True), peer("198.51.100.250", 64498, "IXP route server", "md5", 200000, True, True),
                       peer("198.51.100.77", 64499, "Content network (IXP bilateral)", "none", None, True, False)], **good)
    e.asset("br-02", "router", "border-02", "Edge", 5, ip="192.0.2.3", vendor="Juniper Networks", model="MX204", fw="21.4R3-S4",
            routing_protocols=["bgp", "isis"], bgp_asn=64500, last_patched=ago(1000), internet_facing=True,
            bgp_peers=[peer("192.0.2.2", 64497, "Transit B", "none", 1200000, False, True), peer("198.51.100.251", 64498, "IXP route server", "md5", 200000, True, True)], **good)
    for n, ip in (("rr-01", "10.0.0.1"), ("rr-02", "10.0.0.2")):
        e.asset(n, "router", n, "Core", 5, ip=ip, vendor="Cisco", model="IOS XRv 9000", fw="7.9.2", routing_protocols=["bgp", "isis"], bgp_asn=64500,
                last_patched=ago(200), **good)
    for n, ip in (("core-01", "10.0.0.11"), ("core-02", "10.0.0.12")):
        e.asset(n, "router", n, "Core", 5, ip=ip, vendor="Juniper Networks", model="PTX10001-36MR", fw="23.2R2-EVO", routing_protocols=["isis", "mpls"],
                last_patched=ago(150), **good)
    e.asset("agg-ftth", "router", "bng-ftth-01", "Access", 5, ip="10.0.2.1", vendor="Juniper Networks", model="MX480", fw="22.4R3",
            routing_protocols=["isis"], last_patched=ago(300), **good)
    e.asset("agg-biz", "router", "agg-biz-01", "Access", 5, ip="10.0.2.2", vendor="Cisco", model="ASR 1002-HX", fw="17.9.3", mgmt_access="internal",
            mgmt_protocols=["telnet", "ssh", "http"], snmp_version="v2c", aaa="local", config_backup=False, routing_protocols=["isis", "bgp"], last_patched=ago(1150))
    srv = dict(os="Debian", osv="12", vendor="Dell", model="PowerEdge R650", os_build="6.1.0-27-amd64", last_patched=ago(28), auto_updates=True,
               endpoint_protection=True)
    for n, name, zone, crit, ip, ports in (("dns-01", "resolver-01", "Services", 5, "10.0.3.53", ["53/udp", "53/tcp"]),
                                           ("dns-02", "resolver-02", "Services", 5, "10.0.3.54", ["53/udp", "53/tcp"]),
                                           ("rpki-01", "rpki-01", "Services", 4, "10.0.3.81", ["3323/tcp", "8323/tcp"]),
                                           ("rpki-02", "rpki-02", "Services", 4, "10.0.3.82", ["3323/tcp", "8323/tcp"]),
                                           ("nms-01", "nms-01", "Management", 3, "172.16.0.20", ["443/tcp", "162/udp"]),
                                           ("aaa-01", "ise-01", "Management", 4, "172.16.0.30", ["49/tcp", "443/tcp"])):
        e.asset(n, "server", name, zone, crit, ip=ip, listening_ports=ports, **srv)
    e.asset("resolver", "dns", "Recursive DNS (Unbound, anycast)", "Services", 5, sw="Unbound", swv="1.19.0", listening_ports=["53/udp", "53/tcp"])
    e.asset("rpki", "service", "RPKI validator (Routinator)", "Services", 4, sw="Routinator", swv="0.12.1", deployment="bare_metal", language="rust",
            language_version="1.71", listening_ports=["3323/tcp", "8323/tcp"])
    e.asset("nms", "application", "Network monitoring (Zabbix)", "Management", 3, sw="Zabbix", swv="6.0.23", authentication="sso")
    e.asset("tacacs", "identity", "TACACS+ (Cisco ISE)", "Management", 4, sw="Cisco Identity Services Engine", swv="3.3 Patch 4", authentication="mfa")
    e.asset("oob", "other", "Console server", "Management", 4, ip="172.16.0.2", vendor="Opengear", model="CM8148")
    e.net("br-01", "net-transit-a", "net-ixp", group="upstream")
    e.net("br-02", "net-transit-b", "net-ixp", group="upstream")
    for r in ("br-01", "br-02", "rr-01", "rr-02", "agg-ftth", "agg-biz", "dns-01", "dns-02", "rpki-01", "rpki-02"):
        e.net(r, "net-core")
    e.dep("net-core", "core-01", "core-02", group="core")
    e.dep("net-upstream", "br-01", "br-02", group="border")
    e.dep("net-upstream", "rr-01", "rr-02", group="reflectors")
    for seg, agg in (("net-ftth", "agg-ftth"), ("net-biz", "agg-biz")):
        e.dep(seg, agg, "net-upstream", "resolver")
    e.on("resolver", "dns-01", "dns-02", group="anycast")
    e.dep("resolver", "net-upstream")
    e.on("rpki", "rpki-01", "rpki-02", group="pair")
    e.on("nms", "nms-01")
    e.on("tacacs", "aaa-01")
    for a in ("nms-01", "aaa-01", "oob"):
        e.net(a, "net-mgmt")
    for r in ("br-01", "br-02"):
        e.talks(r, "rpki", "tacacs")
    e.comp("rpki", "crates.io", [("routinator", "0.12.1"), ("bcder", "0.7.2"), ("rpki", "0.16.1")])
    e.cve("CVE-2023-4481", "firmware", "MX204", "21.4R3-S4", "21.4R3-S5", 7.5, note="A malformed BGP UPDATE attribute can reset sessions")
    e.cve("CVE-2023-20198", "firmware", "ASR 1002-HX", "17.9.3", "17.9.4a", 10.0, kev=True, note="Web UI privilege escalation; exploited when the HTTP server is enabled")
    e.cve("CVE-2023-50387", "software", "Unbound", "1.19.0", "1.19.1", 7.5, note="KeyTrap DNSSEC validation denial of service")
    e.cve("CVE-2023-39915", "software", "Routinator", "0.12.1", "0.12.2", 7.5, note="Crash on malformed RPKI objects; routers keep the last validated data")
    e.cve("CVE-2023-39916", "software", "Routinator", "0.12.1", "0.12.2", 6.5)
    e.cve("CVE-2025-20281", "software", "Cisco Identity Services Engine", "3.3 Patch 4", "3.3 Patch 7", 10.0, kev=True, note="Unauthenticated remote code execution as root")
    return e, {
        "title": "Internet provider edge", "name": "Example 8: internet provider edge",
        "teaches": "BGP session security, route reflectors, provider-scale dependencies",
        "summary": "Juniper border routers with transit and IXP BGP, Cisco route reflectors, core, access, Unbound and RPKI.",
        "description": "A regional internet provider: two Juniper MX204 border routers with transit and internet exchange BGP sessions, Cisco IOS XRv route reflectors, a Juniper PTX core pair, aggregation routers for home and business customers, Unbound resolvers, Routinator RPKI validators, Zabbix, Cisco ISE for TACACS+, and out-of-band management. Circuits and internet reachability are modeled as network segments.",
        "practice": [
            "Infrastructure: open border-01 and border-02 and compare their BGP peers. The content network peer has no inbound filter; Transit B has no session authentication or RPKI validation.",
            "Impact: fail net-transit-a. border-01 still reaches the internet through the IXP. Then fail border-01 and border-02 together: customers lose the internet while the backbone stays up.",
            "Impact: fail rr-01 and rr-02 together. The route reflectors are a second shared dependency of internet reachability.",
            "Exposure: agg-biz-01 runs IOS XE 17.9.3 with the HTTP server on, which is how CVE-2023-20198 was exploited, plus telnet, local accounts and no configuration backup. The ISE server that authenticates every router has a known exploited flaw (CVE-2025-20281).",
        ]}
