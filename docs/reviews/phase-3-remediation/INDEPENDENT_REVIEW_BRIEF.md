# Independent review brief: Project Phase 3.1 remediation

**For:** an independent architecture reviewer who was not the author of the Project Phase 3.1
changes.

**Purpose:** decide, finding by finding, whether each correction resolves the defect reported in
[ARCHITECTURAL_FINDINGS](../phase-3/ARCHITECTURAL_FINDINGS.md). Then decide whether independent
checkpoint 1 of the [REMEDIATION_PLAN](../phase-3/REMEDIATION_PLAN.md) is met.

The author claims statuses in [REMEDIATION_REGISTER](REMEDIATION_REGISTER.md). Only you can close a
finding.

## What changed

| Area | Where |
|---|---|
| Normative corrections | SIMULATION_FIDELITY §5.2 – §5.2.3; SIMULATION_ENGINE §5, §5.2, §11, §12; CHANGE_VALIDATION §1.2, §3, §4.2, §4.4; TARGET_ARCHITECTURE §6 – §6.5, §11; INFRASTRUCTURE_DOMAIN_MODEL §3.0, §3.2.1; SECURITY_AND_ISOLATION §3.1, §4.1 – §4.3, §5.1; MIGRATION_STRATEGY §3.1, §7 |
| ADRs (all still Proposed) | 0001, 0002, 0003, 0005, 0006, 0011, 0014: "Revised: Project Phase 3.1" plus a revision paragraph in Decision |
| Acceptance criteria | AC-1.45 – AC-1.54, AC-2.29, AC-O.14 – AC-O.17; traceability rows extended |
| Decision statuses | adr/README register, PRODUCT_OWNER_DECISIONS §1, FEATURE_DECISIONS; checker rule 11 |
| Diagnostics | `diagnostics/phase3_1/` (reference models), `tests/fixtures/phase3_1/` (oracles), `tests/test_p31_*.py` |
| CI | Image evidence step and artifact (REL-01); p31 tests in the PostgreSQL step. Gate and thresholds unchanged. |
| REL-01 product change (`6d67909`) | SQLite removed from the production image: `Dockerfile`, `security/install_runtime_libs.sh`, `security/build_backports.sh` (deleted), `scripts/verify_image.sh`, `scripts/image_evidence.sh`, Helm chart (`databaseSecret` required), `scripts/run.sh`, `cyberforge/store.py`, `migrate.py`, `service_lab.py`, `settings.py`, `tests/test_sqlite_optional.py` |
| History | Project Phase 2 rules are kept in the specifications and marked superseded. `docs/reviews/phase-3/` is unchanged. |

## Suggested procedure

1. **Derive before you read the models.**
   - For each fixture file in `tests/fixtures/phase3_1/`, read only the contract text named in
     [CORRECTED_CONTRACTS](CORRECTED_CONTRACTS.md) and the case inputs.
   - Write down your expected outputs.
   - Then compare them with the fixture's `expect` fields.
   - A disagreement is either a fixture error or an ambiguity in the contract. Both are findings.
2. **Check that the counterexamples are reproduced.** Each test that reproduces a Project Phase 3
   counterexample runs the *old* rule and asserts the reported failure:
   - `legacy_selector`
   - `naive_manifest_cache_run`
   - `TenantSharedNaiveStore`
   - `naive_package_exposure`
   - the Phase-2 token
   - the Phase-2 verdict rule in the ENG-01 mutation check, recorded in VERIFICATION_EVIDENCE §2

   Confirm that each test distinguishes the two designs.
3. **Run the tests.**
   ```bash
   python -m unittest discover -s tests -p 'test_p31_*.py' -v
   CYBERFORGE_DATABASE_URL=postgresql://user@host:5432/disposable_db \
     python -m unittest discover -s tests -p 'test_p31_*.py' -v
   python scripts/check_architecture_docs.py
   ```
