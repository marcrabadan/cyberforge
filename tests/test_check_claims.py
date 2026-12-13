"""The forbidden-claims lint (SIMULATION_FIDELITY §8) passes on the repository and catches each rule."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("check_claims", ROOT / "scripts" / "check_claims.py")
lint = importlib.util.module_from_spec(spec); spec.loader.exec_module(lint)

class ClaimsLint(unittest.TestCase):
    def test_repository_has_no_forbidden_claims(self):
        files, problems = lint.check(ROOT)
        self.assertGreater(len(files), 10)
        self.assertEqual(problems, [])

    def test_each_rule_fires_and_negation_is_accepted(self):
        bad = {"digital-twin": "CyberForge is a live digital twin of your network.",
               "dr-verified": "Your DR is verified by the simulation.",
               "compliance": "Projects become compliant with NIS2.",
               "certified": "Results are certified for audits.",
               "composite-score": "The resilience score is 87/100.",
               "network-timing": "The model predicts convergence time after a link failure.",
               "production-efficacy": "Synthetic telemetry proves detection in production."}
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "docs").mkdir()
            (Path(d) / "README.md").write_text("\n".join(bad.values()) + "\nThis is not a compliance assessment and has no resilience score.\n")
            _, problems = lint.check(d)
        self.assertEqual(sorted(p[2] for p in problems), sorted(bad))

if __name__ == "__main__":
    unittest.main()
