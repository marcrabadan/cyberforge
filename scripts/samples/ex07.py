"""Example 7: a headquarters and two branches over MPLS."""
from .common import CVE_2024_38063, CVE_2025_62215, Env, ago


def build():
    e = Env(owner="Network team")
    good = dict(snmp_version="v3", aaa="tacacs", config_backup=True)
    for n, ip in (("hq-fw-01", "203.0.113.2"), ("hq-fw-02", "203.0.113.3")):
        e.asset(n, "firewall", n, "Perimeter", 5, site="hq", ip=ip, vendor="Fortinet", model="FortiGate 200F", fw="7.4.8", mgmt_access="out_of_band",
                mgmt_protocols=["ssh", "https"], last_patched=ago(20), internet_facing=True, **good)
    e.asset("hq-rtr", "router", "hq-wan-rtr", "WAN", 5, site="hq", ip="10.70.255.1", vendor="Cisco", model="ISR 4451-X", fw="17.12.4",
            mgmt_access="out_of_band", mgmt_protocols=["ssh"], routing_protocols=["bgp", "ospf"], bgp_asn=65010, last_patched=ago(30),
            bgp_peers=[{"neighbor": "192.0.2.9", "remote_asn": 64496, "description": "ISP A internet", "auth": "tcp-ao", "max_prefix": 1000,
                        "rpki_rov": True, "inbound_filter": True}], **good)
    for n, ip in (("hq-core-01", "10.70.0.2"), ("hq-core-02", "10.70.0.3")):
        e.asset(n, "switch", n, "Core", 5, site="hq", ip=ip, vendor="Cisco", model="Catalyst 9500-24Y4C", fw="17.12.4", mgmt_access="out_of_band",
                mgmt_protocols=["ssh"], **good)
    for i, name, zone, crit, site, ip, vlan, owner in (
            ("net-hq-servers", "HQ servers VLAN 10", "Servers", 5, "hq", "10.70.10.0/24", "10", "Network team"),
            ("net-hq-users", "HQ users VLAN 20", "Office", 4, "hq", "10.70.20.0/24", "20", "Network team"),
            ("net-mpls", "MPLS WAN", "WAN", 5, "", "10.255.0.0/16", "", "Carrier"),
            ("net-inet-hq", "HQ internet circuit", "WAN", 4, "hq", "203.0.113.0/29", "", "ISP A"),
            ("net-inet-north", "North internet circuit", "WAN", 3, "north", "198.51.100.64/29", "", "ISP B"),
            ("net-vpn-north", "North internet VPN", "WAN", 4, "north", "", "", "Network team"),
            ("net-north", "North LAN", "North", 4, "north", "10.71.0.0/24", "10", "Network team"),
            ("net-south", "South LAN", "South", 4, "south", "10.72.0.0/24", "10", "Network team")):
        e.asset(i, "network_segment", name, zone, crit, site=site, ip=ip, vlan=vlan, owner=owner)
    srv = dict(auto_updates=True, endpoint_protection=True, owner="IT team")
    e.windows("srv-hq-01", "server", "hq-srv-01", "Servers", 5, "Windows Server 2022", "2022_now", site="hq", ip="10.70.10.11", vendor="HPE",
              model="ProLiant DL380 Gen10 Plus", last_patched=ago(18), **srv)
    e.windows("srv-hq-02", "server", "hq-srv-02", "Servers", 5, "Windows Server 2022", "2022_now", site="hq", ip="10.70.10.12", vendor="HPE",
              model="ProLiant DL380 Gen10 Plus", last_patched=ago(18), **srv)
    e.windows("br-n-srv", "server", "north-srv-01", "North", 4, "Windows Server 2022", "2022_feb24", site="north", ip="10.71.0.10", vendor="HPE",
              model="ProLiant DL20 Gen10 Plus", last_patched=ago(1000), **srv)
    e.asset("directory", "identity", "Active Directory", "Servers", 5, site="hq", sw="Active Directory Domain Services", swv="2022",
            authentication="mfa", data_classification="restricted", owner="IT team")
    e.asset("internal-dns", "dns", "Internal DNS", "Servers", 5, site="hq", sw="Windows Server DNS", swv="2022", owner="IT team")
    e.asset("orders", "application", "Order system (Business Central)", "Servers", 5, site="hq", sw="Microsoft Dynamics 365 Business Central", swv="25.0",
            authentication="sso", data_classification="restricted", owner="Sales operations")
    e.asset("intranet", "application", "Intranet (Confluence)", "Servers", 3, site="hq", sw="Confluence Data Center", swv="8.3.2", language="java",
            language_version="17", authentication="sso", data_classification="internal", owner="IT team")
    desk = dict(auto_updates=True, disk_encryption=True, endpoint_protection=True, owner="IT team")
    e.windows("hq-pc", "pc", "HQ finance PC", "Office", 3, "Windows 11 24H2", "11_24h2_now", site="hq", ip="10.70.20.101", vendor="Lenovo",
              model="ThinkCentre M70q Gen 4", last_patched=ago(12), **desk)
    e.asset("br-n-rtr", "router", "north-fw", "North", 4, site="north", ip="10.71.0.1", vendor="Fortinet", model="FortiGate 60F", fw="7.4.8",
            mgmt_access="internal", mgmt_protocols=["ssh", "https"], routing_protocols=["ospf"], last_patched=ago(20), **good)
    e.asset("br-n-sw", "switch", "north-sw", "North", 3, site="north", ip="10.71.0.2", vendor="Cisco", model="Catalyst 9200L-24P-4G", fw="17.12.4",
            mgmt_access="internal", mgmt_protocols=["ssh"], **good)
    e.windows("br-n-pc", "pc", "North sales PC", "North", 2, "Windows 11 24H2", "11_24h2_now", site="north", ip="10.71.0.101", vendor="Lenovo",
              model="ThinkCentre M70q Gen 4", last_patched=ago(12), **desk)
    e.asset("sales-north", "application", "Branch sales (North)", "North", 4, site="north", sw="LS Central", swv="24.0", authentication="local",
            data_classification="confidential", owner="Sales operations")
    e.asset("br-s-rtr", "router", "south-rtr", "South", 4, site="south", ip="10.72.0.1", vendor="Cisco", model="ISR 1111-8P", fw="17.9.3",
            mgmt_access="internal", mgmt_protocols=["telnet", "http"], snmp_version="v2c", aaa="local", config_backup=False,
            routing_protocols=["ospf"], last_patched=ago(1150))
    e.asset("br-s-sw", "switch", "south-sw", "South", 3, site="south", ip="10.72.0.2", vendor="Cisco", model="Catalyst 2960-X", fw="15.2(5)E",
            mgmt_access="internal", mgmt_protocols=["telnet"], snmp_version="v2c", aaa="local", config_backup=False, last_patched=ago(2500))
    e.asset("br-s-pos", "other", "South POS terminal", "South", 4, site="south", ip="10.72.0.50", os="Windows 10 IoT Enterprise LTSC", osv="2019",
            vendor="HP", model="Engage One", sw="LS Central POS", swv="24.0", owner="Sales operations")
    e.asset("sales-south", "application", "Branch sales (South)", "South", 4, site="south", sw="LS Central POS", swv="24.0", authentication="local",
            data_classification="confidential", owner="Sales operations")
    e.windows("br-s-pc", "pc", "South office PC", "South", 2, "Windows 10 22H2", "10_22h2_feb24", site="south", ip="10.72.0.101", vendor="HP",
              model="ProDesk 400 G7", last_patched=ago(1000), auto_updates=False, disk_encryption=False, endpoint_protection=True, owner="IT team")
    for seg in ("net-hq-servers", "net-hq-users"):
        e.dep(seg, "hq-core-01", "hq-core-02", group="core")
    for fw in ("hq-fw-01", "hq-fw-02"):
        e.net(fw, "net-inet-hq", "net-hq-servers")
    e.net("hq-rtr", "net-mpls", "net-hq-servers")
    e.dep("net-vpn-north", "net-inet-north")
    e.dep("net-vpn-north", "hq-fw-01", "hq-fw-02", group="fw")
    e.net("br-n-rtr", "net-mpls", "net-vpn-north", group="wan")
    e.net("br-n-rtr", "net-north")
    e.net("br-s-rtr", "net-mpls", "net-south")
    e.dep("net-north", "br-n-sw")
    e.dep("net-south", "br-s-sw")
    for a, seg in (("srv-hq-01", "net-hq-servers"), ("srv-hq-02", "net-hq-servers"), ("hq-pc", "net-hq-users"), ("br-n-srv", "net-north"),
                   ("br-n-pc", "net-north"), ("br-s-pos", "net-south"), ("br-s-pc", "net-south")):
        e.net(a, seg)
    e.on("directory", "srv-hq-01", "br-n-srv", group="dcs")
    e.on("internal-dns", "srv-hq-01", "br-n-srv", group="dcs")
    e.on("orders", "srv-hq-02")
    e.on("intranet", "srv-hq-02")
    e.on("sales-north", "br-n-srv")
    e.on("sales-south", "br-s-pos")
    e.dep("orders", "directory", "internal-dns")
    e.dep("intranet", "directory")
    e.dep("sales-north", "orders", "br-n-rtr")
    e.dep("sales-south", "orders", "br-s-rtr")
    e.talks("hq-pc", "orders", "intranet")
    e.comp("hq-pc", "Application", [("Microsoft 365 Apps", "2410"), ("7-Zip", "25.01")], public=False)
    e.comp("br-s-pc", "Application", [("Microsoft 365 Apps", "2308"), ("7-Zip", "24.07")], public=False)
    e.cve("CVE-2023-20198", "firmware", "ISR 1111-8P", "17.9.3", "17.9.4a", 10.0, kev=True, note="Web UI privilege escalation; exploited when the HTTP server is enabled")
    e.cve("CVE-2018-0171", "firmware", "Catalyst 2960-X", "15.2(5)E", "", 9.8, kev=True, note="Smart Install remote code execution; disable Smart Install (no vstack) and upgrade")
    e.cve("CVE-2023-22515", "software", "Confluence Data Center", "8.3.2", "8.3.3", 9.8, kev=True, note="Creates administrator accounts without authentication")
    e.windows_cve("CVE-2024-38063", "Windows Server 2022", CVE_2024_38063, 9.8)
    e.windows_cve("CVE-2025-62215", "Windows Server 2022", CVE_2025_62215, 7.0, kev=True)
    e.windows_cve("CVE-2024-38063", "Windows 10 22H2", CVE_2024_38063, 9.8)
    e.windows_cve("CVE-2025-62215", "Windows 10 22H2", CVE_2025_62215, 7.0, kev=True)
    e.windows_cve("CVE-2024-38063", "Windows 10 IoT Enterprise LTSC 2019", CVE_2024_38063, 9.8)
    e.cve("CVE-2025-0411", "software", "7-Zip", "24.07", "24.09", 7.0, kev=True, note="Mark-of-the-Web bypass")
    return e, {
        "title": "Headquarters and two branches", "name": "Example 7: headquarters and two branches",
        "teaches": "Multiple sites, WAN failover, branch device hygiene",
        "summary": "An HQ with FortiGates and Windows servers, a branch with dual WAN, and a branch on MPLS only.",
        "description": "A retailer with a headquarters and two branches over a carrier MPLS network. North has a FortiGate with an internet VPN as a second path and a local domain controller; South has one Cisco ISR on MPLS and older, poorly managed Cisco equipment. WAN circuits are modeled as network segments.",
        "practice": [
            "Impact: fail net-mpls (the carrier network). North keeps selling over its internet VPN; South stops, because its router has no second path.",
            "Impact: fail srv-hq-01. Active Directory keeps running on the North branch server, so the order system stays up.",
            "Infrastructure: open south-rtr. IOS XE 17.9.3 with the HTTP server on is the version exploited through CVE-2023-20198; it is also managed over telnet with local accounts and no configuration backup. The switch behind it still has Smart Install exposed (CVE-2018-0171).",
            "Exposure: north-srv-01 is on a February 2024 build of Windows Server 2022, so CVE-2024-38063 applies; the HQ servers on the current build are not affected. The internal Confluence 8.3.2 has a known exploited flaw.",
        ]}
