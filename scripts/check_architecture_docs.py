#!/usr/bin/env python3
"""Structural consistency checks for the CyberForge target-architecture specification.

These checks prove *structural* consistency only (links, identifiers, traceability, statuses,
required sections, disposition/increment agreement). They do not prove that the architecture is
correct, feasible or secure. Usage: python3 scripts/check_architecture_docs.py [repo_root]
"""
import re
import sys
from collections import Counter
from pathlib import Path

ADR_SECTIONS = ("Context", "Problem statement", "Decision", "Alternatives considered", "Technical justification",
                "Consequences", "Dependencies", "Risks", "Limitations", "Verification criteria", "Reconsideration triggers")
MAX_INCREMENT = 8
# Capability classification (MASTER_SPEC_RECONCILIATION §5, rows 1-15) ↔ PB-18..PB-32 (same order).
CLASS_TO_DISPOSITIONS = {
    "CORE MVP": {"COVERED", "PARTIAL"},
    "POST-MVP": {"DEFERRED", "PARTIAL"},
    "ADVANCED OPTIONAL": {"ADVANCED OPTIONAL", "PARTIAL"},
    "EXTERNAL INTEGRATION": {"EXTERNAL", "DEFERRED", "PARTIAL"},
}


def docs(root):
    patterns = ["docs/architecture/**/*.md", "docs/product/*.md", "docs/roadmap/*.md", "docs/testing/*.md", "docs/reviews/*.md"]
    found = [p for pat in patterns for p in sorted(root.glob(pat))]
    legacy = root / "docs/roadmap.md"
    return found + ([legacy] if legacy.exists() else [])


def table_ids(text, prefix):
    return re.findall(rf"^\| ({prefix}) \|", text, re.M)


def expand_acs(text):
    out = set(re.findall(r"AC-(?:\d|O)\.\d+", text))
    for ph, lo, hi in re.findall(r"AC-(\d|O)\.(\d+) *(?:…|–|-) *AC-\1\.(\d+)", text):
        out |= {f"AC-{ph}.{n}" for n in range(int(lo), int(hi) + 1)}
    for ph, lo, hi in re.findall(r"AC-(\d|O)\.(\d+)–\1?\.?(\d+)", text):
        out |= {f"AC-{ph}.{n}" for n in range(int(lo), int(hi) + 1)}
    return out


def increments(cell):
    nums = set()
    for a, b in re.findall(r"(\d)\s*[–-]\s*(\d)", cell):
        nums |= set(range(int(a), int(b) + 1))
    nums |= {int(x) for x in re.findall(r"\d", re.sub(r"\d\s*[–-]\s*\d", "", cell))}
    return nums


