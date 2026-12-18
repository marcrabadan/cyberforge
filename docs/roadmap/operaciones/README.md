# CyberForge operations labs

This review maps the December 17, 2026 training specification to the implementation. Commit `40bcca0` is the baseline before the five web labs. The phases below group the remaining training work and preserve the [architecture increments](../IMPLEMENTATION_ROADMAP.md), [migration decisions](../MIGRATION_STRATEGY.md) and [independent 1.0 acceptance criteria](../../release-acceptance.md).

## How to read the matrix

| Status | Meaning |
|---|---|
| Complete | A test has demonstrated the specific workflow described in the row. |
| Partial | The implementation covers part of the requirement. |
| Missing | The capability still needs to be built. |
| Untested | The capability needs more verification. |
| UI Only | A visible control has no underlying behavior. |
| Broken | A reproducible defect prevents the expected behavior. |

A shared scenario title alone does not establish that the existing exercise meets the specification.

## Coverage and evidence

Section numbers refer to the training specification. Code and test paths are relative to the repository root. Each phase describes its implementation status, dependencies and acceptance criteria.

| Sections | Status and scope | Evidence and limits | Phase |
|---|---|---|---|
| 5, 14 | Complete · Saved PostgreSQL flow exercise | `cyberforge/temporal/flow.py`, `cyberforge/temporal/sessions.py`, `tests/test_inc1_flow_sessions.py` and `scripts/browser_e2e.py`. Private checkpoints, retries, branch comparison and replay on one declared dependency. | [P0](P0-estado.md) |
| 5, 14 | Partial · Infrastructure model and failure propagation | `cyberforge/model/`, `cyberforge/designer.py`, `cyberforge/core.py` and `cyberforge/temporal/kernel.py`. `tests/test_inc1_temporal.py` covers seeds, resume, failures and firmware. The static labs maintain their own state. | [P0](P0-estado.md) |
| 6 | Partial · CVEs and maintenance | `cyberforge/intelligence.py`, `cyberforge/sbom.py`, `tests/test_vulnerability.py` and `tests/test_inc1_software.py` distinguish installed and running software. The two-server patch lab uses a fictional advisory. | [P1](P1-operaciones.md) |
| 7 | Partial · Networking | `cyberforge/twin/engines/l2.py`, `cyberforge/twin/engines/l3.py` and `tests/test_p31_network_and_simulation.py` cover specific VLAN and flow analysis cases. The web lab models five configuration changes. | [P1](P1-operaciones.md) |
| 8–10, 15 | Partial · Systems, databases, terminal and logs | `cyberforge/investigation.py` and `tests/test_evidence_import.py` cover project events. `website/operations.js` models Windows tasks, a Linux gateway, PostgreSQL and an Oracle incident. Each case supports only its listed diagnostic commands. | [P1](P1-operaciones.md) |
| 3, 4, 16, 17, 21 | Partial · Roles and assessment | `cyberforge/learning.py`, `cyberforge/lab_quality.py`, `tests/test_training.py`, `website/assessments.js` and `website/labs.js`. The five new cases each have one difficulty level. Roles filter the catalog. Notes are ungraded. | [P2](P2-formacion.md) |
| 18, 22, 26 | Complete · Five example workflows | `website/index.html`, `website/labs.html`, `website/labs.js` and `website/operations.js`. `scripts/test_operations.js` checks outcomes and alternate paths. `scripts/build_product_site.py` runs all five cases. `scripts/browser_e2e.py` checks entry through Exercises. | [P3](P3-web.md) |
| 19 | Partial · Imports | `website/chaos.js` and `website/labs.js` process relationship CSVs and text logs in memory. `cyberforge/iac.py` and `tests/test_iac_examples.py` cover selected project metadata formats. The console saves project records. | [P3](P3-web.md) |
| 11–13 | Partial · Distributed systems and recovery | `cyberforge/incidents.py`, `cyberforge/recovery_runtime.py`, `tests/test_controller_lifecycle.py`, `tests/test_recovery_runtime.py` and `website/operations.js`. The crisis scenario has nine scripted decisions. Isolated Jobs run synthetic workloads. | [P4](P4-resiliencia.md) |
| 20 | Missing · Adaptive instructor | `cyberforge/retired.py` marks the previous mentor as deprecated. `tests/test_ai_providers.py` covers providers. Instructional quality and assessment still need validation. | [P5](P5-instructor.md) |
| 23–25 | Untested · Independent validation of the expanded product | `.github/workflows/ci.yml`, `.github/workflows/pages.yml`, `Dockerfile`, `helm/cyberforge/`, `scripts/verify_database.sh` and `scripts/verify_image.sh`. CI uses disposable environments. Manual accessibility checks, instructor review, representative load testing and a second operator’s walkthrough in the target environment remain open. | [Acceptance](../../release-acceptance.md) |

## Reproduce the checks

Install the development dependencies and run these commands from the repository root.

```sh
node scripts/test_operations.js
python -m unittest discover -s tests
python -m pip install playwright==1.51.0
python -m playwright install chromium
python scripts/build_product_site.py
python -m http.server 8080 --bind 127.0.0.1 --directory website
```

Open [Interactive Labs](http://127.0.0.1:8080/labs.html). Select a role, run the diagnostic commands, make changes, verify recovery and export the JSON report. Start another attempt and select **End & show solution**. The report must say **Incomplete**. See the [website guide](../../product-website.md) for supported commands and log viewer limits.

To close a phase, record the commit SHA, environment, synthetic inputs, test performed, observed result and reviewer. Keep deployment and recovery evidence separate. The final goal is to complete all 20 steps in section 25 in an isolated project and repeat them with a second operator.
