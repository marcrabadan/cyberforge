"""Shared data and helpers for the example environments; see scripts/build_samples.py."""

CHECKED = "2026-11-28"
COLUMNS = ["asset_id", "type", "hostname", "zone", "criticality", "environment", "site", "owner", "ip_address", "vlan",
           "os", "os_version", "vendor", "model", "firmware_version", "software", "software_version"]
FIELDS = {"env": "environment", "site": "site", "owner": "owner", "ip": "ip_address", "vlan": "vlan", "os": "os", "osv": "os_version",
          "vendor": "vendor", "model": "model", "fw": "firmware_version", "sw": "software", "swv": "software_version"}
LEVELS = {1: "Beginner", 2: "Beginner", 3: "Intermediate", 4: "Intermediate", 5: "Intermediate", 6: "Advanced", 7: "Advanced",
          8: "Advanced", 9: "Expert", 10: "Expert"}
FOOTER = (" Products, versions and CVEs are real and were checked against NVD, CISA KEV and Microsoft on " + CHECKED +
          "; the company, hostnames and addresses are fictional.")

# Windows builds from the Microsoft Security Update Guide.
BUILD = {
    "2019_now": "10.0.17763.9487",     # Windows Server 2019, KB5131085, November 2026
    "2019_feb24": "10.0.17763.5458",   # KB5034768, February 2024
    "2019_may24": "10.0.17763.5820",   # KB5037765, May 2024
    "2022_now": "10.0.20348.5870",     # Windows Server 2022, KB5131090, November 2026
    "2022_feb24": "10.0.20348.2322",   # KB5034770, February 2024
    "2016_now": "10.0.14393.9688",     # Windows Server 2016, KB5131291, November 2026
    "2016_feb24": "10.0.14393.6709",   # KB5034767, February 2024
    "11_24h2_now": "10.0.26100.9974",  # Windows 11 24H2, KB5132061, November 2026
    "11_23h2_feb24": "10.0.22631.3155",  # Windows 11 23H2, KB5034765, February 2024
    "10_22h2_feb24": "10.0.19045.4046",  # Windows 10 22H2, KB5034763, February 2024
    "7_sp1": "6.1.7601.17514",         # Windows 7 SP1 as released
}
# Fixes per Windows release: (fixed build, KB) from the Microsoft Security Update Guide.
CVE_2024_38063 = {"Windows Server 2019": ("10.0.17763.6293", "KB5043050"), "Windows Server 2022": ("10.0.20348.2700", "KB5042881"),
                  "Windows Server 2016": ("10.0.14393.7259", "KB5041773"), "Windows 10 22H2": ("10.0.19045.4780", "KB5041580"),
                  "Windows 10 IoT Enterprise LTSC 2019": ("10.0.17763.6293", "KB5043050")}
CVE_2025_62215 = {"Windows Server 2019": ("10.0.17763.8027", "KB5068791"), "Windows Server 2022": ("10.0.20348.4405", "KB5068787"),
                  "Windows 11 23H2": ("10.0.22631.6199", "KB5068865"), "Windows 10 22H2": ("10.0.19045.6575", "KB5068781"),
                  "Windows 10 IoT Enterprise LTSC 2019": ("10.0.17763.8027", "KB5068791")}
# Public images on Docker Hub with the index digests they had when checked.
IMAGE = {
    "nginx": ("docker.io/library/nginx:1.25.3-alpine", "sha256:f2802c2a9d09c7aa3ace27445dfc5656ff24355da28e7b958074a0111e3fc076"),
    "redis": ("docker.io/library/redis:7.2.3", "sha256:a7cee7c8178ff9b5297cb109e6240f5072cdaaafd775ce6b586c3c704b06458e"),
    "postgres": ("docker.io/library/postgres:16.1", "sha256:09f23e02d76670d3b346a3c00aa33a27cf57aab8341eedfcdaed41459d14f5c4"),
    "rabbitmq": ("docker.io/library/rabbitmq:3.12.10-management", "sha256:6033d0c2f4e9eb49dda9623067a96d317bc7b550513bd18532fbd3cd9a941c1b"),
    "jenkins": ("docker.io/jenkins/jenkins:2.441-jdk17", "sha256:6bb8ea0eda544dddee8b3794936bd239e77281d59cce0f76586fa2c262e056f8"),
}


def ago(days):
    return "{{days_ago:%d}}" % days


class Env:
    def __init__(self, **defaults):
        self.defaults, self.assets, self.relations, self.components, self.advisories = defaults, [], [], [], []

    def asset(self, i, kind, name, zone, crit, **kw):
        row = {"asset_id": i, "type": kind, "hostname": name, "zone": zone, "criticality": crit, "environment": "production"}
        attrs = {}
        for k, v in {**self.defaults, **kw}.items():
            if k in FIELDS:
                row[FIELDS[k]] = v
            else:
                attrs[k] = v
        row["attributes"] = attrs
        self.assets.append(row)

    def windows(self, i, kind, name, zone, crit, release, build, **kw):
        """A Windows machine: release such as 'Windows Server 2019' or 'Windows 11 24H2' sets os and os_version."""
        os_name, _, version = release.rpartition(" ")
        self.asset(i, kind, name, zone, crit, os=os_name, osv=version, os_build=BUILD[build], **kw)

    def rel(self, kind, source, targets, group=""):
        for t in targets if isinstance(targets, (list, tuple)) else [targets]:
            self.relations.append((source, t, kind, group))

    def on(self, source, *hosts, group=""):
        self.rel("runs_on", source, list(hosts), group)

    def net(self, source, *segments, group=""):
        self.rel("attached_to", source, list(segments), group)

    def dep(self, source, *targets, group=""):
        self.rel("depends_on", source, list(targets), group)

    def talks(self, source, *targets):
        self.rel("connects_to", source, list(targets))

    def comp(self, asset, ecosystem, packages, public=True):
        for name, version in packages:
            self.components.append((asset, ecosystem, name, version, "true" if public else "false"))

    def cve(self, ident, component, product, affected, fixed, score, kev=False, patch="", build="", microsoft=False, note=""):
        source = ("Microsoft Security Update Guide; " if microsoft else "") + "NVD" + ("; CISA KEV" if kev else "") + " (checked " + CHECKED + ")"
        a = {"id": ident, "component": component, "product": product, "affected_version": affected, "fixed_version": fixed,
             "severity": score, "known_exploited": kev, "source": source + (". " + note if note else "")}
        if patch:
            a["fixed_patch"] = patch
        if build:
            a["fixed_build"] = build
        self.advisories.append(a)

    def windows_cve(self, ident, release, table, score, kev=False):
        os_name, _, version = release.rpartition(" ")
        build, kb = table[release]
        self.cve(ident, "os", os_name, version, "", score, kev=kev, patch=kb, build=build, microsoft=True)

    def internal(self, ident, product, affected, fixed, score, note):
        self.advisories.append({"id": ident, "component": "software", "product": product, "affected_version": affected, "fixed_version": fixed,
                                "severity": score, "known_exploited": False, "source": "Internal security advisory of the fictional company. " + note})
