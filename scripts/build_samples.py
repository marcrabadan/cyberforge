"""Build the example environments served from cyberforge/static/samples/.

Each environment is written in the format the console's example loader imports: an assets CSV (with
attr.* columns and {{days_ago:N}} dates), a relationships CSV, a components CSV and a list of advisories.

Products, versions, image digests and CVEs are real. Every CVE was checked on CHECKED against NVD (scores
and affected versions) and the CISA Known Exploited Vulnerabilities catalog; Windows fixes (KB and fixed
build) come from the Microsoft Security Update Guide. Companies, hostnames and addresses are fictional;
public addresses and AS numbers come from documentation ranges. Advisories whose ID is not a CVE are
internal advisories of the fictional company for its own libraries.

    python scripts/build_samples.py          # write the files
    python scripts/build_samples.py --check  # exit 1 if the committed files are out of date
"""
import csv
import io
import json
import sys
from pathlib import Path

from samples.common import CHECKED, COLUMNS, FOOTER, LEVELS
from samples import ex01, ex02, ex03, ex04, ex05, ex06, ex07, ex08, ex09, ex10

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "cyberforge" / "static" / "samples"


def cell(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, list):
        return json.dumps(v) if v and isinstance(v[0], dict) else ", ".join(v)
    return str(v)


def csv_text(rows):
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()


def render(env):
    keys = sorted({k for a in env.assets for k in a["attributes"]})
    rows = [COLUMNS + ["attr." + k for k in keys]]
    for a in env.assets:
        rows.append([cell(a.get(c, "")) for c in COLUMNS] + [cell(a["attributes"].get(k, "")) for k in keys])
    return {
        "assets_csv": csv_text(rows),
        "relationships_csv": csv_text([["source_id", "target_id", "relation_type", "group"]] + [list(r) for r in env.relations]),
        "components_csv": csv_text([["asset_id", "ecosystem", "name", "version", "public"]] + [list(c) for c in env.components]),
        "advisories": env.advisories,
    }


BUILDERS = [(1, "single-server", ex01.build), (2, "small-office", ex02.build), (3, "three-tier", ex03.build),
            (4, "docker-hosts", ex04.build), (5, "virtualized-dc", ex05.build), (6, "order-platform", ex06.build),
            (7, "multi-site", ex07.build), (8, "isp-edge", ex08.build), (9, "ot-plant", ex09.build), (10, "multi-region", ex10.build)]


GUIDE = "../../../examples/environments/README.md"


def build():
    files, catalog = {}, []
    for n, ident, fn in BUILDERS:
        name = "environment.json" if ident == "order-platform" else "example-%02d-%s.json" % (n, ident)
        env, meta = fn()
        sample = {"name": meta["name"], "description": meta["description"] + FOOTER, **render(env)}
        files[name] = json.dumps(sample, indent=1, ensure_ascii=False) + "\n"
        count = lambda text: max(0, len(text.strip().splitlines()) - 1)
        catalog.append({"id": ident, "number": n, "file": name, "title": meta["title"], "level": LEVELS[n], "summary": meta["summary"],
                        "teaches": meta["teaches"], "description": sample["description"],
                        "assets": count(sample["assets_csv"]), "relationships": count(sample["relationships_csv"]),
                        "components": count(sample["components_csv"]), "advisories": len(sample["advisories"]), "practice": meta["practice"]})
    files["catalog.json"] = json.dumps({"default": "order-platform", "examples": [{k: v for k, v in x.items() if k != "description"} for x in catalog]},
                                       indent=1, ensure_ascii=False) + "\n"
    files[GUIDE] = guide(catalog)
    files[WIKI] = wiki(catalog)
    return files


WIKI = "../../../docs/wiki/Example-Environments.md"


def wiki(catalog):
    """Wiki page: the list of examples, with exercises kept in the repository guide."""
    lines = ["# Example environments", "",
             "Ten complete models to learn and test with, ordered from simple to complex. Open **Home**, choose one under **Example environments** "
             "and load it into the current empty project or into a new project. Each comes with exercises shown next to the picker.", "",
             "The products, versions, container image digests and vulnerabilities are real; every CVE was checked on " + CHECKED + " against NVD, "
             "the CISA Known Exploited Vulnerabilities catalog and, for Windows, the Microsoft Security Update Guide. Companies, hostnames and "
             "addresses are fictional.", "",
             "| # | Example | Level | Assets | What it teaches |", "| --- | --- | --- | --- | --- |"]
    lines += ["| %d | %s | %s | %d | %s |" % (x["number"], x["title"], x["level"], x["assets"], x["teaches"]) for x in catalog]
    lines += ["", "The exercises for each example are in the [example environments guide]"
              "(https://github.com/marcrabadan/cyberforge/blob/main/examples/environments/README.md).", "", "[Home](Home.md)"]
    return "\n".join(lines) + "\n"


def guide(catalog):
    lines = ["# Example environments", "",
             "Ten infrastructures for labs, ordered from simple to complex. In the console, open **Home**, choose one under "
             "**Example environments** and load it into the current empty project or into a new project. Each one comes with exercises; "
             "they are listed below and next to the picker.", "",
             "The products, versions, container image digests and vulnerabilities are real. Every CVE was checked on " + CHECKED + " against "
             "[NVD](https://nvd.nist.gov/) for its score and affected versions, and against the "
             "[CISA Known Exploited Vulnerabilities catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog). Windows fixes "
             "(KB and fixed build) come from the [Microsoft Security Update Guide](https://msrc.microsoft.com/update-guide). Advisories whose ID "
             "is not a CVE are internal advisories of the fictional company for its own libraries. The companies, hostnames and addresses are "
             "fictional; public addresses and AS numbers come from documentation ranges.", "",
             "Vulnerability data changes. Re-check a CVE in **Exposure > Look up a CVE** (NVD, EPSS and CISA KEV), and check the public "
             "packages with OSV after marking them public.", "",
             "To get CSV files of an example, load it and use **Infrastructure > Import and export > Export assets** and **Export relationships**. "
             "The data is generated by [scripts/build_samples.py](../../scripts/build_samples.py); edit that script, not the JSON files, then run it.", "",
             "| # | Example | Level | Assets | Relationships | Software components | Advisories | What it teaches |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for x in catalog:
        lines.append("| %d | [%s](#%d-%s) | %s | %d | %d | %d | %d | %s |" % (x["number"], x["title"], x["number"], anchor(x["title"]), x["level"],
                                                                     x["assets"], x["relationships"], x["components"], x["advisories"], x["teaches"]))
    for x in catalog:
        lines += ["", "## %d. %s" % (x["number"], x["title"]), "", "%s. %s" % (x["level"], x["description"]), "", "Try this:", ""]
        lines += ["- " + step for step in x["practice"]]
    return "\n".join(lines) + "\n"


def anchor(title):
    return "".join(ch for ch in title.lower().replace(" ", "-") if ch.isalnum() or ch == "-")


def main():
    files = build()
    if "--check" in sys.argv:
        stale = [n for n, text in files.items() if not (OUT / n).exists() or (OUT / n).read_text() != text]
        if stale:
            print("Out of date: " + ", ".join(stale) + ". Run python scripts/build_samples.py")
            return 1
        return 0
    for n, text in files.items():
        (OUT / n).parent.mkdir(parents=True, exist_ok=True)
        (OUT / n).write_text(text)
    print("Wrote " + ", ".join(sorted(Path(n).name for n in files)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
