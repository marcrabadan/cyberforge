"""Example 10: a software-as-a-service platform in two AWS regions."""
from .common import Env, ago

ECR = "123456789012.dkr.ecr.eu-west-1.amazonaws.com/saas/"


def build():
    e = Env(owner="Platform team")
    e.asset("dns-global", "dns", "Global DNS (Route 53)", "Global", 5, sw="Amazon Route 53", deployment="saas", authentication="mfa")
    e.asset("edge-cdn", "application", "CDN and WAF (CloudFront)", "Global", 5, sw="Amazon CloudFront with AWS WAF", deployment="saas", internet_facing=True,
            listening_ports=["443/tcp"], authentication="mfa")
    e.asset("idp", "identity", "Identity provider (Okta)", "Global", 5, sw="Okta Workforce Identity", deployment="saas", authentication="mfa",
            data_classification="restricted", owner="Security team")
    e.asset("secrets", "service", "Secrets Manager", "Global", 5, sw="AWS Secrets Manager", deployment="saas", authentication="mtls",
            data_classification="restricted", owner="Security team")
    e.asset("registry", "application", "Container registry (ECR)", "Global", 4, sw="Amazon ECR", deployment="saas", authentication="sso")
    e.asset("ci", "application", "CI/CD (GitHub Actions)", "Global", 3, sw="GitHub Actions", deployment="saas", authentication="sso")
    e.asset("siem", "application", "SIEM (Splunk Cloud)", "Global", 3, sw="Splunk Cloud Platform", deployment="saas", authentication="sso", owner="Security team")
    for r, region, env, base, role in (("eu1", "eu-west-1", "production", "10.100", "primary"), ("eu2", "eu-central-1", "dr", "10.200", "replica")):
        e.asset("net-%s-public" % r, "network_segment", region + " public subnets", region, 4, env=env, site=region, ip=base + ".0.0/24")
        e.asset("net-%s-private" % r, "network_segment", region + " private subnets", region, 5, env=env, site=region, ip=base + ".16.0/20")
        e.asset(r + "-lb", "load_balancer", region + " load balancer", region, 5, env=env, site=region, vendor="AWS", model="Application Load Balancer",
                mgmt_access="internal", mgmt_protocols=["https"], config_backup=True, internet_facing=True, listening_ports=["443/tcp"])
        e.asset(r + "-k8s", "kubernetes_cluster", region + " cluster", region, 5, env=env, site=region, sw="Amazon EKS", swv="1.31", authentication="sso",
                last_patched=ago(60))
        for n in (1, 2, 3):
            e.asset("%s-node-%d" % (r, n), "kubernetes_node", "%s-node-%d" % (region, n), region, 4, env=env, site=region, ip="%s.16.%d" % (base, 10 + n),
                    os="Amazon Linux", osv="2023", last_patched=ago(9), auto_updates=True, endpoint_protection=True)
        e.asset(r + "-db", "database", "Accounts DB %s (%s)" % (role, region), region, 5, env=env, site=region, sw="Amazon RDS for PostgreSQL", swv="15.4",
                deployment="saas", authentication="mtls", data_classification="restricted")
        e.asset(r + "-cache", "cache", region + " cache", region, 4, env=env, site=region, sw="Amazon ElastiCache (Redis OSS)", swv="7.1", deployment="saas",
                authentication="local")
        e.asset(r + "-mq", "message_queue", region + " event bus", region, 4, env=env, site=region, sw="Amazon MSK (Apache Kafka)", swv="3.6.0",
                deployment="saas", authentication="mtls")
        e.net(r + "-lb", "net-%s-public" % r)
        for n in (1, 2, 3):
            e.net("%s-node-%d" % (r, n), "net-%s-private" % r)
        e.on(r + "-k8s", *["%s-node-%d" % (r, n) for n in (1, 2, 3)], group="nodes")
        for a in ("-db", "-cache", "-mq"):
            e.net(r + a, "net-%s-private" % r)
        e.talks(r + "-k8s", "registry")
        e.comp(r + "-k8s", "Go", [("k8s.io/ingress-nginx", "v1.11.4")])
    k8s = dict(deployment="kubernetes")
    e.asset("web-app", "application", "Web app", "Services", 5, container_image=ECR + "web:5.12.0",
            image_digest="sha256:7e2a9c4f1b8d3e6a0c5f9b2d7e1a4c8f3b6d0e9a2c5f8b1d4e7a0c3f6b9d2e5a", base_os="debian 12", language="typescript",
            language_version="5.3", framework="Next.js 14.1", listening_ports=["3000/tcp"], authentication="sso", data_classification="confidential", **k8s)
    e.asset("api-gateway", "service", "API gateway", "Services", 5, container_image=ECR + "gateway:3.4.2",
            image_digest="sha256:1f4b7e0a3d6c9f2b5e8a1d4c7f0b3e6a9d2c5f8b1e4a7d0c3f6b9e2a5d8c1f4b", base_os="alpine 3.19", language="go",
            language_version="1.21", listening_ports=["8443/tcp"], authentication="mtls", **k8s)
    e.asset("accounts", "service", "Accounts", "Services", 5, container_image=ECR + "accounts:8.0.3",
            image_digest="sha256:c3f6a9d2b5e8c1f4a7d0b3e6c9f2a5d8b1e4c7f0a3d6b9e2c5f8a1d4b7e0c3f6", base_os="debian 12", language="java",
            language_version="21", framework="Spring Boot 3.1", authentication="mtls", data_classification="restricted", **k8s)
    e.asset("billing", "service", "Billing", "Services", 5, container_image=ECR + "billing:7.1.0", base_os="debian 12", language="dotnet",
            language_version="8.0", framework="ASP.NET Core 8", authentication="mtls", data_classification="restricted", **k8s)
    e.asset("search", "service", "Search", "Services", 3, container_image=ECR + "search:latest", base_os="debian 12", language="python",
            language_version="3.11", framework="FastAPI 0.104", authentication="mtls", **k8s)
    e.asset("notifications", "service", "Notifications", "Services", 3, container_image=ECR + "notifications:2.8.1",
            image_digest="sha256:5a8d1f4b7e0c3a6d9f2b5e8c1a4d7f0b3e6c9a2d5f8b1e4c7a0d3f6b9e2c5a8d", base_os="alpine 3.19", language="javascript",
            language_version="20.11", framework="Express 4", authentication="mtls", **k8s)
    for s in ("web-app", "api-gateway", "accounts", "billing", "search", "notifications"):
        e.on(s, "eu1-k8s", "eu2-k8s", group="regions")
    e.dep("edge-cdn", "eu1-lb", "eu2-lb", group="origins")
    e.dep("web-app", "edge-cdn", "dns-global", "api-gateway")
    e.dep("api-gateway", "idp", "secrets", "accounts")
    e.dep("accounts", "eu1-db")
    e.dep("accounts", "eu1-cache", "eu2-cache", group="cache")
    e.dep("billing", "eu1-db")
    e.dep("billing", "eu1-mq", "eu2-mq", group="bus")
    e.dep("notifications", "eu1-mq", "eu2-mq", group="bus")
    e.dep("search", "eu2-db")
    e.talks("eu2-db", "eu1-db")
    e.talks("ci", "registry")
    e.talks("siem", "idp")
    e.comp("web-app", "npm", [("next", "14.1.0"), ("react", "18.2.0")])
    e.comp("web-app", "npm", [("@cloudly/auth-client", "3.2.0")], public=False)
    e.comp("api-gateway", "Go", [("golang.org/x/net", "v0.15.0"), ("google.golang.org/grpc", "v1.58.2")])
    e.comp("accounts", "Maven", [("org.springframework.boot:spring-boot", "3.1.4"), ("com.fasterxml.jackson.core:jackson-databind", "2.15.2"),
                                 ("org.yaml:snakeyaml", "1.33")])
    e.comp("billing", "NuGet", [("Newtonsoft.Json", "13.0.3"), ("System.Text.Json", "8.0.0")])
    e.comp("billing", "NuGet", [("Cloudly.BillingCore", "4.2.0")], public=False)
    e.comp("search", "PyPI", [("fastapi", "0.104.1"), ("pydantic", "2.4.2"), ("python-multipart", "0.0.6"), ("elasticsearch", "8.10.1")])
    e.comp("notifications", "npm", [("express", "4.18.2"), ("ws", "8.13.0")])
    e.comp("notifications", "npm", [("@cloudly/auth-client", "3.2.0")], public=False)
    e.cve("CVE-2025-1974", "software", "k8s.io/ingress-nginx", "v1.11.4", "v1.11.5", 9.8, note="IngressNightmare: code execution from the pod network")
    e.cve("CVE-2025-29927", "software", "next", "14.1.0", "14.2.25", 9.1, note="Middleware authorization bypass")
    e.cve("CVE-2023-44487", "software", "golang.org/x/net", "v0.15.0", "v0.17.0", 7.5, kev=True, note="HTTP/2 Rapid Reset")
    e.cve("CVE-2023-44487", "software", "google.golang.org/grpc", "v1.58.2", "v1.58.3", 7.5, kev=True, note="HTTP/2 Rapid Reset")
    e.cve("CVE-2023-39325", "software", "golang.org/x/net", "v0.15.0", "v0.17.0", 7.5)
    e.cve("CVE-2022-1471", "software", "org.yaml:snakeyaml", "1.33", "2.0", 9.8, note="Unsafe deserialization through Constructor")
    e.cve("CVE-2024-30105", "software", "System.Text.Json", "8.0.0", "8.0.4", 7.5)
    e.cve("CVE-2024-24762", "software", "python-multipart", "0.0.6", "0.0.7", 7.5)
    e.cve("CVE-2024-37890", "software", "ws", "8.13.0", "8.17.1", 7.5)
    e.cve("CVE-2024-0985", "software", "Amazon RDS for PostgreSQL", "15.4", "15.6", 8.0, note="PostgreSQL flaw; RDS applies the fix with a minor version upgrade")
    e.internal("CLOUDLY-SA-2026-011", "@cloudly/auth-client", "3.2.0", "3.2.4", 8.6, "Token audience is not checked.")
    e.internal("CLOUDLY-SA-2026-014", "Cloudly.BillingCore", "4.2.0", "4.2.1", 6.5, "Rounding error allows negative invoices.")
    return e, {
        "title": "Multi-region SaaS", "name": "Example 10: multi-region SaaS",
        "teaches": "Active-active regions, single-primary data, third-party dependencies",
        "summary": "EKS in eu-west-1 and eu-central-1, RDS with one primary, and Okta, CloudFront and Route 53 shared by both.",
        "description": "A software-as-a-service platform on AWS in two regions. Six services run on Amazon EKS in both regions behind CloudFront; each region has ElastiCache and MSK, but the accounts database on RDS has one primary in eu-west-1 and a replica in eu-central-1. Route 53, CloudFront, Okta and Secrets Manager are shared by both regions.",
        "practice": [
            "Impact: fail net-eu1-private, which works as a region outage. Compute continues in eu-central-1, but the accounts database primary is in eu-west-1, so accounts, billing, the API gateway and the web app go down.",
            "Impact: fail idp. Okta is a single point of failure for both regions.",
            "Architecture review: Okta, Secrets Manager, Route 53, CloudFront and the eu-west-1 database are mandatory dependencies of the web app. Fail net-eu2-private and only search goes down, because it reads from the eu-central-1 replica.",
            "Exposure: both clusters run ingress-nginx v1.11.4 (CVE-2025-1974, IngressNightmare), the web app ships Next.js 14.1.0 (CVE-2025-29927), and the private @cloudly/auth-client matches an internal advisory in two services.",
        ]}
