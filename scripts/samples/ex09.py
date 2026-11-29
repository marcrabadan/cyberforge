"""Example 9: a packaging plant laid out by the Purdue model."""
from .common import CVE_2024_38063, Env, ago


def build():
    e = Env(site="plant-1", owner="OT engineering")
    e.asset("ent-fw", "firewall", "it-ot-fw-01 (enterprise side)", "Enterprise", 5, ip="10.90.0.1", vendor="Palo Alto Networks", model="PA-850",
            fw="11.1.4", mgmt_access="internal", mgmt_protocols=["https", "ssh"], snmp_version="v3", aaa="radius", config_backup=True,
            last_patched=ago(40), owner="IT security")
    e.asset("ot-fw", "firewall", "it-ot-fw-02 (plant side)", "OT DMZ", 5, ip="10.91.0.1", vendor="Fortinet", model="FortiGate Rugged 60F",
            fw="7.0.11", mgmt_access="internal", mgmt_protocols=["https", "ssh"], snmp_version="v3", aaa="local", config_backup=True, last_patched=ago(1300))
    for i, name, zone, crit, ip, vlan in (("net-ent", "Enterprise network (level 4)", "Enterprise", 4, "10.90.0.0/16", "100"),
                                          ("net-dmz", "IT/OT DMZ (level 3.5)", "OT DMZ", 5, "10.91.0.0/24", "200"),
                                          ("net-ops", "Operations (level 3)", "Operations", 5, "10.92.0.0/24", "300"),
                                          ("net-control", "Control network (levels 1-2)", "Control", 5, "10.93.0.0/24", "400"),
                                          ("net-safety", "Safety network", "Safety", 5, "10.94.0.0/24", "500")):
        e.asset(i, "network_segment", name, zone, crit, ip=ip, vlan=vlan)
    for n, ip in (("ot-sw-01", "10.92.0.2"), ("ot-sw-02", "10.92.0.3")):
        e.asset(n, "switch", n, "Operations", 5, ip=ip, vendor="Siemens", model="SCALANCE XC216-4C", fw="V4.4", mgmt_access="internal",
                mgmt_protocols=["http", "ssh"], snmp_version="v2c", aaa="local", config_backup=True)
    e.asset("safety-sw", "switch", "safety-sw-01", "Safety", 5, ip="10.94.0.2", vendor="Siemens", model="SCALANCE XC208", fw="V4.4",
            mgmt_access="internal", mgmt_protocols=["ssh"], snmp_version="none", aaa="local", config_backup=True)
    srv = dict(vendor="Dell", model="PowerEdge R450", auto_updates=False, endpoint_protection=True)
    e.windows("dmz-srv", "server", "dmz-srv-01", "OT DMZ", 4, "Windows Server 2019", "2019_now", ip="10.91.0.10", last_patched=ago(40), **srv)
    e.windows("jump-01", "server", "jump-01", "OT DMZ", 5, "Windows Server 2019", "2019_now", ip="10.91.0.20", last_patched=ago(40),
              listening_ports=["3389/tcp"], **srv)
    e.asset("ics-01", "other", "Remote access appliance", "OT DMZ", 5, ip="10.91.0.30", vendor="Ivanti", model="ISA6000", fw="22.4R2.1", owner="IT security")
    e.windows("scada-01", "server", "scada-01", "Operations", 5, "Windows Server 2016", "2016_now", ip="10.92.0.11", last_patched=ago(60), **srv)
    e.windows("scada-02", "server", "scada-02", "Operations", 5, "Windows Server 2016", "2016_feb24", ip="10.92.0.12", last_patched=ago(1000), **srv)
    e.windows("hist-01", "server", "historian-01", "Operations", 4, "Windows Server 2016", "2016_feb24", ip="10.92.0.20", last_patched=ago(1000), **srv)
    legacy = dict(auto_updates=False, disk_encryption=False, endpoint_protection=False)
    e.windows("eng-ws", "pc", "Engineering workstation", "Operations", 5, "Windows 10 22H2", "10_22h2_feb24", ip="10.92.0.50", vendor="Siemens",
              model="SIMATIC Field PG M6", last_patched=ago(1000), **legacy)
    for n, name, ip in (("hmi-01", "Operator HMI line 1", "10.93.0.21"), ("hmi-02", "Operator HMI line 2", "10.93.0.22")):
        e.windows(n, "pc", name, "Control", 5, "Windows 7 SP1", "7_sp1", ip=ip, vendor="Siemens", model="SIMATIC IPC477D", last_patched=ago(3400), **legacy)
    e.asset("plc-1", "ot_device", "PLC line 1", "Control", 5, ip="10.93.0.101", vendor="Siemens", model="S7-1500 CPU 1516-3 PN/DP", fw="V2.8.3",
            mgmt_access="internal", mgmt_protocols=["http", "s7comm"], last_patched=ago(2000))
    e.asset("plc-2", "ot_device", "PLC line 2", "Control", 5, ip="10.93.0.102", vendor="Siemens", model="S7-1500 CPU 1516-3 PN/DP", fw="V3.1",
            mgmt_access="internal", mgmt_protocols=["https"], last_patched=ago(300))
    e.asset("sis", "ot_device", "Safety controller", "Safety", 5, ip="10.94.0.10", vendor="Schneider Electric", model="Triconex Tricon MP 3008",
            fw="10.3", mgmt_access="internal", last_patched=ago(3000))
    e.asset("line-1", "other", "Packaging line 1", "Plant floor", 5, owner="Production")
    e.asset("line-2", "other", "Packaging line 2", "Plant floor", 5, owner="Production")
    e.asset("plant-erp", "application", "Plant ERP (SAP S/4HANA Cloud)", "Enterprise", 4, sw="SAP S/4HANA Cloud", deployment="saas", authentication="sso", owner="IT")
    e.asset("scada", "application", "SCADA (WinCC)", "Operations", 5, sw="SIMATIC WinCC", swv="7.5 SP2", authentication="local", data_classification="confidential")
    e.asset("historian", "database", "Process historian", "Operations", 4, sw="AVEVA Historian", swv="2020 R2", authentication="local")
    e.asset("hist-mirror", "database", "Historian mirror", "OT DMZ", 3, sw="AVEVA Historian", swv="2020 R2", authentication="sso")
    e.asset("remote-access", "service", "Vendor remote access (Ivanti)", "OT DMZ", 5, sw="Ivanti Connect Secure", swv="22.4R2.1", deployment="bare_metal",
            internet_facing=True, listening_ports=["443/tcp"], authentication="local", owner="IT security")
    e.asset("patch-relay", "application", "Patch relay (WSUS)", "OT DMZ", 3, sw="Windows Server Update Services", swv="2019", authentication="sso")
    e.net("ent-fw", "net-ent", "net-dmz")
    e.net("ot-fw", "net-dmz", "net-ops")
    for seg in ("net-ops", "net-control"):
        e.dep(seg, "ot-sw-01", "ot-sw-02", group="ring")
    e.dep("net-safety", "safety-sw")
    for a, seg in (("dmz-srv", "net-dmz"), ("jump-01", "net-dmz"), ("ics-01", "net-dmz"), ("scada-01", "net-ops"), ("scada-02", "net-ops"),
                   ("hist-01", "net-ops"), ("eng-ws", "net-ops"), ("hmi-01", "net-control"), ("hmi-02", "net-control"), ("plc-1", "net-control"),
                   ("plc-2", "net-control"), ("sis", "net-safety")):
        e.net(a, seg)
    e.on("scada", "scada-01", "scada-02", group="pair")
    e.on("historian", "hist-01")
    e.on("hist-mirror", "dmz-srv")
    e.on("patch-relay", "dmz-srv")
    e.on("remote-access", "ics-01")
    e.dep("historian", "scada")
    e.dep("hist-mirror", "historian", "ot-fw")
    e.dep("hmi-01", "scada")
    e.dep("hmi-02", "scada")
    e.dep("line-1", "plc-1", "sis")
    e.dep("line-2", "plc-2", "sis")
    e.talks("line-1", "hmi-01")
    e.talks("line-2", "hmi-02")
    e.talks("eng-ws", "plc-1", "plc-2", "sis")
    e.talks("remote-access", "jump-01")
    e.talks("jump-01", "eng-ws")
    e.talks("plant-erp", "hist-mirror")
    e.comp("remote-access", "Application", [("Ivanti Connect Secure", "22.4R2.1")], public=False)
    e.comp("eng-ws", "Application", [("TIA Portal", "V17"), ("7-Zip", "23.01")], public=False)
    e.comp("hmi-01", "Application", [("SIMATIC WinCC Runtime Advanced", "V15.1")], public=False)
    e.comp("hmi-02", "Application", [("SIMATIC WinCC Runtime Advanced", "V15.1")], public=False)
    e.cve("CVE-2023-46805", "software", "Ivanti Connect Secure", "22.4R2.1", "22.4R2.3", 8.2, kev=True, note="Authentication bypass, chained with CVE-2024-21887")
    e.cve("CVE-2024-21887", "software", "Ivanti Connect Secure", "22.4R2.1", "22.4R2.3", 9.1, kev=True, note="Command injection")
    e.cve("CVE-2023-27997", "firmware", "FortiGate Rugged 60F", "7.0.11", "7.0.12", 9.8, kev=True, note="SSL VPN heap overflow")
    e.cve("CVE-2024-21762", "firmware", "FortiGate Rugged 60F", "7.0.11", "7.0.14", 9.8, kev=True, note="SSL VPN out-of-bounds write")
    e.cve("CVE-2020-15782", "firmware", "S7-1500 CPU 1516-3 PN/DP", "V2.8.3", "V2.9.2", 9.8, note="Memory protection bypass over the S7 protocol")
    e.cve("CVE-2018-7522", "firmware", "Triconex Tricon MP 3008", "10.3", "", 6.7, note="Weakness used by the TRITON safety-system malware; keep the key switch in RUN")
    e.cve("CVE-2017-0144", "os", "Windows 7", "SP1", "", 8.8, kev=True, patch="KB4012212", microsoft=True, note="EternalBlue (SMBv1); Windows 7 is out of support")
    e.windows_cve("CVE-2024-38063", "Windows Server 2016", CVE_2024_38063, 9.8)
    e.windows_cve("CVE-2024-38063", "Windows 10 22H2", CVE_2024_38063, 9.8)
    e.cve("CVE-2025-0411", "software", "7-Zip", "23.01", "24.09", 7.0, kev=True, note="Mark-of-the-Web bypass")
    return e, {
        "title": "Manufacturing plant (OT)", "name": "Example 9: manufacturing plant",
        "teaches": "Purdue zones, PLCs and safety systems, legacy endpoints, remote access risk",
        "summary": "Enterprise, DMZ, operations, control and safety zones down to Siemens PLCs, a Triconex SIS and production lines.",
        "description": "A packaging plant laid out by the Purdue model: enterprise network, an IT/OT DMZ with Ivanti remote access, WSUS and a historian mirror, an operations zone with WinCC SCADA and AVEVA Historian on Windows Server 2016, a control network with Windows 7 HMIs and Siemens S7-1500 PLCs, and a separate safety network with a Triconex controller. Production lines depend on their PLC and the safety controller.",
        "practice": [
            "Impact: fail plc-1. Packaging line 1 stops. Fail scada-01: SCADA continues on scada-02 and the HMIs stay up.",
            "Impact: fail ot-sw-01 and ot-sw-02 together. The operations and control networks go down with every HMI, PLC and line.",
            "Exposure: the internet-facing Ivanti gateway has two known exploited flaws that are chained in real attacks, and it leads to the jump server and on to the engineering workstation that programs the PLCs.",
            "Infrastructure: the HMIs run Windows 7 without the EternalBlue fix (KB4012212); PLC line 1 runs firmware V2.8.3 with a memory protection bypass and serves its web interface over HTTP.",
        ]}
