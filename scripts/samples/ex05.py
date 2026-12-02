"""Example 5: a virtualized company server room."""
from .common import CVE_2024_38063, CVE_2025_62215, Env, ago


def build():
    e = Env(site="hq", owner="IT team")
    sw = dict(vendor="HPE Aruba Networking", model="CX 6300M", fw="10.13", mgmt_access="out_of_band", mgmt_protocols=["ssh", "https"],
              snmp_version="v3", aaa="radius", config_backup=True)
    e.asset("fw-01", "firewall", "fw-01", "Perimeter", 5, ip="10.50.0.1", vendor="Fortinet", model="FortiGate 80F", fw="7.4.8", mgmt_access="internal",
            mgmt_protocols=["https", "ssh"], snmp_version="v3", aaa="radius", config_backup=True, last_patched=ago(30), internet_facing=True)
    e.asset("sw-01", "switch", "core-sw-01", "Core", 5, ip="10.50.99.2", **sw)
    e.asset("sw-02", "switch", "core-sw-02", "Core", 5, ip="10.50.99.3", **sw)
    for i, name, zone, crit, ip, vlan in (("net-servers", "Server VLAN 10", "Servers", 5, "10.50.10.0/24", "10"), ("net-users", "User VLAN 20", "Office", 4, "10.50.20.0/24", "20"),
                                          ("net-storage", "Storage VLAN 30", "Storage", 5, "10.50.30.0/24", "30"), ("net-mgmt", "Management VLAN 99", "Management", 4, "10.50.99.0/24", "99")):
        e.asset(i, "network_segment", name, zone, crit, ip=ip, vlan=vlan)
    e.asset("san-01", "storage", "san-01", "Storage", 5, ip="10.50.30.10", vendor="NetApp", model="AFF A250", fw="9.14.1", mgmt_access="internal",
            mgmt_protocols=["https", "ssh"], snmp_version="v2c", config_backup=True, last_patched=ago(210))
    hv = dict(os="VMware ESXi", vendor="Dell", auto_updates=False, endpoint_protection=True)
    e.asset("hv-01", "hypervisor", "hv-01", "Servers", 5, ip="10.50.10.21", osv="8.0 Update 3", os_build="24022510", model="PowerEdge R750", last_patched=ago(800), **hv)
    e.asset("hv-02", "hypervisor", "hv-02", "Servers", 5, ip="10.50.10.22", osv="8.0 Update 3", os_build="24022510", model="PowerEdge R750", last_patched=ago(800), **hv)
    e.asset("hv-03", "hypervisor", "hv-03", "Servers", 5, ip="10.50.10.23", osv="7.0 Update 3q", os_build="23794027", model="PowerEdge R740", last_patched=ago(900), **hv)
    win = dict(auto_updates=True, endpoint_protection=True)
    e.windows("vm-dc-01", "virtual_machine", "dc-01", "Servers", 5, "Windows Server 2019", "2019_now", ip="10.50.10.31", last_patched=ago(15), **win)
    e.windows("vm-dc-02", "virtual_machine", "dc-02", "Servers", 5, "Windows Server 2019", "2019_feb24", ip="10.50.10.32", last_patched=ago(1000), **win)
    e.windows("vm-files", "virtual_machine", "files-01", "Servers", 4, "Windows Server 2022", "2022_now", ip="10.50.10.40", last_patched=ago(15), **win)
    e.windows("vm-erp", "virtual_machine", "erp-app-01", "Servers", 5, "Windows Server 2022", "2022_now", ip="10.50.10.50", last_patched=ago(15), **win)
    e.windows("vm-erpdb", "virtual_machine", "erp-db-01", "Servers", 5, "Windows Server 2022", "2022_now", ip="10.50.10.51", last_patched=ago(15), **win)
    e.asset("vm-mgr", "virtual_machine", "vcsa-01", "Management", 3, ip="10.50.99.60", os="VMware Photon OS", osv="4.0", last_patched=ago(700),
            auto_updates=False, endpoint_protection=False)
    e.windows("backup-01", "server", "backup-01", "Storage", 4, "Windows Server 2019", "2019_may24", ip="10.50.30.20", vendor="Dell", model="PowerEdge R550",
              last_patched=ago(900), auto_updates=False, endpoint_protection=False)
    e.asset("directory", "identity", "Active Directory", "Servers", 5, sw="Active Directory Domain Services", swv="2019", authentication="mfa",
            data_classification="restricted")
    e.asset("internal-dns", "dns", "Internal DNS", "Servers", 5, sw="Windows Server DNS", swv="2019")
    e.asset("file-shares", "application", "File shares", "Servers", 4, sw="Windows File Server (SMB)", swv="2022", authentication="sso",
            data_classification="confidential")
    e.asset("erp", "application", "ERP (Business Central)", "Servers", 5, sw="Microsoft Dynamics 365 Business Central", swv="24.0", language="other",
            authentication="sso", data_classification="restricted", owner="Finance")
    e.asset("erp-db", "database", "ERP database (SQL Server)", "Servers", 5, sw="Microsoft SQL Server", swv="2022", authentication="sso",
            data_classification="restricted", owner="Finance")
    e.asset("virt-manager", "application", "vCenter Server", "Management", 3, sw="VMware vCenter Server", swv="8.0 Update 1c", authentication="sso")
    e.asset("backup", "application", "Backup (Veeam)", "Storage", 5, sw="Veeam Backup & Replication", swv="12.1.2.172", authentication="local")
    for i, name, ip in (("pc-finance", "Finance PC", "10.50.20.101"), ("pc-it", "IT admin PC", "10.50.20.102")):
        e.windows(i, "pc", name, "Office", 3 if i == "pc-finance" else 4, "Windows 11 24H2", "11_24h2_now", ip=ip, vendor="Lenovo", model="ThinkCentre M70q Gen 4",
                  last_patched=ago(12), auto_updates=True, disk_encryption=True, endpoint_protection=True)
    for seg in ("net-servers", "net-users", "net-storage", "net-mgmt"):
        e.dep(seg, "sw-01", "sw-02", group="core")
    e.net("fw-01", "net-servers")
    e.net("san-01", "net-storage")
    for h in ("hv-01", "hv-02", "hv-03"):
        e.net(h, "net-servers", "net-storage")
        e.dep(h, "san-01")
    for vm in ("vm-dc-01", "vm-dc-02", "vm-files", "vm-erp", "vm-erpdb", "vm-mgr"):
        e.on(vm, "hv-01", "hv-02", "hv-03", group="cluster")
        e.net(vm, "net-mgmt" if vm == "vm-mgr" else "net-servers")
    e.on("directory", "vm-dc-01", "vm-dc-02", group="dcs")
    e.on("internal-dns", "vm-dc-01", "vm-dc-02", group="dcs")
    for app, vm in (("file-shares", "vm-files"), ("erp", "vm-erp"), ("erp-db", "vm-erpdb"), ("virt-manager", "vm-mgr"), ("backup", "backup-01")):
        e.on(app, vm)
    e.net("backup-01", "net-storage")
    e.dep("erp", "erp-db", "directory", "internal-dns")
    e.dep("file-shares", "directory")
    for pc in ("pc-finance", "pc-it"):
        e.net(pc, "net-users")
        e.talks(pc, "erp", "file-shares")
    e.talks("backup", "san-01", "erp-db")
    e.talks("virt-manager", "hv-01", "hv-02", "hv-03")
    e.comp("pc-finance", "Application", [("Microsoft 365 Apps", "2410")], public=False)
    e.cve("CVE-2025-22224", "os", "VMware ESXi", "8.0 Update 3", "8.0 Update 3d", 8.2, kev=True, note="VMCI escape from a virtual machine to the host")
    e.cve("CVE-2025-22224", "os", "VMware ESXi", "7.0 Update 3q", "7.0 Update 3s", 8.2, kev=True, note="VMCI escape from a virtual machine to the host")
    e.cve("CVE-2024-37085", "os", "VMware ESXi", "7.0 Update 3q", "", 7.2, kev=True, note="Active Directory group bypass; no fix for 7.0, apply the vendor workaround")
    e.cve("CVE-2023-34048", "software", "VMware vCenter Server", "8.0 Update 1c", "8.0 Update 1d", 9.8, kev=True)
    e.cve("CVE-2024-40711", "software", "Veeam Backup & Replication", "12.1.2.172", "12.2.0.334", 9.8, kev=True, note="Used by ransomware groups")
    e.windows_cve("CVE-2024-38063", "Windows Server 2019", CVE_2024_38063, 9.8)
    e.windows_cve("CVE-2025-62215", "Windows Server 2019", CVE_2025_62215, 7.0, kev=True)
    return e, {
        "title": "Virtualized server room", "name": "Example 5: virtualized server room",
        "teaches": "Hypervisor clusters, shared storage as a common cause, configuration drift, backup as a target",
        "summary": "Three ESXi hosts on one NetApp SAN, Active Directory, ERP, files, vCenter and Veeam.",
        "description": "A company server room: two Aruba core switches, three VMware ESXi hosts sharing one NetApp SAN, Windows Server virtual machines for Active Directory, files, Business Central and SQL Server, vCenter, and a physical Veeam backup server. Virtual machines run on the cluster as a redundancy group.",
        "practice": [
            "Impact: fail hv-01. The virtual machines move to the other hosts and run on reduced redundancy. Then fail san-01: every virtual machine and service goes down.",
            "Architecture review: san-01 is a shared prerequisite of both domain controllers, so the directory pair does not protect against it.",
            "Exposure: dc-02 is on a February 2024 build of Windows Server 2019, so CVE-2024-38063 and CVE-2025-62215 apply; dc-01 on the current build is not affected. hv-03 still runs ESXi 7.0, which is out of support and has a known exploited flaw with no fix.",
            "Exposure: Veeam 12.1.2.172 has a known exploited remote code execution flaw (CVE-2024-40711) used by ransomware groups. Backups are what you restore from after ransomware, so patch it first.",
        ]}
