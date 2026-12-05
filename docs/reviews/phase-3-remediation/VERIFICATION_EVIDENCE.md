# Verification evidence (Project Phase 3.1)

This file records results that were actually observed, with the commit, run and environment that
produced each one. A check that could not be run is listed as not run, with the reason. Nothing is
inferred from a check that did not run.

Base: `main` at `7f136ed7a7760035356536b8419293a2bfce749b`. Branch:
`architecture/phase-3-remediation`. The pull request's own CI run is listed in the pull request; the
newest results at the time of writing are in §5.

## 1. Environments

| Environment | Details |
|---|---|
| Local (authoring container) | Linux; Python 3.12.3 (venv from `requirements.txt`); PostgreSQL 16.15, disposable, `127.0.0.1:55432`; OpenSSL 3.0.13; GNU coreutils 9.4; Node v22.23.5; Docker daemon available but cannot build the Dockerfile (§6); no `helm`, no `k3d` |
| GitHub Actions | `ubuntu-24.04`, Python 3.12.16, `postgres:16` service, workflow `.github/workflows/ci.yml` |

## 2. Diagnostic fixtures (`tests/test_p31_*.py`)

| Run | Where | Result |
|---|---|---|
| p31 tests, SQLite only | Local, branch head before this file | 44 tests; the 6 PostgreSQL fencing cases skip without `CYBERFORGE_DATABASE_URL` |
| p31 tests, PostgreSQL 16.15 | Local | **44 tests OK**, PostgreSQL cases included |
| p31 tests, PostgreSQL 16 | CI run 47186978692 (`1dbc0c3`), step "PostgreSQL tests" | **43 tests OK** (the superseded-rule test was added after `1dbc0c3`) |

The superseded rules were run against the same fixtures and fail as the review reported:
- **ENG-01 (`SupersededRuleTest`).** The Project Phase 2 aggregate differs from the corrected rule on
  T05, T07, T12, T13, T17, T18, T19, T20 and T21. Of these, T05, T07, T12, T13, T20 and T21 are false
  `PASS`. The old outputs were derived by hand first; the test asserts both the old outputs and the
  difference set.
- **NET-01.** `legacy_selector` omits F1 in N3.
- **SIM-01.** `naive_manifest_cache_run` gives `UP` for [0, 30) where the oracle says `DOWN` for
  [10, 20).
- **DATA-01.** `TenantSharedNaiveStore` loses a bound object.
- **DOM-03.** `naive_package_exposure` reports `REMEDIATED` for H1 and H3.
- **SEC-04.** The Project Phase 2 26-character slice token `…KTLAZ` is rejected by the canonical
  parser.

SEC-04 vectors were computed with OpenSSL 3.0.13 and coreutils `base32`, not with Python. V1
(`2JHZ2MMO2CDQQEETRYT66KTLAY`) equals the value in ARCHITECTURAL_FINDINGS SEC-04.

**Oracle discipline.** One test error was found and fixed: the "forged" audit history was equal to
the original. One fixture typo was fixed: the hex of V4's UTF-8 secret, checked against `printf`
output. No expected value was changed to match model output.

## 2a. Project Phase 3.2 corrections (`b8f22ec`, Codex review of PR #9)

**Reproduction on the unfixed model** (`fencing.py` and `verdict.py` at `02d38db`, SQLite):

| Finding | Observed before the fix |
|---|---|
| Job-to-run binding | `publish_result('job-A', 1, 'B', 'g1', 'PASS')` → `accepted`; `seal('B', COMPLETED, 'job-A', 1)` → `PASS`, although B's job was never claimed |
| Malformed verdict | `publish_result(…, 'g1', 'TYPO')` → `accepted`; seal → `COMPLETED`, `PASS`, exit 0 |
| Lock order | `PostgresLockOrderTest.test_superseded_lock_order_deadlocks`: job-then-run against run-then-jobs → PostgreSQL `DeadlockDetected` |
| `kernel.py` (analogous) | every engine answer `TYPO` → epochs t = 0, 10, 20 all `UP` |
| `authz.py` (analogous) | a W2 job publishing `art-x` replaced W1's artifact; W1's editor was then denied |

