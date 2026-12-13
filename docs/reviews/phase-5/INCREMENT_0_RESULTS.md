# Increment 0 (trust baseline): results record

**Date:** 2026-12-12 · **Executor:** Claude (Anthropic), Project Phase 5 thread · **Branch:**
`claude/project-thread-b9kxun` · **Specification:** [IMPLEMENTATION_ROADMAP](../../roadmap/IMPLEMENTATION_ROADMAP.md)
Increment 0 and [ACCEPTANCE_CRITERIA](../../testing/ACCEPTANCE_CRITERIA.md) AC-0.1 – AC-0.8.

**Status of this record:** the author's claims, backed by the tests named below. The definition of done also asks
for the audit items to be closed with test references; closing them is the owner's call.

**Short answer:** AC-0.1 – AC-0.7 pass. AC-0.8 passes in two parts: the F1 reference suite (3,024 cases) is green,
and the removal mechanism answers 410 with an export link when a feature's stage is `gone`. The retired features
are in their **deprecation release (release N)** now. The switch to 410 and the code deletion are release N+1,
after this build ships, as MIGRATION_STRATEGY §5 requires.

## Results

| AC | Audit item | Result | Evidence |
|---|---|---|---|
| AC-0.1 | D1 | **PASS.** Probe A: retyping `host` to `router` while `app` runs on it is rejected, nothing is written, and the error names the entity (`app → host`, `runs_on`, row 2, "host is type router"). The project then round-trips through the editor with 200, and a snapshot still models the workload on its host. | `tests/test_increment0.py::AC01ProspectiveValidation` |
| AC-0.2 | stale relationship import | **PASS.** A relationship commit with a stale or missing revision answers 409 and leaves relationships and revision unchanged. A preview returns the revision to commit with. Asset imports check a revision when one is given. | `AC02RevisionCheckedRelationshipImport` |
| AC-0.3 | D4 | **PASS.** Probe B: 501 findings are ranked before paging; sorted by blast radius `a500` comes first with `critical_affected = [a000, a500]`; `total = 501`. Impact is computed once per asset, not once per finding. | `AC03PatchQueue` |
| AC-0.4 | A8 | **PASS.** An asset without a software version plus an installed component `Example 1.2` gives one `candidate` finding, version `1.2`, listing both observations. `<2.0`, `>=1.0,<2.0`, `1.x`, `^1.2` and `vers:` ranges are rejected at advisory import (422) until Increment 3. | `AC04EvidencePrecedence` |
| AC-0.5 | A12 | **PASS.** A simulation result carries the snapshot's names, criticality, zones and edges and its content digest. The console renders only those, and staleness comes from the server's digests, not browser memory. In Chromium the audit's case shows `HistoricApp`, criticality 5, `OldZone` and the stored edge after an edit, after a reload, and in a fresh session after another edit. | `AC05HistoricalSimulation`; `scripts/browser_historical_e2e.py` (3 of 3 checks) |
| AC-0.6 | A13 | **PASS.** The composite `score` is removed from the resilience assessment. Availability is reported as numerator, denominator and unit ("criticality-weighted assets"); declared controls are reported separately. | `AC06NoCompositeScore` |
| AC-0.7 | A14 | **PASS.** In a run on the user's snapshot, a one-asset incident emits no "dependent degraded" event. In a two-asset case the derived event names the dependent and its failure path. The second authored sentence is shown as a labelled exercise prompt. Catalogue scenarios are unchanged (frozen). | `AC07DerivedIncidentEvents` |
| AC-0.8 | ADR-0013 removals; A1 | **PASS (release N).** F1 reference suite: 3,024 of 3,024 cases match the independent oracle. Retired routes answer with `Deprecation: true` and a `Link` to `GET /api/projects/{pid}/export?include=…`; with their stage set to `gone` they answer 410 with the export link and release notes (tested). | `tests/test_reference_f1.py`; `AC08RetiredFeatures` |

**Negative control.** The 19 tests of `tests/test_increment0.py` were run against `main` (`a18a2db`): 18 fail. The
one that passes checks that catalogue scenarios keep their authored events, which is meant to stay unchanged.

## Roadmap tasks

| Task | Done in |
|---|---|
| 1. Single prospective validator for all legacy writers | `core.model_errors` on the prospective model for asset and relationship imports; IaC apply now applies the type-aware placement rules too; the design editor already validated the whole model |
| 2. Revision-checked relationship import | `POST …/relationships/import` (409) |
| 3. Rank before page in the patch plan | `training.patch_plan` (`total`, `sort`, `offset`, `limit`, `items`) |
| 4. Correlation precedence | `correlation.findings` (`observations` on every local finding) |
| 5. Digest-bound historical views | snapshot `digest`, project `model_digest`, `GET …/simulations` and `GET …/simulations/{id}`, console rendering |
| 6. Envelope on legacy analytical routes | `cyberforge/envelope.py`: simulations, resilience assessment, architecture comparison, patch plan |
| 7. Removals with export | `cyberforge/retired.py`, `GET …/export`, console panels hidden (release N) |
| 8. Documentation lint | `scripts/check_claims.py` in CI; `tests/test_check_claims.py` |
| 9. Port the oracle into `tests/reference/` | `tests/reference/f1/`, `tests/test_reference_f1.py` |

## API changes for integrators

- `GET /api/projects/{pid}/patch-plan` returns `{total, sort, offset, limit, items, basis, envelope}` instead of a
  list. `sort` is `score` or `blast_radius`; `limit` is 1 – 1,000.
- `POST …/relationships/import` with `commit: true` needs `revision` (from `GET /api/projects/{pid}`, or from the
  preview response).
- `GET …/resilience/{sid}` no longer has `score`. It has `mean_availability_basis` and `availability_basis` per case.
- Import errors may have `row: null` and carry `entity`, `kind` and `relation_type` for model-level errors.
- Simulation responses add `model`, `model_status`, `snapshot_digest` and `envelope`.

## Deviations and what is left

1. **Release N+1 is not done.** MIGRATION_STRATEGY §5 asks for a release with deprecation headers and exports
   before routes answer 410. This build is that release. Release N+1 then sets the four features in
   `retired.FEATURES` to `gone`, deletes their code and tests, and removes the drill Job RBAC and quota template.
2. **The recovery Kubernetes runtime and the controller** (`recovery_runtime.py`, `range_runtime.py`,
   `service_lab.py`, `controller.py`, its Helm templates and the k3d CI job) are removed in release N+1 with
   the chart migration note. Their removal touches deployment, so it follows the same two-release rule.
3. **The vulnerability risk score stays** as a ranking key labelled with its inputs (severity, criticality,
   known exploitation). The lint allows it explicitly, with that reason. It is replaced by the Increment 3
   maintenance planner (FEATURE_DECISIONS §1).
4. **Single author.** The same author wrote the fixes and the tests. The probes come from the independent audit,
   and the negative control shows the tests fail on the previous code.
5. **Browser runs** used a local Chromium build through `CHROMIUM_EXECUTABLE`; CI installs its own.
