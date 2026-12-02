# Architecture review resolution (corrective review of PR #7)

**Status:** Proposed. Corrective review performed 2026-12-02 on PR #7 (head before this review: `7f2a0aa`). **PR #7 is not approved and must not be merged.** This document records what the corrective review found, what changed, how each change will be verified, and what remains unverified.

## 1. Independent review findings (Codex)

The three unresolved Codex comments on commit `14e71d2` were all valid. They were fixed in the specification, not only in the documents they were posted on.

| # | Finding | Assessment | Resolution | Documents changed | Verification (future tests) |
|---|---|---|---|---|---|
| CX-1 | `SIMULATION_FIDELITY.md`: a gating `NOT_EVALUATED` fell through to aggregate `PASS`, so developer deployments without Batfish, or devices on generic profiles, could approve unevaluated changes | **Valid, P1-level** for an approval product | Aggregate set `PASS/FAIL/UNKNOWN/INCOMPLETE`; rule order `FAIL > INCOMPLETE > UNKNOWN > PASS`; `PASS` only if every gating check is `PASS` or conservatively `NOT_APPLICABLE` with at least one `PASS`; all-not-applicable → `INCOMPLETE`; **preflight** `422 profile-not-runnable`; waivers replaced by **risk acceptance**, which never alters verdicts; CLI exit `3` for `INCOMPLETE`, no override to `0` | SIMULATION_FIDELITY §5, ADR-0003, CHANGE_VALIDATION §1.1, §4.2–4.4, §9, FUNCTIONAL_REQUIREMENTS FR-063/065 (withdrawn)/112/113, TARGET_ARCHITECTURE §5, DEVICE_CAPABILITY_MODEL §5 rule 3 | AC-1.14 (full truth-table property test), AC-1.15, AC-1.16, AC-1.17, AC-1.22, AC-2.3, AC-2.9 |
| CX-2 | `TARGET_ARCHITECTURE.md`: the revision ID was the content hash, yet revisions carried parents, author and time. A → B → A was unrepresentable without mutation or cycles, contradicting the migration's linear chain plus deduplication | **Valid** | **Manifests** (content-addressed, deduplicated) separated from **revisions** (ULID history nodes with parents, change set, author, time and a chained `revision_digest`); no-op rule; rollback = a new revision referencing an old manifest; runs record both IDs; caches keyed by manifest; migration builds a linear revision chain sharing manifests | ADR-0002 (renamed `0002-revision-history-and-content-manifests.md`), TARGET_ARCHITECTURE §6 and §9, INFRASTRUCTURE_DOMAIN_MODEL §4 and §6, SIMULATION_FIDELITY §4, NETWORK_SIMULATION §3, CHANGE_VALIDATION §1–2, MIGRATION_STRATEGY §3, FR-001/007/009 | AC-1.1, AC-1.11 (A → B → A), AC-1.12 (immutability and tamper detection), AC-1.13 (cache by manifest, envelope carries both), AC-1.5 (migration) |
| CX-3 | `SECURITY_AND_ISOLATION.md`: `sha256-prefix` redaction tokens allow offline dictionary attacks on low-entropy secrets | **Valid, security** | Workspace- and epoch-scoped **HMAC-SHA256** tokens (128-bit tag, domain-separated); 256-bit keys wrapped by a **dedicated redaction KEK, separate from the data KEK**; KMS/HSM or file KEK on a separate volume mounted only into the ingest worker; never available to API, Batfish or lab; unwrap audited; rotation by epoch (cross-epoch equality → `UNKNOWN`); crypto-shredding on deletion; reversible and crackable stored forms also redacted; residual risk documented | ADR-0011, SECURITY_AND_ISOLATION §2–4, TARGET_ARCHITECTURE §3 and §6, FR-114, MIGRATION_STRATEGY §6, roadmap Increment 2 and Track O-2, decision D-12 | AC-2.7, AC-2.11 (dictionary resistance with positive control), AC-2.12 (equality semantics), AC-2.13 (key separation), AC-2.14 (rotation), AC-2.15 (crypto-shredding), AC-O.2 |

Each comment receives a reply on the PR referencing this table.

## 2. Product vision reconciliation

The master specification text was **not supplied** with the corrective-review request and is not present in the repository or session. The reconciliation therefore uses the requirements the brief states explicitly ([MASTER_SPEC_RECONCILIATION](MASTER_SPEC_RECONCILIATION.md) §1), and D-01 stays open.

