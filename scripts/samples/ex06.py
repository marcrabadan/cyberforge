"""Example 6: an online order platform with edge BGP, virtualization and Kubernetes."""
from .common import CVE_2024_38063, CVE_2025_62215, IMAGE, Env, ago

REG = "registry.orderly.example/shop/"
LINKS = """
edge-fw,edge-rtr,depends_on,
edge-rtr,net-dmz,attached_to,
net-dmz,core-sw-01,depends_on,core
net-dmz,core-sw-02,depends_on,core
net-app,core-sw-01,depends_on,core
net-app,core-sw-02,depends_on,core
net-data,core-sw-01,depends_on,core
net-data,core-sw-02,depends_on,core
net-office,core-sw-01,depends_on,core
net-office,core-sw-02,depends_on,core
esx-01,core-sw-01,depends_on,uplink
esx-01,core-sw-02,depends_on,uplink
esx-02,core-sw-01,depends_on,uplink
esx-02,core-sw-02,depends_on,uplink
edge-fw,net-dmz,attached_to,
lb-01,net-dmz,attached_to,
lb-01,edge-fw,depends_on,
lb-01,storefront,depends_on,
k8s-node-1,esx-01,runs_on,
k8s-node-2,esx-02,runs_on,
k8s-node-3,esx-01,runs_on,
k8s-node-1,net-app,attached_to,
k8s-node-2,net-app,attached_to,
k8s-node-3,net-app,attached_to,
k8s-prod,k8s-node-1,runs_on,nodes
k8s-prod,k8s-node-2,runs_on,nodes
k8s-prod,k8s-node-3,runs_on,nodes
vm-db-01,esx-02,runs_on,
vm-db-01,net-data,attached_to,
backup-01,net-data,attached_to,
orders-db,vm-db-01,runs_on,
cache,k8s-prod,runs_on,
mq,k8s-prod,runs_on,
sso,k8s-prod,runs_on,
storefront,k8s-prod,runs_on,
orders-api,k8s-prod,runs_on,
payments-api,k8s-prod,runs_on,
dns-01,esx-01,runs_on,
dns-02,esx-02,runs_on,
dns-01,net-app,attached_to,
dns-02,net-app,attached_to,
sso,dns-01,depends_on,dns
sso,dns-02,depends_on,dns
payments-api,dns-01,depends_on,dns
payments-api,dns-02,depends_on,dns
storefront,orders-api,depends_on,
storefront,sso,depends_on,
orders-api,orders-db,depends_on,
orders-api,cache,depends_on,
orders-api,mq,depends_on,
orders-api,sso,depends_on,
orders-api,payments-api,depends_on,
siem,esx-01,runs_on,
siem,edge-fw,connects_to,
siem,orders-api,connects_to,
backup-01,orders-db,connects_to,
ops-laptop,net-office,attached_to,
"""