4. **Recompute the SEC-04 vectors** with your own tool. For example:
   ```bash
   printf 'cf-redact-v1\0%s\0%s' psk phase3-fixture | openssl dgst -sha256 -mac HMAC \
     -macopt hexkey:000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f -binary \
     | head -c 16 | base32 | tr -d '='      # expect 2JHZ2MMO2CDQQEETRYT66KTLAY
   ```
5. **REL-01.**
   - Open the `image-evidence` and `container-scan` artifacts of run 47207728139 (`6d67909`).
   - Check that the `image_id` equals the ID that the scan summary prints (`sha256:d5744925…`).
   - Check that the image contains no SQLite package, library, Python module or executable, and that
     the gate configuration in `.github/workflows/ci.yml` is unchanged from `main`.
   - Check that SQLite was removed through apk (the package database matches the files), not by
     deleting files behind the scanner's back.
   - The earlier "vulnerable code not present" evidence (VERIFICATION_EVIDENCE §4) is now history.

   This review does not decide D-14: the security owner does.

## Project Phase 3.2 focused acceptance review

The three Codex findings on `diagnostics/phase3_1/fencing.py` were corrected in `b8f22ec`
(REMEDIATION_REGISTER, "Project Phase 3.2: Codex review corrections"). Suggested checks:
1. From TARGET_ARCHITECTURE §6.2 and SIMULATION_FIDELITY §5.2 alone, state the expected outcome of
   each case in `tests/test_p31_fencing_regressions.py` before reading the model.
2. Confirm that every operation in `fencing.py` that locks both a run and a job takes the run first.
3. Run the regressions on PostgreSQL:
   `CYBERFORGE_DATABASE_URL=… python -m unittest -v tests.test_p31_fencing_regressions`.
4. Try a schedule the tests do not cover, for example publication against worker-initiated
   `ERROR`, or two publishers of different questions racing a seal.

## Questions the author wants challenged

1. **ENG-01:**
   - Is "cancelled" correctly ranked below a witnessed gating FAIL and above missing results?
   - Is ERROR correctly ranked above FAIL? A FAIL witness may be valid even if sealing later fails.
2. **NET-01:** is "every declared flow" too broad, so that large changes routinely end
   `INCOMPLETE`? Is a superset proof format needed already in Project Phase 4?
3. **SIM-01:**
   - Does the overlay need to include anything besides kernel-owned facts?
   - Examples: assumption overrides injected mid-run, or engine-derived HA state.
4. **DATA-01:** is "destructive GC disabled" an acceptable resolution for Project Phase 4, given
   that storage then grows without collection?
5. **DATA-02:** outbox delivery is at-least-once, and recipients must deduplicate by effect ID. Is
   that acceptable for webhooks?
6. **SEC-01:** is re-checking at claim, publication and access enough, or is a check also needed
   between engine calls inside a long job?
7. **SEC-02 / SEC-03:** are the conditional statuses honest, or should they be DEFERRED WITH
   EXPLICIT GATE?
8. **GOV-01:** are the reclassifications (notably D-04 → REQUIRES EXPERIMENTAL EVIDENCE and
   D-12 / D-13 → CONDITIONAL) faithful to the review's decision matrix?

## Known weaknesses of this submission

- The same author wrote the contracts, the models and the oracles (REMAINING_RISKS R1).
- No contract is verified on product code.
- DATA-03 and SEC-02 have no executable evidence.
- The REL-01 artifact files could not be downloaded by the author. Their content was read from CI
  logs. The 23 scan matches below High were not triaged.
- The REL-01 correction was implemented at the repository owner's request in the authoring session.
- The owner decisions in PRODUCT_OWNER_DECISIONS §3 were given as answers in the authoring session and
  written down by the author. A reviewer may ask the owner to confirm them in a PR review comment.
- The repository's architecture checker proves structural consistency only.

## Out of scope for this review

The following are out of scope:
- approving ADRs or Product Owner decisions (owner decisions are recorded; ADRs stay Proposed)
- authorizing Project Phase 4, customer data or production use

Record your outcome per finding with the vocabulary used in the Project Phase 3 review.