| Drift corrected | Where |
|---|---|
| Identity narrowed to "change-validation platform" → restored as **Enterprise Infrastructure Simulation, Architecture Validation and Cyber Defence Platform**, with three pillars | PRODUCT_VISION §1, MASTER_SPEC_RECONCILIATION §3, TARGET_ARCHITECTURE §1 and §4 |
| Simulation only reachable through validation checks; kernel in Increment 4 → **Simulation Workbench** and kernel in Increment 1 | ADR-0005, SIMULATION_ENGINE §5, roadmap Increment 1, UC-S |
| Batfish as de facto network simulator → one engine among several behind an **engine contract** (ADR-0014), plus in-house **L2 engine** (ADR-0015), services, capacity and security engines, and a **lab runner** (ADR-0007) | SIMULATION_ENGINE §2–3, NETWORK_SIMULATION §1–2 |
| 15 capabilities excluded or "not evaluated" without a path → each classified (CORE MVP / POST-MVP / ADVANCED OPTIONAL / EXTERNAL / OUT OF SCOPE); permanent exclusions limited to six non-credible or unsafe claims | MASTER_SPEC_RECONCILIATION §5, FR-090 – FR-116, roadmap Increments 4–8 |
| Training frozen permanently → **professional training** is an Increment 7 product capability on the scenario engine | ADR-0013, FEATURE_DECISIONS, UC-T, FR-104 |
| No defined MVP → **MVP = Increments 0–3**, covering all three pillars at MVP depth; DR pull-in is decision D-10 | MASTER_SPEC_RECONCILIATION §6, roadmap overview |

## 3. Inconsistencies reviewed

| Area | Inconsistency found | Resolution |
|---|---|---|
| ADR status vs PR status | Commit `7f2a0aa` marked all ADRs "Accepted" and all documents "Approved" from an in-session "Approve all", while the PR had no independent review and unresolved findings | All ADRs and documents reverted to **Proposed**; history recorded in the ADR decision register; the checker rejects `Status: Accepted/Approved` |
| Product owner decisions | D-01 was marked approved with the master specification unseen; D-05 and D-07 conflicted with the vision; new decisions were needed | Decision register: D-01 **open**; D-05 and D-07 revised; D-10 – D-13 added; the earlier "approve all" recorded as a provisional preference only |
| Batfish spike | ADR-0004 was "Accepted, conditional on spike" and D-09 "accepted", yet **no spike was performed** | ADR-0004 states "spike NOT performed"; S1–S4 defined with go/no-go; roadmap gates Batfish-dependent Increment 2 tasks on it; D-09 open; AC-2.18 requires linked artifacts; global DoD 11 forbids claims without artifacts |
| Roadmap dependencies | UC-02's cutover window depended on Increment 4 although UC-02 was claimed in Increment 2; the kernel came after use cases needing time; Increment 2 did not gate on the spike; DR's real dependency (Increment 1 only) was hidden | Kernel moved to Increment 1; dependency graph added; explicit gates (O-1, O-2, spike); DR parallelization noted for D-10 |
| Revision semantics | CX-2; migration "linear chain + dedup" impossible under content-ID revisions | §1 CX-2 |
| Fidelity and aggregation | CX-1; F4 limited to emulation while real isolated execution was needed; fidelity matrix lacked the reassessed capabilities | §1 CX-1; F4 redefined as "emulated or executed in isolation"; matrix extended (SIMULATION_FIDELITY §3) |
| Security and tenant isolation | CX-3; lab tier lacked customer-image isolation detail; risk acceptance lacked a separate permission; revisions were mutable by the runtime role | §1 CX-3; SECURITY_AND_ISOLATION §6; `change:accept-risk`; INSERT-only revisions (AC-1.12) |
| Acceptance criteria | No explicit tests for the corrected decisions; 15 FRs and NFRs without dedicated ACs; numbering tied to the old phases | Explicit ACs added (§1); missing ACs added (REQUIREMENTS_TRACEABILITY §5 T1); renumbered (mapping below) |
| Product requirements traceability | None existed | REQUIREMENTS_TRACEABILITY created; mechanically checked (§5) |

**AC renumbering map (old → new)** for reviewers of the first draft: old AC-4.1/4.2 → AC-1.18/1.19; old AC-4.5 → AC-1.20; old AC-4.3, 4.4, 4.6, 6.5 → AC-3.7, 3.8, 3.9, 3.10; old AC-5.1–5.5 → AC-4.1–4.5; old AC-6.6 → AC-6.6 (unchanged); old AC-7.1–7.4 → AC-8.1–8.4; old AC-3.4 (VLAN) → AC-2.16 plus AC-3.4. All other IDs are unchanged in meaning.