def build():
    e = Env(site="dc-1", owner="Platform team")
    net = dict(owner="Network team", config_backup=True)
    e.asset("edge-fw", "firewall", "edge-fw-01", "Perimeter", 5, ip="198.51.100.1", vendor="Palo Alto Networks", model="PA-3220", fw="10.2.7-h3",
            mgmt_access="internet", mgmt_protocols=["https", "ssh"], snmp_version="v3", aaa="tacacs", internet_facing=True, last_patched=ago(990), **net)
    e.asset("edge-rtr", "router", "edge-rtr-01", "Perimeter", 5, ip="203.0.113.2", vendor="Cisco", model="ASR 1001-X", fw="17.12.4",
            mgmt_access="out_of_band", mgmt_protocols=["ssh", "https"], snmp_version="v3", aaa="tacacs", routing_protocols=["bgp"], bgp_asn=64500,
            last_patched=ago(25), bgp_peers=[
                {"neighbor": "192.0.2.1", "remote_asn": 64496, "description": "Transit A", "auth": "tcp-ao", "max_prefix": 1200000, "rpki_rov": True, "inbound_filter": True},
                {"neighbor": "198.51.100.9", "remote_asn": 64497, "description": "Transit B", "auth": "none", "max_prefix": None, "rpki_rov": False, "inbound_filter": False}], **net)
    for n, ip in (("core-sw-01", "10.0.0.2"), ("core-sw-02", "10.0.0.3")):
        e.asset(n, "switch", n, "Core", 5, ip=ip, vendor="Arista", model="7050SX3-48YC8", fw="4.30.4M", mgmt_access="out_of_band",
                snmp_version="v2c", aaa="radius", last_patched=ago(20), **net)
    e.asset("lb-01", "load_balancer", "lb-01", "DMZ", 4, ip="10.0.10.5", vendor="F5", model="BIG-IP i5800", fw="17.1.0", mgmt_access="internal",
            snmp_version="v3", aaa="radius", internet_facing=True, listening_ports=["443/tcp", "80/tcp"], last_patched=ago(1120), **net)
    for i, name, zone, crit, ip, vlan in (("net-dmz", "DMZ VLAN 10", "DMZ", 4, "10.0.10.0/24", "10"), ("net-app", "Application VLAN 20", "Application", 5, "10.0.20.0/24", "20"),
                                          ("net-data", "Data VLAN 30", "Data", 5, "10.0.30.0/24", "30"), ("net-office", "Office VLAN 40", "Office", 3, "10.0.40.0/24", "40")):
        e.asset(i, "network_segment", name, zone, crit, ip=ip, vlan=vlan, owner="Network team")
    for n, ip in (("esx-01", "10.0.0.11"), ("esx-02", "10.0.0.12")):
        e.asset(n, "hypervisor", n, "Infrastructure", 5, ip=ip, os="VMware ESXi", osv="8.0 Update 2", os_build="22380479", vendor="Dell",
                model="PowerEdge R760", auto_updates=False, endpoint_protection=True, last_patched=ago(1000))
    for n in (1, 2, 3):
        e.asset("k8s-node-%d" % n, "kubernetes_node", "k8s-node-%d" % n, "Application", 4, ip="10.0.20.2%d" % n, os="Ubuntu", osv="22.04",
                auto_updates=True, endpoint_protection=True, last_patched=ago(9))
    e.asset("k8s-prod", "kubernetes_cluster", "k8s-prod", "Application", 5, ip="10.0.20.20", sw="Kubernetes", swv="1.30", authentication="sso",
            internet_facing=False, last_patched=ago(30))
    e.asset("vm-db-01", "virtual_machine", "vm-db-01", "Data", 5, ip="10.0.30.11", os="Ubuntu", osv="22.04", auto_updates=True, endpoint_protection=True,
            last_patched=ago(12), listening_ports=["5432/tcp", "22/tcp"])
    e.windows("backup-01", "server", "backup-01", "Data", 4, "Windows Server 2019", "2019_may24", ip="10.0.30.50", vendor="Dell", model="PowerEdge R550",
              auto_updates=False, endpoint_protection=False, last_patched=ago(900))
    e.asset("orders-db", "database", "orders-db", "Data", 5, ip="10.0.30.11", sw="PostgreSQL", swv="16.1", deployment="virtual_machine",
            authentication="local", data_classification="restricted", listening_ports=["5432/tcp"], last_patched=ago(12), owner="Orders team")
    k8s = dict(deployment="kubernetes", owner="Orders team")
    e.asset("cache", "cache", "orders-cache", "Application", 4, sw="Redis", swv="7.2.3", container_image=IMAGE["redis"][0], image_digest=IMAGE["redis"][1],
            base_os="debian 12", authentication="local", data_classification="internal", listening_ports=["6379/tcp"], **k8s)
    e.asset("mq", "message_queue", "orders-queue", "Application", 4, sw="RabbitMQ", swv="3.12.10", container_image=IMAGE["rabbitmq"][0],
            base_os="ubuntu 22.04", authentication="local", data_classification="internal", listening_ports=["5672/tcp"], **k8s)
    e.asset("sso", "identity", "sso", "Identity", 5, sw="Keycloak", swv="24.0.1", container_image="quay.io/keycloak/keycloak:24.0.1", base_os="ubi9-micro",
            authentication="mfa", data_classification="restricted", internet_facing=True, listening_ports=["8443/tcp"], **{**k8s, "owner": "Identity team"})
    for n, ip in (("dns-01", "10.0.20.53"), ("dns-02", "10.0.20.54")):
        e.asset(n, "dns", n, "Infrastructure", 4, ip=ip, sw="BIND", swv="9.18.19", deployment="virtual_machine", authentication="none",
                data_classification="internal", listening_ports=["53/udp", "53/tcp"], last_patched=ago(35), owner="Network team")
    e.asset("storefront", "application", "storefront", "Application", 4, container_image=REG + "storefront:1.27.0",
            image_digest="sha256:4c9e2b7d1f0a8e6c3b5d9f2a7e1c4b8d6f0a3e5c9b2d7f1a4e8c6b0d3f5a9e2c", base_os="debian 12", language="javascript",
            language_version="20.11", framework="Express 4.18", authentication="sso", data_classification="internal", listening_ports=["8080/tcp"], **{**k8s, "owner": "Web team"})
    e.asset("orders-api", "service", "orders-api", "Application", 5, container_image=REG + "orders-api:latest", base_os="alpine 3.20", language="python",
            language_version="3.12", framework="FastAPI 0.110", authentication="mtls", data_classification="confidential", listening_ports=["8000/tcp"], **k8s)
    e.asset("payments-api", "service", "payments-api", "Application", 5, container_image=REG + "payments-api:3.4.1",
            image_digest="sha256:9d1f4a7c2e8b5d0f3a6c9e1b4d7f0a2c5e8b1d4f7a0c3e6b9d2f5a8c1e4b7d0a", base_os="debian 12", language="dotnet",
            language_version="8.0", framework="ASP.NET Core 8", authentication="mtls", data_classification="restricted", listening_ports=["8443/tcp"], **{**k8s, "owner": "Payments team"})
    e.asset("siem", "application", "siem", "Security", 3, sw="Splunk Enterprise", swv="9.1.2", deployment="virtual_machine", authentication="sso",
            data_classification="confidential", listening_ports=["514/udp", "443/tcp"], last_patched=ago(18), owner="Security team")
    e.windows("ops-laptop", "pc", "ops-laptop-07", "Office", 2, "Windows 11 24H2", "11_24h2_now", ip="10.0.40.77", vendor="Lenovo", model="ThinkPad T14 Gen 4",
              auto_updates=True, disk_encryption=False, endpoint_protection=True, last_patched=ago(12), owner="IT operations")
    # Relationship order is kept stable: the console pages tables by row.
    for row in LINKS.strip().splitlines():
        s, t, kind, group = row.split(",")
        e.rel(kind, s, [t], group)
    e.comp("storefront", "npm", [("express", "4.18.2"), ("lodash", "4.17.20"), ("axios", "1.6.0")])
    e.comp("storefront", "Debian:12", [("openssl", "3.0.11-1~deb12u2")])
    e.comp("orders-api", "PyPI", [("requests", "2.31.0"), ("urllib3", "2.0.7"), ("jinja2", "3.1.2")])
    e.comp("orders-api", "Alpine:v3.20", [("openssl", "3.3.2-r0")])
    e.comp("payments-api", "NuGet", [("Newtonsoft.Json", "13.0.1"), ("System.Text.Json", "8.0.0")])
    e.comp("cache", "Debian:12", [("zlib", "1:1.2.13.dfsg-1")])
    e.comp("ops-laptop", "Application", [("Google Chrome", "131.0.6778.86"), ("Microsoft 365 Apps", "2410"), ("7-Zip", "24.07")], public=False)
    e.comp("backup-01", "Application", [("7-Zip", "23.01")], public=False)
    e.cve("CVE-2024-3400", "firmware", "PA-3220", "10.2.7-h3", "10.2.7-h8", 10.0, kev=True, note="GlobalProtect command injection")
    e.cve("CVE-2023-46747", "firmware", "BIG-IP i5800", "17.1.0", "17.1.0.3 with engineering hotfix", 9.8, kev=True, note="Configuration utility authentication bypass")
    e.cve("CVE-2024-37085", "os", "VMware ESXi", "8.0 Update 2", "8.0 Update 3", 7.2, kev=True, note="Active Directory group bypass")
    e.cve("CVE-2025-22224", "os", "VMware ESXi", "8.0 Update 2", "8.0 Update 2d", 8.2, kev=True, note="VMCI escape from a virtual machine to the host")
    e.cve("CVE-2024-0985", "software", "PostgreSQL", "16.1", "16.2", 8.0)
    e.cve("CVE-2023-41056", "software", "Redis", "7.2.3", "7.2.4", 8.1)
    e.cve("CVE-2023-50387", "software", "BIND", "9.18.19", "9.18.24", 7.5, note="KeyTrap DNSSEC validation denial of service")
    e.cve("CVE-2021-23337", "software", "lodash", "4.17.20", "4.17.21", 7.2)
    e.cve("CVE-2024-22195", "software", "jinja2", "3.1.2", "3.1.3", 6.1)
    e.cve("CVE-2024-30105", "software", "System.Text.Json", "8.0.0", "8.0.4", 7.5)
    e.windows_cve("CVE-2024-38063", "Windows Server 2019", CVE_2024_38063, 9.8)
    e.windows_cve("CVE-2025-62215", "Windows Server 2019", CVE_2025_62215, 7.0, kev=True)
    e.cve("CVE-2025-0411", "software", "7-Zip", "24.07", "24.09", 7.0, kev=True, note="Mark-of-the-Web bypass")
    e.cve("CVE-2025-0411", "software", "7-Zip", "23.01", "24.09", 7.0, kev=True, note="Mark-of-the-Web bypass")
    return e, {
        "title": "Online order platform", "name": "Example 6: online order platform",
        "teaches": "Edge BGP, virtualization, Kubernetes, SBOMs and the patch queue in one model",
        "summary": "Palo Alto and Cisco at the edge, Arista core, ESXi, Kubernetes, PostgreSQL, Redis, RabbitMQ and Keycloak.",
        "description": "An online order platform: a Palo Alto firewall and a Cisco edge router with two BGP transits, an Arista switch pair with VLANs, an F5 load balancer, two ESXi hosts, a three-node Kubernetes cluster running the shop services, a PostgreSQL VM, BIND resolvers, Splunk and an operations laptop.",
        "practice": [
            "Impact: fail k8s-node-1. Workloads keep running on the remaining nodes. Then fail dns-01 and dns-02 together to exhaust the dns group.",
            "Infrastructure: open edge-rtr-01. Of its two BGP peers, Transit B has no filter, authentication, prefix limit or RPKI validation.",
            "Exposure: the internet-facing Palo Alto firewall has a known exploited GlobalProtect flaw (CVE-2024-3400) and its management is reachable from the internet. The patch queue ranks every candidate by modeled impact; rehearse an incident on the first one.",
            "Infrastructure: import examples/sbom/storefront.cdx.json onto storefront to replace its software list from an SBOM.",
        ]}
