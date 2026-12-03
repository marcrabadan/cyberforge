"""Tests for scripts/check_architecture_docs.py: it must pass on the repository and detect planted errors.

Each mutation test copies the documentation into a temporary directory, introduces one defect and
asserts that the checker reports it. This proves the checker detects errors rather than merely
returning success. Structural checks only; they do not establish architectural correctness."""
import importlib.util
import re
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("check_architecture_docs", ROOT / "scripts/check_architecture_docs.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class ArchitectureDocsCheckerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        shutil.copytree(ROOT / "docs", self.root / "docs")

    def tearDown(self):
        self.tmp.cleanup()

    def edit(self, rel, old, new, count=1):
        p = self.root / rel
        text = p.read_text(encoding="utf-8")
        self.assertIn(old, text, f"fixture anchor missing in {rel}: {old[:60]}")
        p.write_text(text.replace(old, new, count), encoding="utf-8")

    def errors(self):
        return checker.check(self.root)[1]

    def assertDetected(self, pattern):
        errs = self.errors()
        self.assertTrue(any(re.search(pattern, e) for e in errs), f"expected /{pattern}/ in {errs[:10]}")

    def test_repository_is_consistent(self):
        summary, errs = checker.check(ROOT)
        self.assertEqual(errs, [], "\n".join(errs))
        self.assertIn("ADRs", summary)

    def test_broken_link(self):
        self.edit("docs/architecture/README.md", "## Shared vocabulary", "[x](missing-file.md)\n\n## Shared vocabulary")
        self.assertDetected(r"broken link missing-file\.md")

    def test_duplicate_requirement_id(self):
        self.edit("docs/product/FUNCTIONAL_REQUIREMENTS.md", "| FR-002 |", "| FR-001 |")
        self.assertDetected(r"duplicate FR identifier FR-001")

    def test_undefined_acceptance_criterion(self):
        self.edit("docs/roadmap/IMPLEMENTATION_ROADMAP.md", "AC-2.1 … AC-2.29", "AC-2.1 … AC-2.31")
        self.assertDetected(r"cites undefined AC-2\.30")

    def test_untraced_requirement(self):
        p = self.root / "docs/architecture/REQUIREMENTS_TRACEABILITY.md"
        p.write_text(re.sub(r"^\| FR-139 \|.*\n", "", p.read_text(), flags=re.M))
        self.assertDetected(r"FR-139 not traced")

    def test_trace_row_without_acceptance(self):
        self.edit("docs/architecture/REQUIREMENTS_TRACEABILITY.md", "| FR-125 | BR-06 | model, validation | 0002 | 2 | AC-2.27 |",
                  "| FR-125 | BR-06 | model, validation | 0002 | 2 | tbd |")
        self.assertDetected(r"FR-125 has no acceptance criterion")

    def test_orphan_acceptance_criterion(self):
        self.edit("docs/testing/ACCEPTANCE_CRITERIA.md", "| AC-O.13 |", "| AC-O.99 | orphan |\n| AC-O.13 |")
        self.assertDetected(r"AC-O\.99 not referenced")

    def test_adr_missing_section(self):
        self.edit("docs/architecture/adr/0006-postgres-job-queue.md", "## Reconsideration triggers", "## Notes")
        self.assertDetected(r"0006-postgres-job-queue\.md: missing section 'Reconsideration triggers'")

    def test_adr_empty_verification(self):
        p = self.root / "docs/architecture/adr/0010-version-semantics-with-univers.md"
        p.write_text(re.sub(r"(## Verification criteria\n).*?(\n## )", r"\1Reviewed.\n\2", p.read_text(), flags=re.S))
        self.assertDetected(r"0010-.*verification criteria cite no AC")

    def test_accepted_status_rejected(self):
        self.edit("docs/architecture/adr/0008-typed-dependency-requirements.md", "**Status:** Proposed", "**Status:** Accepted")
        self.assertDetected(r"0008-typed-dependency-requirements\.md: missing 'Status: Proposed'")
        self.assertDetected(r"claims status '\*\*Status:\*\* Accepted")

    def test_unreferenced_adr(self):
        (self.root / "docs/architecture/adr/0016-orphan.md").write_text("# ADR-0016: orphan\n\n**Status:** Proposed\n" +
            "".join(f"\n## {s}\nx AC-1.1\n" for s in checker.ADR_SECTIONS))
        self.assertDetected(r"0016-orphan\.md: not referenced")

    def test_ambiguous_phase_terminology(self):
        self.edit("docs/architecture/CHANGE_VALIDATION.md", "## 1. Lifecycle", "## 1. Lifecycle\n\nDelivered in Phase 3.")
        self.assertDetected(r"ambiguous 'Phase 3'")

    def test_invalid_increment(self):
        self.edit("docs/architecture/CHANGE_VALIDATION.md", "## 1. Lifecycle", "## 1. Lifecycle\n\nDelivered in Increment 9.")
        self.assertDetected(r"unknown Increment 9")

    def test_covered_disposition_outside_mvp(self):
        self.edit("docs/architecture/MASTER_SPEC_RECONCILIATION.md", "| 0015 | 2–3 | AC-2.16, AC-3.4 | F2 | – | COVERED (MVP) |",
                  "| 0015 | 5 | AC-2.16, AC-3.4 | F2 | – | COVERED (MVP) |")
        self.assertDetected(r"PB-20: disposition COVERED \(MVP\) but increments \[5\]")

    def test_reconciliation_summary_mismatch(self):
        self.edit("docs/architecture/MASTER_SPEC_RECONCILIATION.md", "39 COVERED (MVP)", "40 COVERED (MVP)")
        self.assertDetected(r"summary .* does not match table")

    def test_classification_contradiction(self):
        self.edit("docs/architecture/MASTER_SPEC_RECONCILIATION.md",
                  "| PB-30 | Custom infrastructure scenarios | B2 | BR-09 | FR-103, FR-036 | scenarios, eng.temporal | 0005 | 1 | AC-1.23 | F3 | – | COVERED (MVP) |",
                  "| PB-30 | Custom infrastructure scenarios | B2 | BR-09 | FR-103, FR-036 | scenarios, eng.temporal | 0005 | 1, 5 | AC-1.23 | F3 | – | DEFERRED (Inc 5) |")
        self.assertDetected(r"classification: capability #13 is CORE MVP but PB-30 is DEFERRED")

    def test_pb_row_with_undefined_reference(self):
        self.edit("docs/architecture/MASTER_SPEC_RECONCILIATION.md", "| PB-60 | Workbench: scenario replay | B3 | BR-10 | FR-119 |",
                  "| PB-60 | Workbench: scenario replay | B3 | BR-10 | FR-999 |")
        self.assertDetected(r"PB-60: undefined FR-999")

    def _blank_record(self, d):
        p = self.root / "docs/reviews/PRODUCT_OWNER_DECISIONS.md"
        text = p.read_text(encoding="utf-8")
        head, record = text.split("## 3.", 1)
        record, n = re.subn(rf"^\| {d} \|[^\n]*$", f"| {d} | | | | |", record, flags=re.M)
        self.assertEqual(n, 1, f"record row for {d} missing")
        p.write_text(head + "## 3." + record, encoding="utf-8")

    def test_d01_cannot_close_without_specification_or_record(self):
        self._blank_record("D-01")
        self.assertDetected(r"D-01 must be BLOCKED")

    def test_d01_record_needs_decider_and_date(self):
        p = self.root / "docs/reviews/PRODUCT_OWNER_DECISIONS.md"
        text = p.read_text(encoding="utf-8")
        head, record = text.split("## 3.", 1)
        record = re.sub(r"^(\| D-01 \|[^|]*\|)[^|]*\|[^|]*\|", r"\1 | |", record, flags=re.M)
        p.write_text(head + "## 3." + record, encoding="utf-8")
        self.assertDetected(r"D-01 must be BLOCKED")

    def test_unrecorded_approval_is_detected(self):  # GOV-01
        self._blank_record("D-06")
        self.assertDetected(r"FEATURE_DECISIONS.md: shows D-06 as approved without an owner decision record")

    def test_unrecorded_approved_classification_is_detected(self):  # GOV-01
        self._blank_record("D-08")
        self.assertDetected(r"shows D-08 as approved without an owner decision record")

    def test_conditional_decision_promoted_without_record_is_detected(self):  # GOV-01
        self._blank_record("D-13")
        self.edit("docs/reviews/PRODUCT_OWNER_DECISIONS.md", "| D-13 | Risk-acceptance policy | As proposed | CONDITIONAL",
                  "| D-13 | Risk-acceptance policy | As proposed | APPROVED")
        self.assertDetected(r"shows D-13 as approved without an owner decision record")

if __name__ == "__main__":
    unittest.main()
