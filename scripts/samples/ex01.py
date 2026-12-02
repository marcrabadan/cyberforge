"""Example 1: a small business website on one rented server."""
from .common import Env, ago


def build():
    e = Env(owner="Web agency")
    e.asset("net-hosting", "network_segment", "Provider network", "Internet", 3, ip="203.0.113.0/24", owner="Hosting provider")
    e.asset("web-01", "server", "web-01", "Hosting", 5, ip="203.0.113.10", os="Ubuntu", osv="20.04", vendor="Hetzner Cloud", model="CX22",
            os_build="5.4.0-169-generic", last_patched=ago(1050), auto_updates=False, endpoint_protection=False, internet_facing=True,
            listening_ports=["22/tcp", "80/tcp", "443/tcp", "3306/tcp"])
    e.asset("website", "application", "Bakery website", "Hosting", 4, sw="WordPress", swv="6.4.2", deployment="bare_metal", language="php",
            language_version="7.4", framework="WordPress 6.4", internet_facing=True, listening_ports=["443/tcp"], authentication="local",
            data_classification="public")
    e.asset("site-db", "database", "Website database", "Hosting", 4, sw="MySQL", swv="8.0.35", listening_ports=["3306/tcp"],
            authentication="local", data_classification="internal")
    e.asset("dns", "dns", "DNS (Cloudflare)", "Internet", 4, sw="Cloudflare DNS", deployment="saas", authentication="mfa", owner="Owner")
    e.net("web-01", "net-hosting")
    e.on("website", "web-01")
    e.on("site-db", "web-01")
    e.dep("website", "site-db", "dns")
    e.comp("website", "Application", [("WP File Manager", "6.8"), ("Contact Form 7", "5.8.3"), ("Yoast SEO", "21.7")], public=False)
    e.cve("CVE-2020-25213", "software", "WP File Manager", "6.8", "6.9", 9.8, kev=True, note="Unauthenticated upload of PHP code")
    e.cve("CVE-2023-6449", "software", "Contact Form 7", "5.8.3", "5.8.4", 7.2, note="Arbitrary file upload")
    return e, {
        "title": "Single web server", "name": "Example 1: single web server",
        "teaches": "Where software runs, a single point of failure, internet exposure",
        "summary": "A WordPress site and its MySQL database on one rented Ubuntu server.",
        "description": "A bakery's WordPress site and its MySQL database run on one rented Ubuntu 20.04 server; DNS is hosted by Cloudflare. The smallest useful model: placement, one dependency chain and one internet-facing application.",
        "practice": [
            "Impact: fail web-01. The website and its database go down with it, because one server is one point of failure.",
            "Exposure: the website ranks first. Its WP File Manager plugin 6.8 has a known exploited upload flaw (CVE-2020-25213), and the site is internet-facing.",
            "Infrastructure: open web-01. Ubuntu 20.04 left standard support in May 2025; the server was last patched about three years ago, has no automatic updates, and listens on MySQL (3306/tcp) from the internet.",
        ]}