def check(root):
    root = Path(root)
    errors = []
    files = docs(root)
    text = {p: p.read_text(encoding="utf-8") for p in files}
    rel = lambda p: str(p.relative_to(root))
    fr_doc = (root / "docs/product/FUNCTIONAL_REQUIREMENTS.md").read_text()
    ac_doc = (root / "docs/testing/ACCEPTANCE_CRITERIA.md").read_text()
    trace = (root / "docs/architecture/REQUIREMENTS_TRACEABILITY.md").read_text()
    recon = (root / "docs/architecture/MASTER_SPEC_RECONCILIATION.md").read_text()
    adr_dir = root / "docs/architecture/adr"
    adr_files = sorted(adr_dir.glob("0*.md"))
    adr_numbers = {p.name[:4] for p in adr_files}

    # 1. Links.
    for p, t in text.items():
        for m in re.finditer(r"\]\(([^)#\s]+)(#[^)]*)?\)", t):
            target = m.group(1)
            if not target.startswith(("http://", "https://", "mailto:")) and not (p.parent / target).resolve().exists():
                errors.append(f"{rel(p)}: broken link {target}")

    # 2. Duplicate and undefined identifiers.
    fr_list = table_ids(fr_doc, r"N?FR-\d+")
    ac_list = table_ids(ac_doc, r"AC-(?:\d|O)\.\d+")
    br_list = table_ids(trace, r"BR-\d+")
    pb_list = table_ids(recon, r"PB-\d+")
    for name, ids in (("FR", fr_list), ("AC", ac_list), ("PB", pb_list)):
        for dup, n in Counter(ids).items():
            if n > 1:
                errors.append(f"duplicate {name} identifier {dup} ({n} definitions)")
    br_defined = {b for b in br_list}
    defined_fr, defined_ac = set(fr_list), set(ac_list)
    withdrawn = set(re.findall(r"^\| (FR-\d+) \| \*Withdrawn\*", fr_doc, re.M))
    for p, t in text.items():
        for ac in sorted(expand_acs(t) - defined_ac):
            errors.append(f"{rel(p)}: cites undefined {ac}")
        for fr in sorted(set(re.findall(r"\bN?FR-\d+\b", t)) - defined_fr):
            errors.append(f"{rel(p)}: cites undefined {fr}")
        for br in sorted(set(re.findall(r"\bBR-\d+\b", t)) - br_defined):
            errors.append(f"{rel(p)}: cites undefined {br}")
        for n in sorted(set(re.findall(r"ADR-(\d{4})", t))):
            if n not in adr_numbers:
                errors.append(f"{rel(p)}: cites missing ADR-{n}")

    # 3. Traceability completeness: every FR/NFR traced with BR, ADR and AC (or an explicit justification).
    trace_rows = {m.group(1): m.group(0) for m in re.finditer(r"^\| (N?FR-\d+) \|.*$", trace, re.M)}
    for fr in sorted(defined_fr - withdrawn - set(trace_rows)):
        errors.append(f"traceability: {fr} not traced")
    for fr in sorted(set(trace_rows) - defined_fr):
        errors.append(f"traceability: {fr} traced but not defined")
    for fr, row in trace_rows.items():
        cells = [c.strip() for c in row.strip("|").split("|")]
        if not re.search(r"BR-\d+", cells[1]):
            errors.append(f"traceability: {fr} has no business requirement")
        ac_cell = cells[-1]
        if not (expand_acs(ac_cell) or "existing suite" in ac_cell or "deliberately unscheduled" in ac_cell or "covered per entity" in ac_cell):
            errors.append(f"traceability: {fr} has no acceptance criterion or justification")

    # 4. Every AC is referenced outside the acceptance document (no orphan criteria).
    cited = set()
    for p, t in text.items():
        if p.name != "ACCEPTANCE_CRITERIA.md":
            cited |= expand_acs(t)
    for ac in sorted(defined_ac - cited):
        errors.append(f"acceptance: {ac} not referenced by any requirement, ADR or roadmap")

    # 5. ADR structure, status and references.
    for adr in adr_files:
        t = adr.read_text()
        if not re.search(r"^\*\*Status:\*\* Proposed", t, re.M):
            errors.append(f"{adr.name}: missing 'Status: Proposed'")
        for section in ADR_SECTIONS:
            m = re.search(rf"^## {re.escape(section)}\n(.*?)(?=^## |\Z)", t, re.M | re.S)
            if not m:
                errors.append(f"{adr.name}: missing section '{section}'")
            elif not m.group(1).strip():
                errors.append(f"{adr.name}: empty section '{section}'")
        m = re.search(r"^## Verification criteria\n(.*?)(?=^## |\Z)", t, re.M | re.S)
        if m and not (expand_acs(m.group(1)) or "spike" in m.group(1).lower() or "import-linter" in m.group(1)):
            errors.append(f"{adr.name}: verification criteria cite no AC, spike or automated check")
        others = "".join(v for p, v in text.items() if p.parent != adr_dir)
        if f"ADR-{adr.name[:4]}" not in others and f"adr/{adr.name}" not in others:
            errors.append(f"{adr.name}: not referenced by any specification document")

    # 6. Statuses: nothing claims Accepted/Approved.
    for p, t in text.items():
        for line in t.splitlines():
            if re.match(r"\*\*Status:\*\* *(Accepted|Approved)", line):
                errors.append(f"{rel(p)}: claims status '{line[:60]}'")

    # 7. Terminology: internal roadmap uses Increments; "Phase N" only as "Project Phase N".
    for p, t in text.items():
        if p.name == "roadmap.md":
            continue
        for m in re.finditer(r"(?<!Project )\bPhase (\d+)\b", t):
            errors.append(f"{rel(p)}: ambiguous 'Phase {m.group(1)}' (use 'Increment N' or 'Project Phase N')")
        for n in re.findall(r"\bIncrements? (\d+)", t):
            if int(n) > MAX_INCREMENT:
                errors.append(f"{rel(p)}: unknown Increment {n}")
        for stale in ("0002-immutable-model-revisions", "0007-emulation-tier-deferred"):
            if stale in t:
                errors.append(f"{rel(p)}: stale ADR file name {stale}")

    # 8. Brief requirement (PB) rows: resolution and disposition/increment agreement.
    pb_rows = re.findall(r"^\| (PB-\d+) \|(.*)$", recon, re.M)
    dispositions = Counter()
    for pb, rest in pb_rows:
        cells = [c.strip() for c in rest.strip().strip("|").split("|")]
        if len(cells) != 11:
            errors.append(f"{pb}: expected 12 columns, found {len(cells) + 1}")
            continue
        _, src, br, fr, _, adr, inc, ac, _, _, disp = cells
        for f in re.findall(r"FR-\d+", fr):
            if f not in defined_fr:
                errors.append(f"{pb}: undefined {f}")
        if not re.findall(r"FR-\d+", fr):
            errors.append(f"{pb}: no functional requirement")
        for a in expand_acs(ac):
            if a not in defined_ac:
                errors.append(f"{pb}: undefined {a}")
        if not expand_acs(ac):
            errors.append(f"{pb}: no acceptance criterion")
        for n in re.findall(r"\d{4}", adr):
            if n not in adr_numbers:
                errors.append(f"{pb}: missing ADR-{n}")
        kind = disp.split(" (")[0]
        dispositions[kind] += 1
        incs = increments(inc)
        if not incs:
            errors.append(f"{pb}: no increment")
        elif kind == "COVERED" and max(incs) > 3:
            errors.append(f"{pb}: disposition COVERED (MVP) but increments {sorted(incs)} exceed the MVP (0-3)")
        elif kind == "DEFERRED" and min(incs) < 4:
            errors.append(f"{pb}: disposition DEFERRED but delivered from increment {min(incs)} (MVP); use PARTIAL")
        elif kind == "ADVANCED OPTIONAL" and 8 not in incs:
            errors.append(f"{pb}: ADVANCED OPTIONAL must be delivered in increment 8")
        elif kind == "PARTIAL" and not (min(incs) <= 3 < max(incs) or len(incs) > 1):
            errors.append(f"{pb}: PARTIAL needs an MVP part and a later part")
        if kind not in {"COVERED", "PARTIAL", "DEFERRED", "ADVANCED OPTIONAL", "EXTERNAL"}:
            errors.append(f"{pb}: unknown disposition '{disp}'")
    m = re.search(r"\*\*Summary:\*\* (\d+) brief requirements: (\d+) COVERED \(MVP\), (\d+) PARTIAL, (\d+) DEFERRED, (\d+) ADVANCED OPTIONAL", recon)
    if pb_rows:
        if not m:
            errors.append("reconciliation: summary line missing")
        else:
            claimed = tuple(int(x) for x in m.groups())
            actual = (len(pb_rows), dispositions["COVERED"], dispositions["PARTIAL"], dispositions["DEFERRED"], dispositions["ADVANCED OPTIONAL"])
            if claimed != actual:
                errors.append(f"reconciliation: summary {claimed} does not match table {actual}")

    # 9. Capability classification (§5) agrees with PB-18..PB-32 dispositions.
    classes = re.findall(r"^\| (\d+) \| \*\*[^|]+\*\* \| \*\*([A-Z -]+?)\*\*", recon, re.M)
    pb_disp = {pb: [c.strip() for c in rest.strip().strip("|").split("|")][-1].split(" (")[0] for pb, rest in pb_rows}
    for num, cls in classes:
        pb = f"PB-{17 + int(num)}"
        allowed = CLASS_TO_DISPOSITIONS.get(cls.strip())
        if allowed and pb in pb_disp and pb_disp[pb] not in allowed:
            errors.append(f"classification: capability #{num} is {cls.strip()} but {pb} is {pb_disp[pb]}")

    # Owner decision record (PRODUCT_OWNER_DECISIONS §3): a row counts only with decision, decider and date.
    po = root / "docs/reviews/PRODUCT_OWNER_DECISIONS.md"
    recorded = set()
    if po.exists():
        record = po.read_text().split("## 3.", 1)[-1]
        recorded = {d for d, rest in re.findall(r"^\| (D-\d\d) \|([^\n]*)$", record, re.M)
                    if all(c.strip() for c in rest.split("|")[:3])}

    # 10. D-01 must not be reported closed while no master specification exists, unless the owner has
    # recorded a decision for it (alternative (a): adopt the brief-stated baseline).
    if not (root / "docs/product/MASTER_SPECIFICATION.md").exists() and "D-01" not in recorded:
        reg = (adr_dir / "README.md").read_text()
        if not re.search(r"^\| D-01 \|[^\n]*BLOCKED", reg, re.M):
            errors.append("decision register: D-01 must be BLOCKED while no master specification is in the repository and no owner decision is recorded")

    # 11. GOV-01: a decision may be shown as approved only if the owner's decision record has a row for it.
    if po.exists():
        claim = re.compile(r"\b(D-\d\d) \((?i:approved)\b|^\| (D-\d\d) \|(?:[^|\n]*\|){2} \**APPROVED\b", re.M)
        for p, t in text.items():
            for m in claim.finditer(t):
                d = m.group(1) or m.group(2)
                if d not in recorded:
                    errors.append(f"{rel(p)}: shows {d} as approved without an owner decision record")

    summary = f"checked {len(files)} documents, {len(defined_fr)} requirements, {len(defined_ac)} acceptance criteria, {len(pb_rows)} brief requirements, {len(adr_files)} ADRs"
    return summary, errors


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    summary, errors = check(root)
    print(summary)
    print("\n".join(errors) if errors else "OK: no structural inconsistencies found (structural checks only; not a proof of architectural correctness)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