## 4. Unverified assumptions and unavailable infrastructure

Nothing below has been verified. No document may present it as verified.

| # | Assumption or item | Status | How it gets verified |
|---|---|---|---|
| U1 | Master specification content | **Not available** | D-01 |
| U2 | Batfish suitability: question availability at the pinned version, vendor coverage for D-03, memory and time on 300 devices, maintenance cadence | **Not performed** | Spike S1–S4 (Increment 2 task 1), AC-2.18 |
| U3 | Batfish exposes the parsed L2/STP structures needed by the L2 engine | Unknown | Spike S3; fallback: profile-specific extractors |
| U4 | Steady-state STP results can be calibrated against Linux bridge/mstpd, and vendor deviations documented | Unknown | Increment 5 AC-5.1 |
| U5 | Size and performance targets (NFR-02/03, 2,000-node UI, Batfish 8–16 GiB) | **Unmeasured targets** | Spike S2, Track O-5, AC-2.20 |
| U6 | KMS/HSM availability at customers; file-KEK operations in air-gapped installs | Unknown | D-12, AC-2.13, AC-2.21 |
| U7 | Licensing of GPL lab tooling distribution; Sigma content (DRL), pySigma (LGPL); OCSF schema usage | Not reviewed | Track O-9 |
| U8 | Customer willingness to supply L1 neighbour data, flow requirements, demands, durations | Hypothesis | Pilots; assumptions shown in envelopes |
| U9 | Effort estimates (MVP ≈ 40 weeks) | Planning estimates | Re-estimated after each increment |
| U10 | Docker daemon, containerlab, Batfish, Kubernetes/Helm, Playwright browser tests | **Unavailable in this review environment.** No Compose, cluster, Batfish or browser test was run. | CI and the Increment 2 spike |
| U11 | GitHub CI result for this branch | First observed on `1d6d2f1`: `dependency-audit` and `protocol-lab` passed; `test` and `kubernetes-isolation` failed in the container build, as on `main`. Root cause: the image's OpenSSL assertion compared `ssl.OPENSSL_VERSION_INFO[:3]`, which is `(3, 5, 0)` for every OpenSSL 3.5.x, so it could never pass. A second issue: the local OpenSSL 3.5.9 backport downgraded vendor 3.5.10-r0. Fixed on this branch by parsing `ssl.OPENSSL_VERSION`, retiring the OpenSSL backport and switching to version floors (`docs/security-backports.md`). | PR checks on the fix commit |

## 5. Validation performed in this review

| Check | Command | Result |
|---|---|---|
| Existing test suite (SQLite) | `python -m unittest discover -s tests -v` | **115 tests: 112 passed, 3 skipped** (PostgreSQL-dependent: `test_postgres`, `test_migrate`, `test_production_postgres`). The `ERROR:root:Scheduled project evaluation failed` log line is an intentional malformed-fixture case inside a passing test (per audit PRODUCTION_READINESS). |
| Skipped PostgreSQL tests | Same three test files with `CYBERFORGE_DATABASE_URL` pointing at a disposable local PostgreSQL **16.15** cluster (trust auth, loopback, deleted afterwards) | **3/3 passed** |
| Documentation consistency | `python3 scripts/check_architecture_docs.py` (added in this review) | Relative links resolve; every non-withdrawn FR/NFR traced; every cited FR, AC and ADR exists; roadmap AC ranges exist; no Accepted/Approved status; no stale ADR file names; phases within 0–8; every ADR has a Proposed status. Final result recorded in the PR description. |
| Not run | Browser E2E (Playwright not installed), Compose/Helm/kind, Batfish, containerlab, CI | See U10 |

No product code was changed. The only new executable file is the documentation checker.

## 6. Required before independent approval

1. An independent architectural reviewer (not the author) reviews the revised ADRs 0002, 0003, 0007, 0011, 0013 and the new 0014, 0015.
2. Product owner decisions D-01 (requires the specification text), D-02 – D-13 recorded in a signed-off review, not in chat.
3. Codex (or equivalent) re-review of the corrected sections, with no unresolved findings.
4. CI green on the PR head.
5. Only after 1–4: ADR statuses move to Accepted in a dedicated commit referencing the approval record. The spike outcome (D-09) is recorded before ADR-0004 can be accepted unconditionally.

## 7. Project Phase 2 finalization findings (2026-12-02)

