# Project Phase 3.1 diagnostic fixtures

Small executable models of the corrected contracts in
[`docs/reviews/phase-3-remediation/CORRECTED_CONTRACTS.md`](../../docs/reviews/phase-3-remediation/CORRECTED_CONTRACTS.md).
They exist to falsify or support a contract on the Phase 3 counterexamples. They are **not** the
product implementation, **not** the Project Phase 4 proof of concept and **not** a simulator.

| Brief # | Contract demonstrated | Finding | Model | Test | Hand-written oracle |
|---|---|---|---|---|---|
| 1 | Cancellation cannot produce two terminal verdicts | ENG-01 | `verdict.py`, `fencing.py` | `test_p31_verdict_and_fencing.py` | `verdict_truth_table.json` (T05, T06, T21) and SQL races |
| 2 | Missing gating results cannot produce PASS | ENG-01 | `verdict.py` | same | `verdict_truth_table.json` (T07, T12, T13, T16, T19) |
| 3 | A transit-only change includes all relevant required flows | NET-01 | `scope.py` | `test_p31_network_and_simulation.py` | `flow_scope_cases.json` |
| 4 | A simulated link failure invalidates outdated connectivity results | SIM-01 | `kernel.py` | same | `simulation_timelines.json` |
| 5 | A late worker result cannot overwrite a newer authoritative result | DATA-02, SIM-01 | `fencing.py`, `kernel.py` | both files above | stated in the tests |
| 6 | Replay produces equivalent causal results | SIM-01 | `kernel.py` | `test_p31_network_and_simulation.py` | `simulation_timelines.json` |
| 7 | A partial import cannot automatically delete infrastructure | DOM-02 | `inventory.py` | `test_p31_domain.py` | `inventory_cases.json` |
| 8 | Identical device names from different sources remain distinguishable | DOM-01 | `inventory.py` | same | `inventory_cases.json` |
| 9 | Hardware replacement preserves logical and historical identity | DOM-01 | `inventory.py` | same | `inventory_cases.json` |
| 10 | Installed kernel versions are distinguished from active kernel versions | DOM-03 | `inventory.py` | same | `inventory_cases.json` |
| 11 | Unauthorized workspace operations cannot disclose or publish foreign results | SEC-01 | `authz.py` | `test_p31_security_and_storage.py` | `authorization_matrix.json` |
| 12 | Concurrent storage operations cannot invalidate pinned artifacts | DATA-01 | `storage.py` | same | stated in the tests |
| 13 | Redaction implementations produce consistent canonical tokens | SEC-04 | `redaction.py` | same | `redaction_vectors.json` (OpenSSL + coreutils, and the Phase 3 reviewer's vector) |
| — | Restored audit prefix detected against an independent checkpoint | SEC-03 | `audit.py` | same | stated in the test |

Where the review supplied a counterexample, a test also runs the refuted Phase 2 rule
(`legacy_selector`, `naive_manifest_cache_run`, `TenantSharedNaiveStore`,
`naive_package_exposure`, the 26-character slice token) and shows it fails. That shows the test can
tell the two designs apart.

```bash
python -m unittest discover -s tests -p 'test_p31_*.py' -v
# The SQL fencing cases also run on PostgreSQL when a disposable database is configured:
CYBERFORGE_DATABASE_URL=postgresql://user@host:5432/db python -m unittest discover -s tests -p 'test_p31_*.py' -v
```

**Oracle independence.** Expected values were written by hand from the contract text before the
models ran, or computed with a different toolchain (SEC-04). When a test and its fixture disagreed,
the disagreement was investigated. One test was wrong (its "forged" audit history equalled the
original) and was corrected. No fixture value was edited to match model output.
