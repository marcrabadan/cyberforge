"""Example 2: a ten-person accounting office."""
from .common import CVE_2024_38063, CVE_2025_62215, Env, ago


def build():
    e = Env(site="office", owner="Office manager")
    e.asset("isp-rtr", "router", "office-gw", "Perimeter", 5, ip="198.51.100.2", vendor="MikroTik", model="hAP ac2", fw="6.42",
            mgmt_access="internet", mgmt_protocols=["winbox", "http", "ssh"], aaa="local", config_backup=False, last_patched=ago(3100),
            internet_facing=True)
    e.asset("office-sw", "switch", "office-sw", "Office", 4, ip="192.168.1.2", vendor="Ubiquiti", model="USW-24-PoE", fw="6.6.65",
            mgmt_access="internal", mgmt_protocols=["https", "ssh"], snmp_version="v2c", aaa="local", config_backup=True)
    e.asset("wifi-ap", "other", "Wi-Fi access point", "Office", 3, ip="192.168.1.3", vendor="Ubiquiti", model="U6 Lite", fw="6.6.77")
    e.asset("net-office", "network_segment", "Office LAN", "Office", 4, ip="192.168.1.0/24", vlan="1")
    e.asset("net-guest", "network_segment", "Guest Wi-Fi", "Guest", 2, ip="192.168.50.0/24", vlan="50")
    e.asset("nas-01", "storage", "nas-01", "Office", 4, ip="192.168.1.10", vendor="QNAP", model="TS-453D", fw="5.1.4.2596",
            mgmt_access="internal", mgmt_protocols=["http", "https"], config_backup=True, last_patched=ago(420))
    e.asset("printer", "other", "Printer", "Office", 2, ip="192.168.1.20", vendor="HP", model="LaserJet Pro M404dn")
    laptop = dict(vendor="Dell", model="Latitude 5440")
    e.windows("pc-owner", "pc", "Owner laptop", "Office", 3, "Windows 11 24H2", "11_24h2_now", ip="192.168.1.101", last_patched=ago(10),
              auto_updates=True, disk_encryption=True, endpoint_protection=True, **laptop)
    e.windows("pc-accounts", "pc", "Accounts PC", "Office", 4, "Windows 11 23H2", "11_23h2_feb24", ip="192.168.1.102", last_patched=ago(1000),
              auto_updates=False, disk_encryption=False, endpoint_protection=True, vendor="Dell", model="OptiPlex 7010")
    e.windows("pc-reception", "pc", "Reception PC", "Office", 2, "Windows 10 22H2", "10_22h2_feb24", ip="192.168.1.103", last_patched=ago(1000),
              auto_updates=False, disk_encryption=False, endpoint_protection=False, vendor="HP", model="ProDesk 400 G7")
    e.windows("laptop-sales", "pc", "Sales laptop", "Office", 3, "Windows 11 24H2", "11_24h2_now", ip="192.168.1.104", last_patched=ago(10),
              auto_updates=True, disk_encryption=False, endpoint_protection=True, **laptop)
    e.asset("email", "application", "Email and files (Microsoft 365)", "Cloud", 5, sw="Microsoft 365", deployment="saas",
            authentication="local", data_classification="confidential", internet_facing=True)
    e.dep("net-office", "office-sw")
    e.dep("net-guest", "wifi-ap")
    for a in ("isp-rtr", "wifi-ap", "nas-01", "printer", "pc-owner", "pc-accounts", "pc-reception", "laptop-sales"):
        e.net(a, "net-office")
    for a in ("pc-owner", "pc-accounts", "laptop-sales"):
        e.talks(a, "nas-01", "email")
    e.comp("pc-accounts", "Application", [("Adobe Acrobat Reader DC", "22.003.20282"), ("7-Zip", "24.07"), ("Sage 50 Accounts", "29.0")], public=False)
    e.comp("pc-reception", "Application", [("7-Zip", "24.07"), ("Google Chrome", "121.0.6167.140")], public=False)
    e.comp("pc-owner", "Application", [("Microsoft 365 Apps", "2410"), ("7-Zip", "25.01")], public=False)
    e.comp("laptop-sales", "Application", [("Microsoft 365 Apps", "2410")], public=False)
    e.cve("CVE-2018-14847", "firmware", "hAP ac2", "6.42", "6.42.1", 9.1, kev=True, note="Winbox file read and write; RouterOS through 6.42")
    e.windows_cve("CVE-2025-62215", "Windows 11 23H2", CVE_2025_62215, 7.0, kev=True)
    e.windows_cve("CVE-2025-62215", "Windows 10 22H2", CVE_2025_62215, 7.0, kev=True)
    e.windows_cve("CVE-2024-38063", "Windows 10 22H2", CVE_2024_38063, 9.8)
    e.cve("CVE-2023-21608", "software", "Adobe Acrobat Reader DC", "22.003.20282", "22.003.20310", 7.8, kev=True)
    e.cve("CVE-2025-0411", "software", "7-Zip", "24.07", "24.09", 7.0, kev=True, note="Mark-of-the-Web bypass")
    return e, {
        "title": "Small office", "name": "Example 2: small office",
        "teaches": "Network attachment, endpoint hardening, Windows builds and patch levels, installed software",
        "summary": "A MikroTik router, a UniFi switch and Wi-Fi, a QNAP NAS, four Windows PCs and Microsoft 365.",
        "description": "A ten-person accounting office: a MikroTik router from the ISP, a UniFi switch and access point with a guest network, a QNAP NAS, a printer, four Windows PCs with their installed software, and Microsoft 365. It shows network attachment, endpoint hardening and how OS builds decide which Windows advisories apply.",
        "practice": [
            "Exposure: the office router ranks first. RouterOS 6.42 has a known exploited Winbox flaw (CVE-2018-14847), and its management is reachable from the internet over Winbox and HTTP.",
            "Impact: fail office-sw. The router, every PC, the NAS, the printer and Wi-Fi go down, because one switch carries the whole office.",
            "Infrastructure: the reception PC runs Windows 10 22H2, out of support since October 2025, without encryption or endpoint protection. The accounts PC is stuck on a February 2024 build of Windows 11 23H2, so CVE-2025-62215 applies; the laptops on current 24H2 builds are not affected.",
        ]}