Evidence is the specification text at `2a57df8` unless stated otherwise. Each finding was corrected in the specification and given acceptance criteria. None is implemented; all criteria are future tests.

| ID | Finding and evidence | Correction | AC |
|---|---|---|---|
| F-01 | `entity_versions`/`manifests` had **global** content-hash PKs (TARGET_ARCHITECTURE §6 at `2a57df8`): incompatible with per-tenant RLS (a shared row has one `tenant_id`) and a cross-tenant existence oracle via dedup conflicts and timing | Tenant-scoped `(tenant_id, hash)` keys; dedup within tenant only | AC-1.31 |
| F-02 | `engine_cache` key lacked tenant, vendor-profile versions, assumption overrides, seed and redaction epochs: cross-tenant reuse and stale hits | Complete `inputs_digest`; tenant-scoped (TARGET_ARCHITECTURE §6.3) | AC-1.32 |
| F-03 | Batfish snapshot key `sha256(manifest_id + adapter_version)` (NETWORK_SIMULATION §3) had no tenant | Per-tenant snapshots, random names, no reuse | AC-2.22 |
| F-04 | GC unspecified; a sweep could race a dedup-hitting materialization | Per-tenant mark-and-sweep with grace period and shared/exclusive advisory lock | AC-1.33 |
| F-05 | Materialization transaction boundaries unspecified | Single transaction incl. branch CAS; idempotency key; blobs first | AC-1.34 |
| F-06 | Change-set composition could be read as mutating inputs | Composition creates a new change set | AC-3.9 |
| F-07 | A gating check with partial coverage (budget) and no violation could be read as PASS | `NOT_EVALUATED (partial)`; `PASS` requires full coverage | AC-1.35 |
| F-08 | Cancellation undefined | Run states; cancelled → `INCOMPLETE` unless FAIL | AC-1.36 |
| F-09 | Cross-engine version mixing within a run possible | Run pinning of manifests, engines, profiles, seed | AC-1.37 |
| F-10 | Engine timeout mapped to `UNKNOWN` (NETWORK_SIMULATION at `2a57df8`), contradicting ADR-0003's "could not look" vs "could not understand" | Engine failures/timeouts → `NOT_EVALUATED` | AC-1.38 |
| F-11 | Worker tenant binding unspecified (jobs could run under the wrong tenant) | Immutable job tenant; per-job tenant context; no `BYPASSRLS` | AC-O.11 |
| F-12 | Logs, traces, metric labels, exports and webhooks not covered by leakage controls | IDs-only logs and labels; short-lived tenant-bound export links | AC-2.23 |
| F-13 | Workspace deletion incomplete (caches, snapshots, keys, backups) | Tracked deletion job + crypto-shredding + verification | AC-O.12 |
| F-14 | Audit integrity relied on grants only | Per-tenant hash chain, offline verification | AC-O.13 |
| F-15 | Upload and parser resource exhaustion (zip bombs, pathological configs) not bounded | Upload limits, per-job engine limits | AC-2.24 |
| F-16 | Workbench capabilities from the product brief (manual creation, interactive config, replay, comparison, troubleshooting, in-scenario changes) unspecified | SIMULATION_ENGINE §10–12; FR-117 – FR-123 | AC-1.39 – AC-1.42, AC-2.25, AC-2.26 |
| F-17 | Capability areas (cloud/hybrid, IPAM, identity, OT, incident response) absent from the domain model | INFRASTRUCTURE_DOMAIN_MODEL §3.8; FR-124 – FR-129 | AC-1.43, AC-1.44, AC-2.27, AC-2.28, AC-3.14, AC-5.7, AC-6.9, AC-7.5 |
| F-18 | Batfish maintenance status stated from search results only; a search suggested no releases since 2023 | Primary-source check: active PyPI and Docker Hub releases (ADR-0004); version-pairing risk recorded; spike S4 | AC-2.18 |
| F-19 | Internal "Phase N" collided with external project phases | Renamed Increments 0–8 | checker |
| F-20 | ADRs lacked uniform sections (problem statement, dependencies, verification, reconsideration triggers) | All 15 rewritten to the template; the checker enforces the sections | checker |

## 8. CI status at the end of Project Phase 2 finalization

See `docs/reviews/PHASE_2_COMPLETION_REPORT.md` §4 for exact runs and job results. Summary: the OpenSSL root cause is fixed. The only remaining failure is the image vulnerability gate (CVE-2026-119586, SQLite CLI, no upstream fix), which needs decision D-14. No suppression was added.
