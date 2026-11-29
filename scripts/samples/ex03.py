"""Example 3: a three-tier online shop."""
from .common import Env, ago


def build():
    e = Env(site="dc-1", owner="Shop team")
    mgmt = dict(mgmt_access="out_of_band", mgmt_protocols=["ssh", "https"], snmp_version="v3", aaa="radius", config_backup=True, owner="Network team")
    e.asset("edge-fw", "firewall", "edge-fw", "Perimeter", 5, ip="198.51.100.1", vendor="Fortinet", model="FortiGate 100F", fw="7.2.4",
            last_patched=ago(1100), internet_facing=True, **mgmt)
    e.asset("core-sw", "switch", "core-sw", "Core", 5, ip="10.30.0.2", vendor="Cisco", model="Catalyst 9300-48P", fw="17.12.4", **mgmt)
    for i, name, zone, crit, ip, vlan in (("net-dmz", "DMZ VLAN 10", "DMZ", 4, "10.30.10.0/24", "10"), ("net-app", "Application VLAN 20", "Application", 5, "10.30.20.0/24", "20"),
                                          ("net-data", "Data VLAN 30", "Data", 5, "10.30.30.0/24", "30")):
        e.asset(i, "network_segment", name, zone, crit, ip=ip, vlan=vlan, owner="Network team")
    for n, ip in (("lb-01", "10.30.10.5"), ("lb-02", "10.30.10.6")):
        e.asset(n, "load_balancer", n, "DMZ", 5, ip=ip, vendor="Citrix", model="NetScaler MPX 8905", fw="13.1-49.13", internet_facing=True,
                listening_ports=["443/tcp", "80/tcp"], last_patched=ago(1150), **mgmt)
    rhel = dict(os="Red Hat Enterprise Linux", vendor="Dell", model="PowerEdge R650", auto_updates=True, endpoint_protection=True, owner="Platform team")
    for n, zone, ip, port, osv, days in (("web-01", "DMZ", "10.30.10.11", "8080/tcp", "9.6", 14), ("web-02", "DMZ", "10.30.10.12", "8080/tcp", "9.6", 14),
                                         ("app-01", "Application", "10.30.20.11", "8443/tcp", "9.6", 14), ("app-02", "Application", "10.30.20.12", "8443/tcp", "9.6", 14),
                                         ("db-01", "Data", "10.30.30.11", "5432/tcp", "9.4", 60), ("db-02", "Data", "10.30.30.12", "5432/tcp", "9.4", 60)):
        e.asset(n, "server", n, zone, 5 if n.startswith("db") else 4, ip=ip, osv=osv, last_patched=ago(days), listening_ports=[port, "22/tcp"], **rhel)
    e.asset("backup-01", "server", "backup-01", "Data", 3, ip="10.30.30.50", os="Ubuntu", osv="18.04", vendor="Dell", model="PowerEdge R440",
            last_patched=ago(900), auto_updates=False, endpoint_protection=True, owner="Platform team")
    e.asset("shop-web", "application", "Shop website", "Application", 5, deployment="bare_metal", language="javascript", language_version="20.11",
            framework="Next.js 14.1", internet_facing=True, listening_ports=["8080/tcp"], authentication="local", data_classification="public")
    e.asset("shop-api", "service", "Shop API", "Application", 5, sw="Apache Tomcat", swv="9.0.54", deployment="bare_metal", language="java",
            language_version="11", framework="Spring Boot 2.5.6", listening_ports=["8443/tcp"], authentication="mtls", data_classification="confidential")
    e.asset("shop-db", "database", "Shop database", "Data", 5, sw="PostgreSQL", swv="15.3", listening_ports=["5432/tcp"], authentication="local",
            data_classification="restricted")
    e.asset("public-dns", "dns", "Public DNS (Cloudflare)", "Internet", 4, sw="Cloudflare DNS", deployment="saas", authentication="mfa")
    for seg in ("net-dmz", "net-app", "net-data"):
        e.dep(seg, "core-sw")
    for a, seg in (("edge-fw", "net-dmz"), ("lb-01", "net-dmz"), ("lb-02", "net-dmz"), ("web-01", "net-dmz"), ("web-02", "net-dmz"),
                   ("app-01", "net-app"), ("app-02", "net-app"), ("db-01", "net-data"), ("db-02", "net-data"), ("backup-01", "net-data")):
        e.net(a, seg)
    e.dep("lb-01", "edge-fw")
    e.dep("lb-02", "edge-fw")
    e.on("shop-web", "web-01", "web-02", group="web")
    e.on("shop-api", "app-01", "app-02", group="app")
    e.on("shop-db", "db-01", "db-02", group="cluster")
    e.dep("shop-web", "lb-01", "lb-02", group="lb")
    e.dep("shop-web", "shop-api", "public-dns")
    e.dep("shop-api", "shop-db")
    e.talks("backup-01", "shop-db")
    e.comp("shop-web", "npm", [("next", "14.1.0"), ("react", "18.2.0"), ("react-dom", "18.2.0")])
    e.comp("shop-api", "Maven", [("org.springframework:spring-webmvc", "5.3.12"), ("org.apache.logging.log4j:log4j-core", "2.14.1"),
                                 ("com.fasterxml.jackson.core:jackson-databind", "2.12.5")])
    e.comp("shop-api", "Maven", [("com.harbourshop:shop-commons", "1.8.0")], public=False)
    e.cve("CVE-2024-21762", "firmware", "FortiGate 100F", "7.2.4", "7.2.7", 9.8, kev=True, note="SSL VPN out-of-bounds write")
    e.cve("CVE-2023-27997", "firmware", "FortiGate 100F", "7.2.4", "7.2.5", 9.8, kev=True, note="SSL VPN heap overflow")
    e.cve("CVE-2023-4966", "firmware", "NetScaler MPX 8905", "13.1-49.13", "13.1-49.15", 7.5, kev=True, note="Citrix Bleed; applies when configured as a gateway or AAA server")
    e.cve("CVE-2021-44228", "software", "org.apache.logging.log4j:log4j-core", "2.14.1", "2.17.1", 10.0, kev=True, note="Log4Shell")
    e.cve("CVE-2022-22965", "software", "org.springframework:spring-webmvc", "5.3.12", "5.3.18", 9.8, kev=True, note="Spring4Shell; needs JDK 9+ and a WAR deployment on Tomcat")
    e.cve("CVE-2025-29927", "software", "next", "14.1.0", "14.2.25", 9.1, note="Middleware authorization bypass")
    e.cve("CVE-2023-39417", "software", "PostgreSQL", "15.3", "15.4", 8.8)
    e.internal("SHOP-SA-2026-004", "com.harbourshop:shop-commons", "1.8.0", "1.8.2", 7.5, "Session tokens are logged in clear text.")
    return e, {
        "title": "Three-tier web shop", "name": "Example 3: three-tier web shop",
        "teaches": "Redundancy groups, shared prerequisites, vulnerable libraries inside an application",
        "summary": "A FortiGate, NetScaler pair and web, API and PostgreSQL pairs behind one firewall and one switch.",
        "description": "A classic three-tier shop: a FortiGate firewall, a NetScaler load balancer pair, two Next.js web servers, two Spring Boot API servers on Tomcat and a PostgreSQL cluster on RHEL, each pair recorded as a redundancy group. Everything is doubled except the firewall and the core switch, and the API still ships Log4j 2.14.1.",
        "practice": [
            "Impact: fail web-01. The shop keeps running on reduced redundancy. Then fail web-01 and web-02 together.",
            "Impact: fail core-sw. Every tier goes down at once, despite all the pairs.",
            "Architecture review: core-sw and edge-fw are shared prerequisites that the server pairs cannot cover.",
            "Exposure: the internet-facing FortiGate has two known exploited SSL VPN flaws, and the API ships Log4Shell and Spring4Shell. The internal shop-commons library matches an internal advisory without any lookup leaving the instance.",
        ]}
