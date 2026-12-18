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
| 6 | Partial · CVEs and maintenance | `cyberforge/intelligence.py`, `cyberforge/sbom.py`, `tests/test_vulnerability.py` and `tests/test_inc1_software.py` distinguish installed and running software. `cyberforge/estate_practice.py` uses project findings and dependency forecasts or a synthetic estate. The browser patch lab uses a fictional advisory. | [P1](P1-operaciones.md) |
| 7 | Partial · Networking | `cyberforge/twin/engines/l2.py`, `cyberforge/twin/engines/l3.py` and `tests/test_p31_network_and_simulation.py` cover specific VLAN and flow analysis cases. The VLAN and VPN labs distinguish return-path uncertainty, denial, packet loss and delay. | [P1](P1-operaciones.md) |
| 8–10, 15 | Partial · Systems, databases, terminal and logs | `cyberforge/investigation.py` and `tests/test_evidence_import.py` cover project events. `website/operations.js` models Windows tasks, a Linux gateway, PostgreSQL and an Oracle incident. Each case supports only its listed diagnostic commands. | [P1](P1-operaciones.md) |
| 3, 4, 16, 17, 21 | Partial · Roles and assessment | `cyberforge/learning.py`, `cyberforge/lab_quality.py`, `tests/test_training.py`, `website/assessments.js` and `website/labs.js`. `cyberforge/operator_cases.py` grades 35 saved cases across 20 simulated roles. The 13 web labs have four challenge settings. Specialist review is open. | [P2](P2-formacion.md) |
| 18, 22, 26 | Complete · Thirteen browser workflows | `website/index.html`, `website/labs.html`, `website/labs.js` and `website/operations.js`. `scripts/test_operations.js` checks outcomes and alternate paths. `scripts/build_product_site.py` runs all thirteen cases. `scripts/browser_e2e.py` checks entry through Exercises. | [P3](P3-web.md) |
| 19 | Partial · Imports | `website/chaos.js` and `website/labs.js` process relationship CSVs, selected JSON, YAML, Mermaid, EVTX record headers and text or structured logs in memory. `cyberforge/iac.py` and `tests/test_iac_examples.py` cover selected project metadata formats. The console saves project records. | [P3](P3-web.md) |
| 11–13 | Partial · Distributed systems and recovery | `cyberforge/incidents.py`, `cyberforge/recovery_runtime.py`, `tests/test_controller_lifecycle.py`, `tests/test_recovery_runtime.py` and `website/operations.js`. The crisis has nine decisions. A separate blackout compares two recovery plans with a write journal. Isolated Jobs run synthetic workloads. | [P4](P4-resiliencia.md) |
| 20 | Partial · Optional coaching | Local hints and server-side practice prompts are deterministic. `cyberforge/static/operator-cases.js` recommends a case from missed competencies. The optional post-practice selector in `cyberforge/case_coach.py` is disabled pending architecture review. | [P5](P5-instructor.md) |
| 23–25 | Untested · Independent validation of the expanded product | `.github/workflows/ci.yml`, `.github/workflows/pages.yml`, `Dockerfile`, `helm/cyberforge/`, `scripts/verify_database.sh` and `scripts/verify_image.sh`. CI uses disposable environments. Manual accessibility checks, instructor review, representative load testing and a second operator’s walkthrough in the target environment remain open. | [Acceptance](../../release-acceptance.md) |

## Current verification boundary

These changes extend P1–P5 in parallel. Each phase page distinguishes the tested slice from its outstanding acceptance criteria. The saved case studies, web exercises and PostgreSQL replay engine are different models. None can certify a real change. Do not mark the phases accepted based on the browser suite alone.

- **Training and security** should run the [grading protocol](P2-formacion.md) with two independent instructors, reconcile disagreement and publish reviewed variants. The local automated checks cover four response paths for each case plus private access, stale revisions, retries and abandonment.
- **Frontend and privacy** should follow [P3](P3-web.md) on Chrome, Firefox and Safari. Capture keyboard and screen-reader results, redacted network and browser storage traces and a PDF with the selected answers. Require no file content outside the viewer and no inaccessible controls.
- **Platform and SRE** should repeat the [two recovery plans](P4-resiliencia.md) on an isolated target and attach the measured recovery timeline, write reconciliation, enforced network policy and load results under the [release gates](../../release-acceptance.md).
- **Architecture and privacy** must review any provider integration before enabling it. Follow the [P5 acceptance test](P5-instructor.md). The default instructor uses authored rules. The optional selector can choose only among authored questions.

## Reproduce the checks

Install the development dependencies and run these commands from the repository root.

```sh
node scripts/test_operations.js
python -m unittest discover -s tests
python -m pip install playwright==1.56.0
python -m playwright install chromium
python scripts/build_product_site.py
python -m http.server 8080 --bind 127.0.0.1 --directory website
```

Open [Interactive Labs](http://127.0.0.1:8080/labs.html). Select a role, run the diagnostic commands, make changes, verify recovery and export the JSON report. Start another attempt and select **End & show solution**. The report must say **Incomplete**. See the [website guide](../../product-website.md) for supported commands and log viewer limits.

To close a phase, record the commit SHA, environment, synthetic inputs, test performed, observed result and reviewer. Keep deployment and recovery evidence separate. The final goal is to complete all 20 steps in section 25 in an isolated project and repeat them with a second operator.
