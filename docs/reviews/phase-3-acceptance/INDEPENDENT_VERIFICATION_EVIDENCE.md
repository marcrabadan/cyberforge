# Independent verification evidence

**Reviewed source** `75660875a88a6eaeb1d19dc8445b6124e0844ce3`, 2026-12-04. All local commands below used that checkout unless the superseded control is explicitly named. Local reviewers' executions, GitHub's reported runs and unexecuted qualification work have different evidentiary value.

## Revision and review provenance

After `git fetch origin`, `git rev-parse` and `git merge-base` gave base `7f136ed7a7760035356536b8419293a2bfce749b`. The head matched the previously supplied SHA. We compared `refs/pull/9/merge` to the head with `git rev-parse <revision>^{tree}` and `git diff --exit-code <head> <test-merge>`. Both trees were `732c3d70dd71173b0f5e2b83185582150a8e5b55`. The clean review branch was created at the head. The [comparison](https://github.com/marcrabadan/cyberforge/compare/7f136ed7a7760035356536b8419293a2bfce749b...75660875a88a6eaeb1d19dc8445b6124e0844ce3) includes the complete source diff. The path inventory below is also reproducible locally.

Inspection included the Phase 3 verdict, findings, remediation plan, ADR matrix and proof-of-concept cards, all six remediation reports, the normative contracts, ADRs, acceptance criteria, roadmap, live image build/CI scripts, all reference modules and fixtures, regression tests and checker. The project still distinguishes a source/development SQLite option, a PostgreSQL-backed product and diagnostic stores separate from both. The new simulation, worker and workspace reference modules sit under `diagnostics/phase3_1`. They are outside the application copied into the runtime image. [Corrected-contract map](../phase-3-remediation/CORRECTED_CONTRACTS.md) · [Diagnostic scope](../../../diagnostics/phase3_1/README.md) · [Dockerfile](../../../Dockerfile#L12)

GitHub GraphQL reported seven unresolved review conversations at intake, all resolvable by the authenticated repository account. A/B/C were posted against the earlier model. Four subsequent conversations cover missing scoping proof, mutable job binding, warm-cache validation and unknown service state. Only A and B satisfied the closure criteria in this review. [A](https://github.com/marcrabadan/cyberforge/pull/9#discussion_r4790486582) · [B](https://github.com/marcrabadan/cyberforge/pull/9#discussion_r4790486651) · [C](https://github.com/marcrabadan/cyberforge/pull/9#discussion_r4790486668) · [Remaining case IDs and links](FINDINGS_ACCEPTANCE_MATRIX.md#counterexamples-that-change-disposition)

## Local commands and results

Linux x86_64, Debian 13.7, Python 3.12.14, 4 vCPU cgroup quota, 32 GiB memory limit, Docker 29.9.2, PostgreSQL 16.16 in a disposable loopback-only `postgres:16` container, OpenSSL 3.5.7. `python` denotes the project virtual environment. For SQLite runs `CYBERFORGE_DATABASE_URL` was unset and `CYBERFORGE_DB` pointed to a fresh temporary database. PostgreSQL runs set the URL to the disposable database and used separate diagnostic schemas. Counts are pass/fail/skip and overlap across commands.

| Local command or activity | Pass / fail / skip | Observed outcome and limit |
|---|---:|---|
| `python -m unittest discover -s tests -v` with SQLite only | 196 / 0 / 23 | 219 discovered, 16.322 s. Three product PostgreSQL cases and 20 PostgreSQL diagnostic cases skipped in this configuration. |
| Same full command with PostgreSQL available | **219 / 0 / 0** | 26.946 s. Exercises the normal product and diagnostic suites on their selected backends. |
| `python -m unittest discover -s tests -p 'test_p31_*.py' -v` with SQLite only | 56 / 0 / 20 | 7.658 s, PostgreSQL-specific classes skipped. |
| Same diagnostic command with PostgreSQL available | **76 / 0 / 0** | 20.098 s. Real PostgreSQL row locks and SQLite serialization were both exercised. |
| `python -m unittest -v tests.test_p31_fencing_regressions.PostgresBindingTest tests.test_p31_fencing_regressions.PostgresVerdictTest tests.test_p31_fencing_regressions.PostgresLockOrderTest tests.test_postgres tests.test_migrate tests.test_production_postgres` | 17 / 0 / 0 | 10.667 s. Six binding, four verdict, four locking and three product PostgreSQL cases. The source SQLite→PostgreSQL operation is distinct from the proposed DATA-03 legacy architecture migration. |
| `python -m unittest -v tests.test_sqlite_optional tests.test_architecture_docs` | 28 / 0 / 0 | 2.389 s, including optional source SQLite and checker mutation tests. |
| `python scripts/check_architecture_docs.py` | 1 / 0 / 0 command | 42 documents, 124 FRs, 160 ACs, 66 PBs and 15 ADRs. Its glob includes top-level review documents only. It checks structure, links and status consistency. [Checker](../../../scripts/check_architecture_docs.py#L25) |
| `python -m pip check` and `pip-audit -r requirements.txt --cache-dir <temporary-cache>` | 2 / 0 / 0 commands | Dependencies consistent. pip-audit 2.10.1 reported no known vulnerabilities in this Python requirements set. |
| `helm lint helm/cyberforge` and `helm template cyberforge helm/cyberforge` | Lint and six render scenarios met their expected outcomes | Used `alpine/helm:3.19.0`, digest `sha256:aef9b56f64e866207d9591d0abd8f6d767b36aadd12edf68f8a719716d9d29c9`. Default, scheduler, controller and pinned production rendered. Explicitly empty `--set-string databaseSecret=` and unpinned production were rejected. Initial manual expectation about the default was wrong: it supplies `cyberforge-postgres`; the explicit-empty rerun verified the intended guard. [Flags and production checks](../../../.github/workflows/ci.yml#L78) · [Default](../../../helm/cyberforge/values.yaml#L7) |
| `git archive HEAD` into a clean build directory, then `docker build --pull --progress plain --tag cyberforge:p32-7566087 <directory>` | 0 builds / 1 blocked / 0 | The initial run and retry both received HTTP 403 from the Alpine v3.23 package indexes at Dockerfile line 4. Local exact-image runtime, SBOM and scan were consequently unexecuted. |

Kubernetes isolation, the protocol lab, real Keycloak browser SSO and the built-image smoke test were inspected as GitHub job/step results. This review did not execute those cluster/browser/lab scenarios locally. No OrbStack or kind cluster was needed for the diagnostic runs. No Phase 4 engine, customer workload or vendor experiment was run.

## Clean-install reproduction

PR #10 first published four documents on commit `8956e517d513c2e0029d2ccebbd8cf4014f54bb7`. Both its push and PR workflows failed in Python discovery and in `scripts/verify_controller.sh`. Dependency auditing and the protocol lab passed. Within the Kubernetes job the isolation check passed before controller verification failed. The test job stopped before its release-image scanning steps. The GitHub step records and annotations identify the failing commands. Access to the signed job log also returned HTTP 403 on retry, so the precise remote exception and the controller failure's cause remain unconfirmed. [PR workflow](https://github.com/marcrabadan/cyberforge/actions/runs/47394438863) · [Push workflow](https://github.com/marcrabadan/cyberforge/actions/runs/47394338841)

The dependency ranges are shared by both Git revisions. The following independently executed local controls separate the effect of dependency resolution from the four added documents. The fresh `git archive` used for the controls identifies upstream `75660875a88a6eaeb1d19dc8445b6124e0844ce3` via `git get-tar-commit-id`. [Requirements](../../../requirements.txt#L1) · [API test](../../../tests/test_access_correlation.py#L15)

| Source and environment | Command | Passed / failed or errored / skipped |
|---|---|---:|
| Initial #10 review commit, original development environment, SQLite only | `python -m unittest discover -s tests -v` | 196 / 0 / 23 |
| Same commit, new Python 3.12.14 venv, SQLite only | `python -m venv <temp>/ci-venv`, then its Python with `-m pip install -r requirements.txt` and `-m unittest discover -s tests -v` | 176 / 20 / 23 |
| Reviewed #9 archive, same clean venv, SQLite only | Same discovery command | 176 / 20 / 23 |
| Reviewed #9 archive, same clean venv, disposable PostgreSQL 16.16 available | Same discovery command with `CYBERFORGE_DATABASE_URL` set | 199 / 20 / 0 |
| Reviewed #9 archive, same clean venv, SQLite only | `python -m unittest -v tests.test_access_correlation.AccessTest.test_tenants_and_read_only` | 0 / 1 / 0 |
| Reviewed #9 archive, same clean venv, PostgreSQL available | `python -m unittest discover -s tests -p 'test_p31_*.py' -v` | 76 / 0 / 0 |

All twenty local errors have the same terminal exception from the FastAPI ASGI telemetry path invoking `get_logger` with three positional arguments. The OpenTelemetry function in that environment takes a single positional `name`, followed by keyword-only parameters. The old venv used FastAPI 0.165.0 and OpenTelemetry API/SDK 1.45.3. The clean install resolved FastAPI 0.165.1 and OpenTelemetry API/SDK 1.46.0. Its `python -m pip check` still reported no broken requirements. These observations identify an incompatible combination. They do not identify which upstream release should be chosen for the product. Require an independently repeatable, compatible install and passing API/controller/image gates before promotion. The earlier exact-head CI success remains a historical observation.

## Deriving the oracle independently

Before consulting the fixtures' expected fields and diagnostic implementation, expected outcomes were recorded from the inputs and normative contracts. The recorded prediction file had SHA-256 `9fe5af782412a1005ac2fed6e638e4ef395f2467167e57cc4fde418c69ea0473`. The earlier review conversations were visible, so this was an independent derivation with known issue hypotheses. The author supplied both the reference models and their expected fixtures. Agreement with them alone cannot distinguish a shared mistake.

For T01–T22 the predicted aggregates in order were:

```text
PASS PASS FAIL FAIL INCOMPLETE PASS INCOMPLETE UNKNOWN INCOMPLETE INCOMPLETE INCOMPLETE
INCOMPLETE INCOMPLETE PASS FAIL INCOMPLETE PASS INCOMPLETE INCOMPLETE ERROR INCOMPLETE INCOMPLETE
```

Compared with `tests.test_p31_verdict_and_fencing.replay`, 21 agreed. T22 alone predicts `INCOMPLETE` while the fixture and model say `PASS`. The planned second question has no scoping proof. There is also no place in the SQL result row for that proof or the coverage numerator/denominator. The normative contract explicitly requires proven inapplicability and complete scope for a successful verdict. [T22](../../../tests/fixtures/phase3_1/verdict_truth_table.json#L85) · [Normative precedence](../../architecture/SIMULATION_FIDELITY.md#L101) · [SQL schema](../../../diagnostics/phase3_1/fencing.py#L34)

**Fresh contract probes.** Create two gating checks A(q1) and B(q2). Publish q1 as a valid `PASS`. Use the indicated q2 input and finalize a fresh run each time. In memory use `Run.publish` and `finalize`. On each SQL backend create/claim a fresh job, use `publish_result` and seal `COMPLETED` with that job's current attempt. Every column below is the same on memory, SQLite and real PostgreSQL.

| q2 input | Independent expectation | Actual publication and terminal evidence |
|---|---|---|
| `NOT_APPLICABLE` without proof | Unevaluated, incomplete run | Accepted, `PASS/0` |
| `PASS` with `[0,0]`, `[2,1]`, `[-1,-1]`, or `["1","1"]` | Invalid/incomplete evidence cannot justify success | All four accepted, `PASS/0` |
| `PASS` with `[]` | Controlled rejection | `IndexError`. A separate finalize produced `INCOMPLETE/3` |
| `PASS` with `[1,2]` | Partial, `INCOMPLETE/3` | Accepted as unevaluated, `INCOMPLETE/3` |
| `PASS` with `[1,1]` | Complete, `PASS/0` | Accepted, `PASS/0` |

Runnable in-memory example from the repository root:

```python
from diagnostics.phase3_1.verdict import Check, Run

for value, coverage in [("NOT_APPLICABLE", None), ("PASS", [2, 1]), ("PASS", [1, 2])]:
    run = Run((Check("a", True, ("q1",)), Check("b", True, ("q2",))))
    run.publish("q1", "PASS")
    publication = run.publish("q2", value, coverage=coverage)
    result = run.finalize()
    print(publication, result["aggregate"], result["exit_code"])
```

On a disposable SQLite database, loading `verdict.py` and `fencing.py` via `git show 02d38db:diagnostics/phase3_1/<file>` reproduced the original `TYPO` control as accepted, `COMPLETED/PASS/0`. On this head the same sole gating question returned `rejected:malformed`, `COMPLETED/INCOMPLETE/3`. Existing tests also injected corrupted rows, missing witnesses, nulls, casing, whitespace and non-string values and exercised unknown terminal state. These controls establish the narrow enum repair. [Regression inputs](../../../tests/test_p31_fencing_regressions.py#L164)

**Simulation, inventory and access.** Independent cold expectation for `simulation_timelines.json/single_path` was [0,10) UP, [10,20) DOWN, [20,30) UP. Cold execution matched. Supplying `UNKNOWN` to every pending request resulted in [0,30) UP. On a fresh cold-populated cache, replacing only the two `FAIL` values for the cut with an invalid fixture label produced [0,30) UP on warm replay, with zero rejections. Reproduction for both cases:

```python
import json
from pathlib import Path
from diagnostics.phase3_1.kernel import Kernel

cases = json.loads(Path("tests/fixtures/phase3_1/simulation_timelines.json").read_text())
case = cases["single_path"]
cache = {}
cold = Kernel(case)
cold.run(cache=cache)
warm = Kernel(case)
warm.run(cache={k: "INVALID_FIXTURE_VALUE" if v == "FAIL" else v for k, v in cache.items()})
uncertain = Kernel(case)
uncertain.run(deliver=lambda _, requests: [dict(r, verdict="UNKNOWN") for r in requests])
print(cold.intervals(), warm.intervals(), uncertain.intervals())
```

Both directional questions were separately declared on A–X–B with TCP/443 permitted only A→B. Both revisions returned forward `PASS` and reverse `FAIL`. The six import batches yielded proposed deletion IDs `[], [], [R2], [R4], [], []`. With known A/B and page bodies A/A, two completed pages and declared total two, `import_batch` incorrectly proposed B's removal without changing the existing inventory. Boot observations with the same installed updates yielded vulnerable/remediated/vulnerable/unknown for H1–H4. All 31 fixture authorization actions matched the independently predicted permission classes. In one empty workspace, two legitimate editors assigned the same job identifier twice and the second assignment changed the original actor. No artifacts were created, published or read in this ownership probe. [Inventory](../../../diagnostics/phase3_1/inventory.py#L99) · [Access model](../../../diagnostics/phase3_1/authz.py#L36) · [Network fixtures](../../../tests/fixtures/phase3_1/flow_scope_cases.json)

**Concurrency.** The pre-fix job/run binding in the earlier source lacked the required equality check. The current binding tests compare persistent state before and after each rejected call, and verify that the legitimately assigned run can still complete. [Earlier binding implementation](https://github.com/marcrabadan/cyberforge/blob/02d38db24d4a2d77e59bdf7aa001b8d26e9df47c/diagnostics/phase3_1/fencing.py#L105) · [Current binding](../../../diagnostics/phase3_1/fencing.py#L165)

The superseded PostgreSQL lock-order control held opposite rows in separate sessions and observed exactly one `DeadlockDetected`. It reproduces the former SQL ordering, not a deployed product deadlock. Current tests controlled real wait points for claim, expiry, publications and terminal transaction/settlement. The cancel/finalize race repeated 25 times. In two further opposite schedules a first transaction was held at `before-commit` and an independent connection observed the wait with `pg_blocking_pids`. Event first, then worker error: one event with sequence 1, next sequence 2, one settled job, `ERROR/10`. Worker error first: zero events, next sequence 1, one settled job, event rejected as terminal. Both completed without an abort or hang. This bounds claims to those schedules and to transactional outbox staging. [Lock controls](../../../tests/test_p31_fencing_regressions.py#L305) · [Terminal race](../../../tests/test_p31_verdict_and_fencing.py#L204)

**Redaction.** For each of five synthetic fixture inputs, an independent subprocess ran `openssl dgst -sha256 -mac HMAC -macopt hexkey:<fixture-key> -binary` on the bytes `cf-redact-v1`, NUL, ASCII kind, NUL, and the original secret bytes. Base32-encode the first 16 digest bytes and strip padding. The fixture keys are synthetic. Five tags matched, zero mismatches/omissions. Prefix/version, kind and key epoch remain visible in the token syntax. Comparison operates within one workspace and yields `INCOMPARABLE` for unlike epochs; consumers must retain uncertainty. The key service must enforce independently scoped workspace/epoch keys. [Vectors](../../../tests/fixtures/phase3_1/redaction_vectors.json) · [Canonical comparator](../../../diagnostics/phase3_1/redaction.py#L77)

| V1 | V2 | V3 | V4 | V5 |
|---|---|---|---|---|
| `2JHZ2MMO2CDQQEETRYT66KTLAY` | `AOB6I7XDMIEGCQI265WSBONHW4` | `ASKU27RDSG5RFQQ3A7RYRPS6EE` | `FCY6MG4D5MLB6OSEJHUWZBFJY4` | `EBJHE4LE2JCE5356VWU7PVNI7M` |

## Production image and security evidence

Queried `gh run list --commit <head>`, the GitHub Actions run/jobs/artifacts REST endpoints and their step conclusions. PR run 47224929722 attempt 1 and push run 47224917003 both name the reviewed head. PR job IDs were test 144676613321, dependency-audit 144676612871, protocol-lab 144676613322 and kubernetes-isolation 144676613325. All four succeeded in each run. These are platform-reported outcomes. GitHub reported success for build, runtime refusal without a DB, PostgreSQL smoke script, identity evidence, SBOM, scanner and summary steps as applicable to the workflow. Step metadata alone supplies no individual scanner matches. [PR run](https://github.com/marcrabadan/cyberforge/actions/runs/47224929722) · [Test job](https://github.com/marcrabadan/cyberforge/actions/runs/47224929722/job/144676613321) · [Push run](https://github.com/marcrabadan/cyberforge/actions/runs/47224917003)

The Docker build removes the SQLite runtime with the package manager, rebuilding the Python virtual runtime dependencies without SQLite. Removal of the separate CPython standard library and extension accounts for artifacts outside package-manager ownership. The verification scripts assert absence from the package database, executable search path, Python import and filesystem. The source application keeps optional SQLite, production startup requires PostgreSQL with `sslmode=verify-full`, and the documented transition calls for stopping writers and using the source migration procedure. [Runtime construction](../../../security/install_runtime_libs.sh#L20) · [Runtime checks](../../../scripts/verify_image.sh#L11) · [Package and filesystem evidence](../../../scripts/image_evidence.sh#L16) · [Production setting](../../../cyberforge/settings.py#L74) · [Migration instructions](../../../README.md#L283)

The workflow builds one local tag, tests it and records the image ID before SBOM/scanning and again at summary without an intervening rebuild. The pinned scan action, `fail-build: true`, `severity-cutoff: high`, and `only-fixed: false` remain intact against the base. The change adds evidence and tests. The PR contains no new ignore list, VEX, release-workflow relaxation or security exception. CI success establishes no **blocking** match reported by that gate. It cannot establish zero findings of all severities or general product security. [Workflow, lines 88–129](../../../.github/workflows/ci.yml#L88) · [D-14](../PRODUCT_OWNER_DECISIONS.md#L132)

Artifact metadata identifies `image-evidence` 15784011559, `container-scan` 15783927700 and `cyberforge_ci.spdx.json` 15784416735. `gh run download 47224929722 --name <artifact>` for each and `gh run view 47224929722 --job 144676613321 --log` failed on signed storage with HTTP 403, including on network-permitted retry. The local Alpine index failure independently prevented rebuilding the exact source. No raw image ID, lower-severity count, proof of byte-for-byte artifact correlation, or local runtime/scan success is asserted. The earlier remediation evidence for a different commit cannot fill that gap. [Artifact metadata](https://api.github.com/repos/marcrabadan/cyberforge/actions/runs/47224929722/artifacts)

## Changed files on PR #9

<details>
<summary>All 73 paths from git diff --name-status base...head (30 added, 42 modified, one deleted)</summary>

| Directory | File and Git change type (A added, M modified, D deleted) |
|---|---|
| `.github/workflows` | `ci.yml` (M) |
| `(root)` | `Dockerfile` (M), `README.md` (M) |
| `cyberforge` | `api.py` (M), `migrate.py` (M), `service_lab.py` (M), `settings.py` (M), `store.py` (M) |
| `diagnostics/phase3_1` | `README.md` (A), `__init__.py` (A), `audit.py` (A), `authz.py` (A), `fencing.py` (A), `inventory.py` (A), `kernel.py` (A), `redaction.py` (A), `scope.py` (A), `storage.py` (A), `verdict.py` (A) |
| `docs` | `enterprise-training.md` (M), `security-backports.md` (M) |
| `docs/architecture` | `CHANGE_VALIDATION.md` (M), `INFRASTRUCTURE_DOMAIN_MODEL.md` (M), `MASTER_SPEC_RECONCILIATION.md` (M), `README.md` (M), `REQUIREMENTS_TRACEABILITY.md` (M), `SECURITY_AND_ISOLATION.md` (M), `SIMULATION_ENGINE.md` (M), `SIMULATION_FIDELITY.md` (M), `TARGET_ARCHITECTURE.md` (M) |
| `docs/architecture/adr` | `0001-modular-monolith-with-workers.md` (M), `0002-revision-history-and-content-manifests.md` (M), `0003-multi-fidelity-engines-and-result-envelope.md` (M), `0005-in-house-deterministic-event-kernel.md` (M), `0006-postgres-job-queue.md` (M), `0011-tenant-isolation-and-config-redaction.md` (M), `0014-engine-contract-and-capability-registry.md` (M), `README.md` (M) |
| `docs/product` | `FEATURE_DECISIONS.md` (M) |
| `docs/reviews` | `PRODUCT_OWNER_DECISIONS.md` (M), `TECHNICAL_FEASIBILITY_PLAN.md` (M), `TECHNICAL_RISK_REGISTER.md` (M) |
| `docs/reviews/phase-3-remediation` | `CORRECTED_CONTRACTS.md` (A), `INDEPENDENT_REVIEW_BRIEF.md` (A), `PHASE_4_READINESS.md` (A), `REMAINING_RISKS.md` (A), `REMEDIATION_REGISTER.md` (A), `VERIFICATION_EVIDENCE.md` (A) |
| `docs/roadmap` | `IMPLEMENTATION_ROADMAP.md` (M), `MIGRATION_STRATEGY.md` (M) |
| `docs/testing` | `ACCEPTANCE_CRITERIA.md` (M) |
| `helm/cyberforge` | `values.yaml` (M) |
| `helm/cyberforge/templates` | `resources.yaml` (M) |
| `scripts` | `check_architecture_docs.py` (M), `down.sh` (M), `image_evidence.sh` (A), `run.sh` (M), `verify_image.sh` (M) |
| `security` | `build_backports.sh` (D), `install_runtime_libs.sh` (M) |
| `tests` | `test_architecture_docs.py` (M), `test_p31_domain.py` (A), `test_p31_fencing_regressions.py` (A), `test_p31_network_and_simulation.py` (A), `test_p31_security_and_storage.py` (A), `test_p31_verdict_and_fencing.py` (A), `test_sqlite_optional.py` (A) |
| `tests/fixtures/phase3_1` | `authorization_matrix.json` (A), `flow_scope_cases.json` (A), `inventory_cases.json` (A), `redaction_vectors.json` (A), `simulation_timelines.json` (A), `verdict_truth_table.json` (A) |

</details>