**After the fix:**

| Run | Where | Result |
|---|---|---|
| `tests/test_p31_*.py` | Local, SQLite | **76 tests OK** (20 PostgreSQL-only skipped) |
| `tests/test_p31_*.py` | Local, PostgreSQL 16.15 | **76 tests OK, 0 skipped** |
| `tests/test_p31_fencing_regressions.py` | Local, PostgreSQL 16.15, three consecutive runs | 32 tests OK each time |
| Full suite | Local, SQLite | **219 tests OK** (23 skipped) |
| Full suite | Local, PostgreSQL 16.15, fresh schema | **219 tests OK, 0 skipped** |
| `scripts/check_architecture_docs.py` | Local | OK |

GitHub Actions for `b8f22ec`: see §5.

## 3. Repository test suite and documentation checks

| Check | Where | Result |
|---|---|---|
| `python -m unittest discover -s tests` | Local, SQLite | 179 tests OK, 9 skipped (PostgreSQL-only cases) |
| Same, with `CYBERFORGE_DATABASE_URL` | Local, PostgreSQL 16.15, fresh schema | **179 tests OK, 0 skipped** |
| Same | CI 47186978692 (`1dbc0c3`, 176 tests at that commit) | OK, 9 skipped; PostgreSQL step OK |
| Same, after SQLite removal (`6d67909`) | Local, SQLite and PostgreSQL 16.15 (fresh schema) | **185 tests OK** (9 skipped on SQLite; 0 skipped on PostgreSQL), including 6 in `test_sqlite_optional.py` |
| Same | CI 47207728139 (`6d67909`) | 185 tests OK, 9 skipped; PostgreSQL step OK (44 p31 tests) |
| `python3 scripts/check_architecture_docs.py` | Local, every commit | `OK` (42 documents, 124 requirements, 160 acceptance criteria, 66 brief requirements, 15 ADRs) |
| Checker mutation tests (`tests/test_architecture_docs.py`) | Local | 20 OK, including two new GOV-01 rules |
| Same, after recording the owner decisions (2026-12-03) | Local, SQLite and PostgreSQL 16.15 | Full suite **187 tests OK** on both; checker mutation tests 22 OK (rule 10 accepts a non-BLOCKED D-01 only with a complete owner record; blanking any approved decision's record is detected) |

Note on a local re-run. Running the full suite twice against the **same** local PostgreSQL database
fails `test_store.StoreTest.test_persistence_and_rollback` with a duplicate key on project `one`.
That test is not idempotent against a persistent database. After the schema was reset, the suite
passed. CI uses a fresh service container, and nothing in this branch changed that test.

The documentation checker globs `docs/reviews/*.md` (immediate children). It therefore does not
check this directory; links here were checked by hand.

## 4. REL-01 image evidence (same image ID for build, runtime, evidence, SBOM and scan)

| Item | Main `7f136ed`, run 47181547288 | Branch `1dbc0c3`, run 47186978692 |
|---|---|---|
| Image ID (build step) | `sha256:f03ab8812ea029b7a6f309d6d36015879ae881666486df73e4027a6623cb2fe4` | `sha256:87c7699cf464fe0074ad478a44950ff722e48306832d02a36255b73abe28628c` |
| Runtime smoke (`verify_image.sh`) | success | success |
| Image evidence step | (step did not exist) | success; `image_id` = the build ID above; platform `linux/amd64` |
| SBOM | success | success; artifact `cyberforge_ci.spdx.json` sha256 `d4e82584ae5d584393d0a6271cf89d962a6afe541d9dd2bdf71079b056a827a7` |
| Scanner read digest | `sha256:f03ab881…` | `sha256:87c7699c…` (Grype log "completed image read digest") |
| Scan summary `scanned image_id` | (line did not exist) | `sha256:87c7699c…` |
| Scanner | Grype 0.122.1, DB v6.1.10 | Grype 0.122.1, DB v6.1.10 (`2026-12-03T00:28:24Z` build) |
| Blocking findings | `CVE-2026-119586 sqlite-libs 3.54.1-r100 High` (no fix) | **identical, only finding** |
| Scan step | failure (gate) | **failure (gate)**; threshold `high`, `only-fixed: false`, unchanged |
| Artifacts | — | `image-evidence` sha256 `2ef636bd524cb9d437ef92733273ee2f54320763de0ffcd1e195eada497128e8`; `container-scan` sha256 `76ff319a24f9caf6f456438e1d539299947fb9210b249b1fdaea914b18c8bb2c` |

The image evidence recorded inside image `sha256:87c7699c…` (from the job log) shows:
- installed package `sqlite-libs-3.54.1-r100`, which contains only `usr/lib/libsqlite3.so.0` and
  `usr/lib/libsqlite3.so.3.54.1`
- no `sqlite3` executable anywhere
- Python `_sqlite3` (sha256 `c969cf81…`) linked to `/usr/lib/libsqlite3.so.0`, loaded SQLite version
  3.54.1
- `libsqlite3.so.3.54.1` sha256 `b9201458da4e3cd608014f623df38891dece140597fbd6dcd7ec843e0c7415c3`,
  1,664,912 bytes, **no** recovery-extension markers (`sqlite_dbdata`, `recover_methods`,
  `CREATE TABLE recovery.`, `lost_and_found`)

For comparison, the vendor CLI binary from Alpine edge contains all four markers. The full vendor
comparison is in `docs/security-backports.md`.

**What this evidence shows.** The scanned artifact does not ship the CLI. Its library does not
contain the strings of the vulnerable recovery code.

**What it does not show.** That the CVE cannot be reached by any path. A marker scan is string-based
evidence, not a proof. The vulnerable code paths were identified from the advisory text, because the
upstream check-in was not reachable from here.

The gate was not changed, and no VEX, ignore rule or exception was added.

## 4a. REL-01 after SQLite removal (`6d67909`)

The production image no longer contains SQLite (REMEDIATION_REGISTER, REL-01). Results from pull
request run 47207728139, job 144616452644; push run 47207717962 has the same job results.

| Item | Result |
|---|---|
| Build (`docker build --pull`) | success; `install_runtime_libs.sh` logs `Purging sqlite-libs (3.53.4-r0)` and `PASS: loaded OpenSSL 3.5.10 1 Dec 2026 and no SQLite`; image ID `sha256:d574492516cf88af5b7b96861301ced54192f93d26976fbcd4a28eea5d32cba9` |
| Runtime (`verify_image.sh`) | success: non-root, CA trust, OpenSSL 3.5.10, `import sqlite3` fails, no SQLite file; start without `CYBERFORGE_DATABASE_URL` refused with a clear reason; HTTP smoke test against disposable `postgres:16` |
| Image evidence | success; `image_id` = the build ID; platform `linux/amd64`; "no SQLite package and no sqlite3 executable", "python sqlite3 module: absent", "no SQLite module, library or file in the image" |
| SBOM | success; artifact `cyberforge_ci.spdx.json` sha256 `0609a1caab8c09a987b5839c77ab1c3077a5ecb30a698b0d959d61d207c336c9` |
| Scanner read digest | `sha256:d5744925…` (Grype "completed image read digest") |
| Scan summary `scanned image_id` | `sha256:d5744925…` |
| Scanner | Grype 0.122.1, DB v6.1.10 (built `2026-12-03T06:27:31Z`) |
| Scan step | **success**. Threshold `high`, `only-fixed: false`, `fail-build: true`, unchanged. Grype: "found 23 vulnerability matches across 99 packages"; the summary step lists no High or Critical match |
| Artifacts | `image-evidence` sha256 `c0377740063db704362d9014c850625bdba63e03797e5dda73683bd4912bc8ca`; `container-scan` sha256 `62cbbb8052628627aac315049e358dc38dd7612f4cc16fc6d1d9a82056ad3102` |

The 23 matches below High were not triaged; the scan artifact could not be downloaded from the
authoring environment. No ignore rule, VEX or exception exists in the repository.

Before the push, the same Dockerfile steps were reproduced locally on `python:3.12.16-alpine3.23`
(image assembled step by step with `docker commit`, because `docker build` cannot reach the package
mirrors through the authoring proxy). `scripts/image_evidence.sh` and `scripts/verify_image.sh`
passed on it. That local image is not the image of record; the CI image above is.

## 5. CI jobs

| Run (commit) | test | dependency-audit | protocol-lab | kubernetes-isolation |
|---|---|---|---|---|
| 47181547288 (`7f136ed`, main baseline) | failure: image scan only (D-14) | success | success | success |
| 47186978692 (`1dbc0c3`, branch) | **failure: image scan only (D-14)**; steps 1 – 30 success, including unit, PostgreSQL, backup/restore, HTTP smoke, Chromium E2E, Keycloak SSO, `node --check`, `helm template` / `helm lint`, production chart guardrails, build, runtime smoke, image evidence, SBOM | success | success | success |
| 47188342171 (`d696fe6`, pull request #9) | **failure: image scan only (D-14)**; 179 unit tests and 44 p31 PostgreSQL tests OK; image `sha256:60194617dd68f1df5ccab5c621b5a6627f8153c5089af65d19989e630243f535` identical in build, image evidence, scanner read and scan summary; artifacts `image-evidence` `sha256:2b743ddd…`, `container-scan` `sha256:147a25fa…`, SBOM `sha256:997a925a…` | success | success | success |
| 47188508601 (`dc16346`, pull request #9) | failure: image scan only (D-14) | success | success | success |
| 47207728139 (`6d67909`, pull request #9) | **success**, all 33 steps, including the unchanged image scan (§4a) | success | success | success |
| 47207717962 (`6d67909`, push) | success | success | success | success |
| 47223487161 / 47223478793 (`b8f22ec`, pull request / push) | success | success | success | success |
| 47223606032 (`4af8ab9`, pull request #9) | **success**; unit 219 tests OK (23 skipped); PostgreSQL step: p31 76 tests OK, including every `PostgresBindingTest`, `PostgresVerdictTest` and `PostgresLockOrderTest` case (the service log's `deadlock detected` is the expected reproduction of the superseded order); build, runtime smoke, image evidence ("no SQLite"), SBOM and the unchanged scan pass on image `sha256:1002c3b5…` | success | success | success |
| 47223597741 (`4af8ab9`, push) | success | success | success | success |

`libsqlite3.so.3.54.1` has the same sha256 (`b9201458…`) and no recovery markers in the images of
runs 47186978692 and 47188342171, so the backport build is reproducible across runs.

Up to `dc16346`, the `test` job's only failing step on every run was "Scan image for high and
critical vulnerabilities", and CI was red. From `6d67909`, with SQLite removed from the image, every
job succeeds with the gate unchanged.

## 6. Local checks

| Check | Result |
|---|---|
| `pip-audit -r requirements.txt` | No known vulnerabilities found |
| `bash -n scripts/run.sh scripts/down.sh scripts/image_evidence.sh` | OK |
| `node --check cyberforge/static/*.js` | OK (8 files) |
| `scripts/image_evidence.sh` on `python:3.12.16-alpine3.23` | PASS (vendor `sqlite-libs` 3.53.4; library sha256 `31cb64c4…`; no markers; no CLI) |
| `docker build` of the repository Dockerfile | **Not run successfully.** `apk upgrade` fails: the container does not trust the proxy CA. `sqlite.org`, `distfiles.alpinelinux.org` and the Grype DB hosts return 403. CI is the source of same-image evidence. |
| `helm lint`, `helm template` | **Not run locally** (helm not installed); passed in CI (§5) |
| Kubernetes isolation (`verify_isolation.sh`, k3d) | **Not run locally** (no k3d); CI job |
| Grype scan | **Not run locally** (DB host blocked); CI only |
| SBOM and scan artifact download | **Not possible** (artifact host returns 403); contents taken from job logs; artifact digests from the API |
