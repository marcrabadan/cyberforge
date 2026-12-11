# Phase 3.3: independent re-verification of the Phase 3.2 corrections

**Recommendation: ACCEPT** the corrections for ACC-01 to ACC-07 on PR #9 at
`fbbc3280f3049ca4f7d2044bf73748bcd614fc63`. The five P1 counterexamples and the two P2s from the
[Phase 3.2 acceptance review](https://github.com/marcrabadan/cyberforge/pull/10) no longer
reproduce. Each closure test that review named passes on memory, SQLite and PostgreSQL where it
applies. This report is a recommendation. The repository owner decides on the merge of #9 and on
entry to Project Phase 4.

The reviewer is Claude (Anthropic), working from a fresh clone. Codex wrote the six correction
commits. The reviewer did not write or change any of them. The expected outcomes below were written
by hand from the Phase 3.2 matrix before the probes ran. None of them was computed by the model
under test.

## Scope

- Reviewed range: `75660875..fbbc3280`, six commits, 24 files. It covers the diagnostic models
  (`verdict`, `fencing`, `kernel`, `authz`, `inventory`), the fixtures, the dependency resolution
  and the documentation.
- Measured against the "independent closure test" column of
  [FINDINGS_ACCEPTANCE_MATRIX.md](../phase-3-acceptance/FINDINGS_ACCEPTANCE_MATRIX.md) for
  ACC-01 to ACC-07, and against the Phase 4 entry gate in
  [IMPLEMENTATION_ROADMAP.md](../../roadmap/IMPLEMENTATION_ROADMAP.md).
- Not re-reviewed: findings that Phase 3.2 already disposed of as verified, deferred or accepted
  with conditions (NET-01, DATA-01, DATA-02, DATA-03, DOM-01, DOM-03, SEC-02, SEC-03, REL-01,
  GOV-01, A, B). The probes did not touch them. The full suite still passes over them.

## Environment

- Python 3.12 in a fresh virtual environment, installed with `pip install -r requirements.txt` only.
  The new `-c requirements-constraints.txt` pin applies. The resolution includes FastAPI 0.165.1,
  Starlette 1.10.0, OpenTelemetry API/SDK 1.45.3, uvicorn 0.55.0 and psycopg 3.3.9.
  `pip check` reports no broken requirements.
- PostgreSQL 16, local, with the same role, database and password as the CI service.

## Results

| Check | Result |
|---|---|
| Full suite, no database URL | 234 run, OK, 27 skipped (the skips need PostgreSQL) |
| Full suite with `CYBERFORGE_DATABASE_URL` | **234 run, 0 failed, 0 skipped** |
| CI PostgreSQL steps (`test_postgres`, `test_migrate`, `test_production_postgres`, `test_p31_*`) | 1, 1, 1 and 91 tests, all OK |
| API import, live HTTP smoke (`scripts/smoke.py`) | PASS |
| Load check (20 users × 3 requests) | 0 errors, p95 85 ms (threshold 2000 ms) |
| Independent probes, [independent_probes.py](independent_probes.py) | **89 of 89 pass**, [output](probe-output.txt) |
| Concurrent ownership collision (ACC-05) | 200 trials × 16 principals racing one job ID: exactly one binding each time |
| CI on `fbbc328` | test, dependency-audit, protocol-lab and kubernetes-isolation all succeeded |

## Disposition per counterexample

| ID | Phase 3.2 | Independent closure evidence | Disposition |
|---|---|---|---|
| ACC-01 · P1 | Unproven `NOT_APPLICABLE` sealed `PASS/0` | On all three backends, unproved NA plus PASS gives `INCOMPLETE/3`. So does Codex's two-gating-check variant. An invented proof, or a proof that differs from the planned text, is rejected. A proof that matches the sealed plan gives `PASS/0`. All-inapplicable gating gives `INCOMPLETE/3`. The proof lives in the sealed plan and in the stored result row. T22 now expects `INCOMPLETE/3`, as the contract requires. | **VERIFIED — CORRECTED** |
| ACC-02 · P1 | Malformed coverage sealed `PASS/0`; an empty list raised `IndexError` | On all three backends, each of `[0,0]`, `[2,1]`, `[-1,-1]`, `["1","1"]`, `[]`, booleans, floats, a mismatched total, a 3-tuple, a string and `None` gives a controlled rejection or a non-success result. None of them gives PASS. Partial `[1,2]` gives `INCOMPLETE/3` and complete `[2,2]` gives `PASS/0`. A stored row edited behind the model to `evaluated > total` seals as `INCOMPLETE` on SQLite and PostgreSQL. | **VERIFIED — CORRECTED** |
| ACC-03 · P1 | Corrupted warm cache hid the outage | Cold run: UP, DOWN at t=10, UP at t=20. Warm runs where the cached FAIL is replaced by `"BOGUS"`, `None`, `"fail"` or `0` reproduce the outage exactly. So do legacy bare-string cache entries and an envelope with the wrong engine. Invalid entries are logged, deleted and recomputed. | **VERIFIED — CORRECTED** |
| ACC-04 · P1 | All-`UNKNOWN` single-provider path stayed `UP` | All-UNKNOWN gives `UNKNOWN`. All-NOT_EVALUATED and all-NOT_APPLICABLE give `NOT_EVALUATED`. No answer before the deadline gives `NOT_EVALUATED`. A forward flow PASS with the return flow UNKNOWN is not `UP`. With redundant providers and quorum 1, one proven provider gives `UP`. With quorum 2 and one unknown provider, the result is `UNKNOWN`. | **VERIFIED — CORRECTED** |
| ACC-05 · P1 | Duplicate job ID rebound ownership | Reuse of a job ID by another principal is denied, in the same workspace or another one. The stored binding is unchanged afterwards. An identical replay is idempotent. A finished job is not reset. Another job cannot overwrite an existing artifact, and the artifact keeps its workspace and job. The concurrent race leaves exactly one winner. | **VERIFIED — CORRECTED** (diagnostic model; E09 is still required before shared operation, as stated in Phase 3.2) |
| ACC-06 · P2 | Duplicate records across complete-looking pages proposed removal of B | Pages A/A, pages A/B with items A/A, and pages A/A with items A/B all give `PARTIAL` with zero removals. So does a page from another snapshot, and a tombstone from another source is ignored. Control: a genuine complete A-only snapshot still proposes removing B. | **VERIFIED — CORRECTED** |
| ACC-07 · P2 | Clean install errored 20 API tests (FastAPI × OpenTelemetry) | A clean install from `requirements.txt` resolves through the constraints file. The full suite passes with and without PostgreSQL, and the live smoke and load check pass. Both Dockerfiles copy the constraints file. | **VERIFIED — CORRECTED** for source installs. Image identity and scan: see limits |

With ACC-01 and ACC-02 closed, Codex thread C ("malformed verdicts") also meets the wider coverage
criterion, which the Phase 3.2 review left NOT RESOLVED.

## Non-blocking observations

1. **Check-level inapplicability is still asserted text.** A gating check with no questions and a
   non-empty `not_applicable_proof` counts as `NOT_APPLICABLE`. The proof is sealed in the plan, but
   its content is not checked. This is acceptable for synthetic Phase 4. The product validation
   envelope should verify it.
2. **An authoritative empty snapshot proposes removing its whole scope.** A complete collection
   that declares `total 0` proposes deleting every existing asset in that scope. This follows the
   contract, and the result is a proposal, not a deletion. Before absence-based removal ships, add a
   mass-removal threshold or a required confirmation.
3. **The cache trusts a well-formed answer with a matching identity.** This is by design. A valid
   but wrong cached verdict is a cache-integrity question for E03/E06, not a validation gap.
4. **The GitHub record is behind the code.** Five review threads on #9 are still open. They cover
   ACC-01, ACC-03, ACC-04 and ACC-05 (four Codex P2s) and C. PR #10 is still open against the
   remediation branch. After the owner decides, resolve those threads and merge or close #10, so the
   Phase 3.2 record lands with #9.

## Limits of this verification

- No container image was built or scanned, because this environment has no Docker. The REL-01 and
  ACC-07 image conditions still rest on CI's exact-head jobs. Before promotion, rebuild the image
  and verify the raw image identity.
- The Chromium end-to-end test and the Keycloak SSO steps were not run locally. CI reports them as
  part of the successful `test` job.
- All verification uses the diagnostic reference models and synthetic fixtures. As the roadmap
  states, a contract becomes verified on the product only when its E-experiment passes on product
  code.

## Effect on the Phase 4 entry gate

Phase 3.2 blocked integrated Phase 4 on ENG-01, SIM-01, SEC-01 (for shared paths) and C. Their
remaining counterexamples (ACC-01 to ACC-05) are now closed in the diagnostic models. No other
Phase 4 blocker was found. The gates for later stages (SEC-02, SEC-03, DATA-03, SEC-04 and image
promotion) are unchanged.
