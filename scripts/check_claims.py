"""Forbidden-claims lint (SIMULATION_FIDELITY §8; Increment 0 task 8).

Scans product-facing text (README, top-level docs, product docs, the website and the console) for claims the
product must not make: a live digital twin, verified DR, compliance or certification, measured network timing,
a composite score of mixed units. A sentence is accepted when it negates the claim ("not a compliance
assessment", "no composite score"). Review records, audits and architecture documents are exempt: they discuss
these claims in order to reject them.

Usage: python scripts/check_claims.py [root]   Exit 1 when a claim is found."""
import html
import re
import sys
from pathlib import Path

RULES = [
    ("digital-twin", r"digital[\s-]+twin", "Do not call the model a (live) digital twin"),
    ("dr-verified", r"\bDR\s+(is\s+)?verified\b|\bverified\s+(disaster\s+recovery|DR)\b", "No DR verification claim without F5 evidence"),
    ("compliance", r"\bcompliant\b|\bcompliance[\s-]+(ready|guaranteed|certified)\b|\bensures?\s+compliance\b", "No compliance claim without F5 evidence and attestation"),
    ("certified", r"\bcertified\b|\bcertification\b", "No certification claim without a named attestation"),
    ("composite-score", r"\b(resilience|security|readiness|risk|health)\s+score\b|\boverall\s+score\b", "No metric combining different units into one score"),
    ("network-timing", r"\b(convergence\s+time|packet\s+loss|jitter|queu(e|ing)\s+delay)\b", "No computed network timing without a calibrated model"),
    ("production-efficacy", r"\bproduction[\s-]+(grade\s+)?detection\s+(efficacy|coverage)\b|\bproves?\s+detection\b", "Synthetic telemetry does not show production detection efficacy"),
]
NEGATION = re.compile(r"\b(no|not|never|nor|without|isn't|aren't|doesn't|does not|do not|cannot|can't|must not|neither|instead of|rather than|remove|removed|removes|retired)\b|\bn't\b", re.I)
SCOPE = ["README.md", "docs/*.md", "docs/product/*.md", "website/*.html", "cyberforge/static/*.html", "cyberforge/static/*.js"]
# Allowed exceptions: (file, rule, text fragment of the sentence), each with the reason it is accurate.
ALLOW = [
    ("docs/product-strategy.md", "certified", "Cyber ranges", "Competitor landscape row describing third parties"),
    ("docs/release-acceptance.md", "certified", "vendor-certified integrations", "States that integrations are not vendor-certified"),
    ("docs/product-strategy.md", "digital-twin", "SimSpace", "Competitor landscape: describes a third party's product"),
    ("docs/product-strategy.md", "composite-score", "claimed", "Records a past defect"),
    # The remediation queue's risk score is a ranking key shown with its inputs (severity, criticality,
    # known exploitation), not a measurement. It is replaced by the Increment 3 maintenance planner
    # (FEATURE_DECISIONS §1, patch plan); until then it stays labelled with its inputs.
    ("docs/product-strategy.md", "composite-score", "ordered by risk score or blast radius", "Ranking key, labelled with its inputs"),
    ("cyberforge/static/index.html", "composite-score", "Order by risk score or by blast radius", "Ranking key, labelled with its inputs"),
    ("cyberforge/static/console.js", "composite-score", "Risk score (severity, asset criticality, exploitation)", "Ranking key, labelled with its inputs"),
    ("cyberforge/static/console.js", "composite-score", "risk score (severity, asset criticality, known exploitation)", "Ranking key, labelled with its inputs"),
]

def sentences(text):
    text = re.sub(r"<script\b.*?</script>|<style\b.*?</style>", " ", text, flags=re.S | re.I)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    for n, line in enumerate(text.splitlines(), 1):
        # A table row is judged as a whole, so a decision cell ("REMOVE") qualifies the subsystem it names.
        parts = [line] if line.lstrip().startswith("|") else re.split(r"(?<=[.!?;])\s+|\s+·\s+", line)
        for s in parts:
            if s.strip():
                yield n, s.strip()

def check(root):
    root = Path(root)
    problems = []
    files = sorted({p for pattern in SCOPE for p in root.glob(pattern) if p.is_file()})
    for path in files:
        rel = path.relative_to(root).as_posix()
        for line, sentence in sentences(path.read_text(encoding="utf-8", errors="replace")):
            for rule, pattern, message in RULES:
                if not re.search(pattern, sentence, re.I) or NEGATION.search(sentence):
                    continue
                if any(f == rel and r == rule and frag in sentence for f, r, frag, _ in ALLOW):
                    continue
                problems.append((rel, line, rule, message, sentence[:160]))
    return files, problems

def main(argv):
    files, problems = check(argv[1] if len(argv) > 1 else Path(__file__).resolve().parent.parent)
    for rel, line, rule, message, sentence in problems:
        print(f"{rel}:{line}: [{rule}] {message}: {sentence}")
    print(f"{len(files)} files checked, {len(problems)} forbidden claim(s)")
    return 1 if problems else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
