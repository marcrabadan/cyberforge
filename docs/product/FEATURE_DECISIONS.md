# Feature and subsystem decisions

**Status:** Proposed. Revised in the corrective review (training reinstated as an Increment 7 product capability; internal phases renumbered (now "Increments")). Every existing module and feature gets exactly one decision. Decision vocabulary:

- **KEEP**: retained, with at most local fixes.
- **REFACTOR**: retained behavior, restructured code or contract.
- **CONSOLIDATE**: merged with another subsystem.
- **REPLACE**: the capability stays, but the implementation is substituted.
- **REMOVE**: the capability is deleted after migration ([MIGRATION_STRATEGY](../roadmap/MIGRATION_STRATEGY.md) §5).
- **FREEZE**: a variant of KEEP. It stays working for existing users, receives no investment, and is excluded from the target product's reports and claims.

Evidence references point to [AUDIT_REVIEW](../architecture/AUDIT_REVIEW.md) (A#) or source.

## 1. Model, simulation and analysis

| Subsystem (source) | Decision | Increment | Justification |
|---|---|---|---|
| Asset validation, CSV parsing (`core.validate_asset`, `parse_csv`, `assets_csv`, `merge_asset`) | **REFACTOR** → `ingest/` adapters producing change sets | 1 | Validation rules are good and well tested. Their weakness is per-entry-point application (A5). |
| Relationship normalization and placement rules (`core.normalize_relations`, `placement_errors`, Tarjan) | **REFACTOR** → whole-revision validator in `model/validation` | 0–1 | Correct rules, wrong boundary. The validator must run on the *prospective revision*. |
| Propagation engine (`core.dependency_model`, `propagate`, `dependents_index`) | **KEEP** → F1 engine core; extend with k-of-n and flow terms | 1, 3 | Verified correct (A1). Rewriting would discard a tested asset. |
| `core.impact` / `core.ASSUMPTIONS` | **REFACTOR** into result envelope | 0 | Assumptions move into the envelope ([SIMULATION_FIDELITY](../architecture/SIMULATION_FIDELITY.md) §4). |
| Advisory matching (`core.findings`, `core.patched`, `build_number`) | **REPLACE** with `vuln/` using `univers` version ranges | 0 (precedence fix), 3 | Literal version compare is wrong for ranges (A8, [ADR-0010](../architecture/adr/0010-version-semantics-with-univers.md)). |
| Evidence file/email parsing (`core.evidence`, `evidence.py` behavior triage) | **REMOVE** | 0 | Off-core commodity function with extra parser attack surface (A22). |
| Snapshots in project document (`api.py:361`) | **REPLACE** by model revisions | 1 | A3, A4, [ADR-0002](../architecture/adr/0002-revision-history-and-content-manifests.md). |
| Design editor save and revision hash (`designer.save`, `designer.revision`) | **REPLACE** by change-set commit on a branch | 1 | The revision hash covers layout, which is presentation, so moving a node "changes the model". |
| Architecture review rules (`designer.validate`, `hardening`) | **REFACTOR** → F0 check plugins with rule IDs and provenance | 1 | Useful lint, kept as declared-fact checks. |
| Common-mode analysis (`designer.common_mode`) | **KEEP** → SPOF analysis (F1) | 1 | Correct and bounded. Extended with network paths in Increment 3. |
| Resilience impact / compare (`resilience.impact`, `compare`) | **REFACTOR** → analysis "service availability under failure set" with explicit unit | 1 | A13. |
| Composite resilience score (`resilience.assess` → `score`) | **REMOVE** (components kept and reported separately) | 0 | Mixed-unit number misused as approval signal (A13). |
| What-if alternates JSON (`alternates`) | **REPLACE** by branches | 1 | Branches express any alternative, not only regrouped prerequisites. |
| Regression plans and gate (`regression.py`, `regression_gate.py`) | **CONSOLIDATE** into invariants + change validation | 1 | A11. Re-running immutable pairs is not drift detection. |
| Scheduler (`scheduler.py`) | **REPLACE** by Postgres job queue workers | 1 | A10, [ADR-0006](../architecture/adr/0006-postgres-job-queue.md). |
| IaC import (`iac.py`) | **REFACTOR** → import adapters emitting change sets with deletions | 1 | A9. Parsers and their safety bounds are kept. |
| SBOM / installed software import (`sbom.py`) | **KEEP** | – | Fully functional (FEATURE_INVENTORY). Feeds `Package` entities. |
| Public advisory lookups (`intelligence.py`, `correlation.py` OSV) | **KEEP** (`correlation` precedence **REFACTOR**) | 0 | Consent and egress design is sound. |
| Patch plan (`training.patch_plan`) | **REPLACE** by fleet maintenance planner (F3) | 0 (D4 fix), 3 | The current plan models maintenance as "asset offline forever" with no waves or time. |
| Topology graph (`static/graph.js`, SVG, 150-node cap) | **REPLACE** in the new UI (Cytoscape.js) and the Simulation Workbench | 1–2 | It needs revision-bound overlays, diffs and scale. |

## 2. Labs, exercises and training

| Subsystem | Decision | Increment | Justification |
|---|---|---|---|
| Quick drills (`labs.TEMPLATES`, `scenarios.py`, `/labs` routes) | **REMOVE** | 0 | SUPERFICIAL. One question with an obvious answer (A17). |
| Kubernetes Job for drills (`labs.start/status/stop`) | **REMOVE** | 0 | UNNECESSARY. Its output is not used (A17). |
| Recovery labs, logical (`training.scenario/evaluate`, recovery routes, checkpoints) | **FREEZE**, then **REPLACE** by DR validation (Increment 4) and training exercises (Increment 7) | 4, 7 | Rehearsal works. DR claims need Increment 4 (A28). |
| Recovery Kubernetes runtime (`recovery_runtime.py`, `range_runtime.py`, `service_lab.py`) | **REMOVE** | 0 | The cluster re-expresses a graph answer. Hostname-substring profile selection (A18). |
| Controller process (`controller.py`) | **REMOVE**. Replaced by the lab runner contract (ADR-0007). | 0 / 8 | [ADR-0007](../architecture/adr/0007-emulation-and-isolated-execution-tier.md). |
| Protocol Compose exercise (`labs/protocols/`) | **KEEP** as an integration test fixture; a seed for the Increment 2 calibration harness | 0 / 2 | A19. |
| Decision missions (`training` missions, catalog) | **FREEZE** until rebuilt as Increment 7 exercises | 7 | Works. Off-core. |
| Incident command (`incidents.py`, `sectors.py`, `extended_catalog.py`, `lab_quality.py`) | **FREEZE**. The "custom" scenario's scripted events are suppressed in Increment 0. Replaced by security scenarios (Increment 6) and training exercises (Increment 7). | 0, 6, 7 | A14, A15, A16. |
| Teams, learning paths, competency (`collaboration.py`, `learning.py`) | **FREEZE**, then **CONSOLIDATE** into professional training | 7 | Training is a post-MVP product capability (MASTER_SPEC_RECONCILIATION §5 #14). |
| Investigation workspace (`investigation.py`) | **KEEP** → evidence workspace for Increment 6 | 6 | Provenance model is correct. |
| Scenario authoring and SDK (`authoring.py`, `lab_sdk.py`) | **CONSOLIDATE** into the scenario DSL (custom scenarios, Increment 1) and exercise format (Increment 7) | 1, 7 | One scenario contract. |
| AI mentor (`mentor.py`) | **REMOVE** | 0 | A20. |
| AI provider registry (`ai_providers.py`) | **FREEZE** behind a flag, off by default | – | D-06 (PROPOSED; not approved, corrected in Project Phase 3.1, GOV-01): off by default. |

## 3. Governance, platform and delivery

| Subsystem | Decision | Increment | Justification |
|---|---|---|---|
| Control framework views (`controls.py`, `/control-frameworks`) | **REMOVE** framework mapping. **REFACTOR** control records into `SecurityControl` entities. | 0, 1 | A21. |
| Readiness report (`static/console.js` report) | **REPLACE** by validation report with envelope | 1 | Mis-aggregation reproduced in audit (PRODUCT_ASSESSMENT). |
| Authentication, OIDC, browser SSO, SCIM (`access.py`, `oidc.py`, `provisioning.py`, `browser-auth.js`) | **KEEP** | – | Audit-confirmed working. |
| Tenancy and project ACL (`organization.py`) | **REFACTOR** to database-enforced RLS | Track O | A23. |
| HTTP guard, security headers (`httpguard.py`, `api.py` middleware) | **KEEP** | – | – |
| Audit (`store.append_audit`, `/audit`) | **REFACTOR**: add request ID, entity IDs, change-set IDs | 1 | SECURITY_ASSESSMENT. |
| Webhooks outbox (`webhooks.py`) | **KEEP**, move onto job queue | 1 | Lease/settle design is sound. |
| Telemetry (`telemetry.py`) | **KEEP** (platform only) | – | Must never be mixed with simulated events. |
| Storage (`store.py`) | **REPLACE** model persistence. **KEEP** connection, pool and transaction utilities. | 1 | A3. |
| Migrations (`migrations.py`, `migrate.py`) | **KEEP**, extend | 1 | – |
| API module (`api.py`, 988 lines, ~75 routes) | **REFACTOR**: routers per bounded context; `/api/v2` | 1 | Single file owns schemas, auth, orchestration and reporting. |
| Browser console (`static/*.js`, ~2,000 lines vanilla JS) | **FREEZE**. New workflows in a TypeScript SPA (strangler). | 1+ | D-04 (REQUIRES EXPERIMENTAL EVIDENCE; not approved, corrected in Project Phase 3.1, GOV-01), [ADR-0012](../architecture/adr/0012-frontend-strangler-typescript-spa.md). |
| Example environments (`static/samples`, `scripts/samples`) | **REFACTOR**: add device configs to 3 examples. Atomic load. | 2 | They are the reference cases for acceptance tests. |
| Product website/demo (`website/`) | **KEEP**, separate from product evidence | – | A27. |
| Dockerfile OS backports (`security/build_backports.sh`) | **REPLACE** with vendor packages when gates pass | Track O | A25. Done 2026-12-03: OpenSSL is the vendor package; SQLite is removed from the image and `build_backports.sh` is deleted. |
| Helm chart | **KEEP**, extend (worker, Batfish) | 1–2 | – |
| CI workflows | **KEEP**, extend with reference-case suites | 0+ | – |

## 4. Net effect

Roughly 1,000 lines of Python (labs, runtime, service fixtures, mentor, evidence triage, framework views, drills) and their routes, tests and UI panels are removed. About 1,300 lines of authored-training code are frozen until professional training is rebuilt on the scenario engine in Increment 7. No capability in MASTER_SPEC_RECONCILIATION §5 is permanently dropped except the items in its §5.1. The retained core (propagation, validation rules, import parsers, SBOM, intelligence, identity and platform) is roughly 2,000 lines, and the new architecture builds on it.
