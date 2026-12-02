#!/usr/bin/env python3
"""Consistency checks for the target-architecture specification (docs only; no network).

Checks: relative links resolve; every non-withdrawn FR/NFR is traced; every cited FR/AC/ADR exists;
roadmap AC ranges exist; no document claims Accepted/Approved status; no stale ADR file names;
phase numbers stay within 0-8 (or Track O); every ADR has a Status line."""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = [*ROOT.glob("docs/architecture/**/*.md"), *ROOT.glob("docs/product/*.md"),
        *ROOT.glob("docs/roadmap/*.md"), *ROOT.glob("docs/testing/*.md"), ROOT / "docs/roadmap.md"]
errors = []
text = {p: p.read_text(encoding="utf-8") for p in DOCS}

for p, t in text.items():
    for m in re.finditer(r"\]\(([^)#\s]+)(#[^)]*)?\)", t):
        target = m.group(1)
        if not target.startswith(("http://", "https://", "mailto:")) and not (p.parent / target).resolve().exists():
            errors.append(f"{p.relative_to(ROOT)}: broken link {target}")

fr_doc = (ROOT / "docs/product/FUNCTIONAL_REQUIREMENTS.md").read_text()
ac_doc = (ROOT / "docs/testing/ACCEPTANCE_CRITERIA.md").read_text()
trace = (ROOT / "docs/architecture/REQUIREMENTS_TRACEABILITY.md").read_text()
defined_fr = set(re.findall(r"^\| (N?FR-\d+) \|", fr_doc, re.M))
withdrawn = {m for m in re.findall(r"^\| (FR-\d+) \| \*Withdrawn\*", fr_doc, re.M)}
defined_ac = set(re.findall(r"^\| (AC-(?:\d|O)\.\d+) \|", ac_doc, re.M))
traced = set(re.findall(r"^\| (N?FR-\d+) \|", trace, re.M))
for fr in sorted(defined_fr - withdrawn - traced):
    errors.append(f"traceability: {fr} not traced")
for fr in sorted(traced - defined_fr):
    errors.append(f"traceability: {fr} traced but not defined")

def expand(t):
    out = set(re.findall(r"AC-(?:\d|O)\.\d+", t))
    for ph, lo, hi in re.findall(r"AC-(\d|O)\.(\d+) *(?:…|–|-) *AC-\1\.(\d+)", t):
        out |= {f"AC-{ph}.{n}" for n in range(int(lo), int(hi) + 1)}
    for ph, lo, hi in re.findall(r"AC-(\d|O)\.(\d+)–\1?\.?(\d+)", t):
        out |= {f"AC-{ph}.{n}" for n in range(int(lo), int(hi) + 1)}
    return out
for p, t in text.items():
    for ac in sorted(expand(t) - defined_ac):
        errors.append(f"{p.relative_to(ROOT)}: cites undefined {ac}")
    for fr in sorted(set(re.findall(r"\bN?FR-\d+\b", t)) - defined_fr):
        errors.append(f"{p.relative_to(ROOT)}: cites undefined {fr}")
    for n in sorted(set(re.findall(r"ADR-(\d{4})", t))):
        if not list((ROOT / "docs/architecture/adr").glob(f"{n}-*.md")):
            errors.append(f"{p.relative_to(ROOT)}: cites missing ADR-{n}")
    for line in t.splitlines():
        if re.match(r"\*\*Status:\*\* *(Accepted|Approved)", line):
            errors.append(f"{p.relative_to(ROOT)}: claims status '{line[:60]}'")
    for stale in ("0002-immutable-model-revisions", "0007-emulation-tier-deferred"):
        if stale in t:
            errors.append(f"{p.relative_to(ROOT)}: stale ADR file name {stale}")
    for ph in re.findall(r"\bPhase (\d+)\b", t):
        if int(ph) > 8:
            errors.append(f"{p.relative_to(ROOT)}: unknown Phase {ph}")
for adr in (ROOT / "docs/architecture/adr").glob("0*.md"):
    if not re.search(r"^\*\*Status:\*\* Proposed", adr.read_text(), re.M):
        errors.append(f"{adr.name}: missing 'Status: Proposed'")

print(f"checked {len(DOCS)} documents, {len(defined_fr)} requirements, {len(defined_ac)} acceptance criteria")
print("\n".join(errors) if errors else "OK: no inconsistencies found")
sys.exit(1 if errors else 0)
