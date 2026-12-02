"""Example 4: containerized services on two Docker hosts."""
from .common import IMAGE, Env, ago

REG = "registry.harbourshop.example/shop/"


def image(key):
    ref, digest = IMAGE[key]
    return {"container_image": ref, "image_digest": digest}


def build():
    e = Env(site="dc-1", owner="Orders team")
    host = dict(os="Ubuntu", osv="22.04", vendor="Dell", model="PowerEdge R660", os_build="5.15.0-91-generic", last_patched=ago(1060),
                auto_updates=False, endpoint_protection=True, owner="Platform team")
    e.asset("net-servers", "network_segment", "Server network", "Servers", 4, ip="10.40.0.0/24", vlan="40", owner="Platform team")
    e.asset("docker-01", "server", "docker-01", "Servers", 5, ip="10.40.0.11", internet_facing=True, listening_ports=["443/tcp", "22/tcp"], **host)
    e.asset("docker-02", "server", "docker-02", "Servers", 5, ip="10.40.0.12", internet_facing=True, listening_ports=["8080/tcp", "22/tcp"], **host)
    e.asset("proxy", "application", "Reverse proxy (nginx)", "Servers", 5, sw="nginx", swv="1.25.3", deployment="container", base_os="alpine 3.18",
            internet_facing=True, listening_ports=["443/tcp"], owner="Platform team", **image("nginx"))
    e.asset("web", "application", "Web frontend", "Servers", 4, deployment="container", container_image=REG + "web:latest", base_os="debian 12",
            language="javascript", language_version="20.11", framework="Next.js 14.0", listening_ports=["3000/tcp"], authentication="local")
    e.asset("api", "service", "Orders API", "Servers", 5, deployment="container", container_image=REG + "api:2.4.1",
            image_digest="sha256:3b8c1f0e5a9d4c7b2e6f1a0d9c8b7a6e5f4d3c2b1a0f9e8d7c6b5a4f3e2d1c0b", base_os="alpine 3.19", language="python",
            language_version="3.12", framework="FastAPI 0.109", listening_ports=["8000/tcp"], authentication="mtls", data_classification="confidential")
    e.asset("worker", "service", "Background worker", "Servers", 4, deployment="container", container_image=REG + "worker:2.4.1",
            base_os="alpine 3.19", language="python", language_version="3.12", framework="Celery 5.3")
    e.asset("cache", "cache", "Cache (Redis)", "Servers", 4, sw="Redis", swv="7.2.3", deployment="container", base_os="debian 12",
            listening_ports=["6379/tcp"], authentication="none", **image("redis"))
    e.asset("db", "database", "Orders database (PostgreSQL)", "Servers", 5, sw="PostgreSQL", swv="16.1", deployment="container",
            base_os="debian 12", listening_ports=["5432/tcp"], authentication="local", data_classification="restricted", **image("postgres"))
    e.asset("mq", "message_queue", "Message queue (RabbitMQ)", "Servers", 4, sw="RabbitMQ", swv="3.12.10", deployment="container",
            base_os="ubuntu 22.04", listening_ports=["5672/tcp", "15672/tcp"], authentication="local", **image("rabbitmq"))
    e.asset("jenkins", "application", "CI server (Jenkins)", "Servers", 4, sw="Jenkins", swv="2.441", deployment="container", base_os="debian 12",
            language="java", language_version="17", internet_facing=True, listening_ports=["8080/tcp"], authentication="local",
            owner="Platform team", **image("jenkins"))
    e.asset("registry", "application", "Container registry", "Cloud", 4, sw="GitHub Container Registry", deployment="saas", authentication="mfa",
            owner="Platform team")
    e.net("docker-01", "net-servers")
    e.net("docker-02", "net-servers")
    e.on("proxy", "docker-01")
    e.on("web", "docker-01", "docker-02", group="replicas")
    e.on("api", "docker-01", "docker-02", group="replicas")
    for a in ("worker", "cache", "db", "mq", "jenkins"):
        e.on(a, "docker-02")
    e.dep("web", "proxy", "api")
    e.dep("api", "db", "cache", "mq")
    e.dep("worker", "mq", "db")
    e.talks("docker-01", "registry")
    e.talks("docker-02", "registry")
    e.talks("jenkins", "registry", "docker-01", "docker-02")
    for h in ("docker-01", "docker-02"):
        e.comp(h, "Go", [("github.com/opencontainers/runc", "v1.1.10"), ("github.com/containerd/containerd", "v1.6.25")])
    e.comp("web", "npm", [("next", "14.0.4"), ("react", "18.2.0")])
    e.comp("web", "npm", [("@harbourshop/ui-kit", "2.3.0")], public=False)
    e.comp("api", "PyPI", [("fastapi", "0.109.0"), ("starlette", "0.35.1"), ("pydantic", "2.5.3"), ("python-multipart", "0.0.6"), ("jinja2", "3.1.2")])
    e.comp("api", "PyPI", [("shop-common", "0.9.2")], public=False)
    e.comp("worker", "PyPI", [("celery", "5.3.4"), ("redis", "5.0.1")])
    e.comp("worker", "PyPI", [("shop-common", "0.9.2")], public=False)
    e.comp("cache", "Debian:12", [("openssl", "3.0.11-1~deb12u2")])
    e.comp("db", "Debian:12", [("openssl", "3.0.11-1~deb12u2"), ("glibc", "2.36-9+deb12u3")])
    e.cve("CVE-2024-21626", "software", "github.com/opencontainers/runc", "v1.1.10", "v1.1.12", 8.6, note="Leaky Vessels container escape")
    e.cve("CVE-2024-23897", "software", "Jenkins", "2.441", "2.442", 9.8, kev=True, note="Arbitrary file read through the CLI")
    e.cve("CVE-2023-41056", "software", "Redis", "7.2.3", "7.2.4", 8.1)
    e.cve("CVE-2024-0985", "software", "PostgreSQL", "16.1", "16.2", 8.0)
    e.cve("CVE-2024-24762", "software", "python-multipart", "0.0.6", "0.0.7", 7.5)
    e.cve("CVE-2024-22195", "software", "jinja2", "3.1.2", "3.1.3", 6.1)
    e.internal("SHOP-SA-2026-007", "shop-common", "0.9.2", "0.9.4", 7.5, "Signature check skipped for webhook payloads.")
    return e, {
        "title": "Containers on Docker hosts", "name": "Example 4: containers on Docker hosts",
        "teaches": "Container images and digests, software components per container, opt-in OSV checks",
        "summary": "Two Ubuntu Docker hosts running nginx, web, API, worker, Redis, PostgreSQL, RabbitMQ and Jenkins.",
        "description": "Containerized services on two Ubuntu 22.04 Docker hosts. Public images (nginx, Redis, PostgreSQL, RabbitMQ, Jenkins) are pinned by their real Docker Hub digests; the company's own images carry Python and npm packages. Web and API run as replicas on both hosts; the proxy, data services and Jenkins run on one.",
        "practice": [
            "Impact: fail docker-01. The API keeps running on docker-02, but the reverse proxy runs only on docker-01, so the web frontend goes down with it.",
            "Exposure: Jenkins 2.441 is reachable from the internet with a known exploited file-read flaw (CVE-2024-23897), and both hosts run runc 1.1.10 (CVE-2024-21626, container escape).",
            "Infrastructure: open Web frontend. Its image uses the moving tag latest. RabbitMQ and nginx have no software list; Redis has no authentication.",
            "Infrastructure: import examples/sbom/orders-api.spdx.json onto the Orders API to replace its software list from an SBOM, then run the opt-in OSV check.",
        ]}
