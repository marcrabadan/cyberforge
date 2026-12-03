# Remaining risks after Project Phase 3.1

This file lists what Project Phase 3.1 did **not** resolve. The project-wide register stays
[TECHNICAL_RISK_REGISTER](../TECHNICAL_RISK_REGISTER.md); this file does not duplicate its rows.
Rows are ordered by what they block.

## 1. Blockers (B1 – B3 reduced on 2026-12-03; the remaining blocker is independent review)

| # | Risk | Blocks | Owner role | What would close it |
|---|---|---|---|---|
| B1 | **REL-01 / D-14 (reduced 2026-12-03).** Until `dc16346` the image scan gate failed on CVE-2026-119586 (`sqlite-libs 3.54.1-r100`). From `6d67909` SQLite is removed from the production image and the unchanged gate passes on one image ID (VERIFICATION_EVIDENCE §4a). D-14 is recorded as APPROVED (SQLite removal) in PRODUCT_OWNER_DECISIONS §3, 2026-12-03. What remains: 23 matches below High are untriaged; no image has been published or promoted. | Image publication, pilots, release | Security owner | Triage of the sub-High matches as the release policy requires; promotion of the scanned digest |
| B2 | **D-01 (resolved by adoption 2026-12-03).** No master specification exists. The owner adopted the brief-stated baseline PB-01 – PB-66 instead (alternative (a)), accepting that requirements may be missing. | Nothing now; a later specification would need §9 reconciliation | Product owner | Supply the specification later if one exists |
| B3 | **Conditional owner decisions.** All of D-01 – D-14 are recorded (2026-12-03). D-03, D-04, D-05, D-10, D-12 and D-13 take effect only when their evidence or condition exists; D-09 still needs spikes S1 – S5. | The increments those decisions gate (adr/README register) | Product owner, security owner | The named spikes, experiments and ACs |

## 2. Contracts corrected on paper and in models, not in product code

| # | Risk | Consequence if the contract is wrong | Mitigation already in place | Verification |
|---|---|---|---|---|
| R1 | The diagnostic models and their fixtures were written by the same author as the contracts. Oracle independence is procedural (hand-written before running; SEC-04 vectors from OpenSSL), not organizational. | A shared misunderstanding could pass both | Counterexamples from the Project Phase 3 review reproduce on the old rules; the SEC-04 vector V1 matches the reviewer's value | Independent reviewer re-derives every fixture (INDEPENDENT_REVIEW_BRIEF) |
| R2 | Fencing (C4) and the seal (C2) were exercised on a reference schema, not the product schema with RLS. | Stale publications or double seals in the product | AC-1.45, AC-1.46 name the product test | E07, E11 |
| R3 | SEC-01 matrix runs on an in-memory model, not real PostgreSQL roles and RLS. | Sibling-workspace disclosure | AC-O.14 requires real roles | E09 |
| R4 | The full-universe flow check (C5) increases F2 work on large estates. | Budget exhaustion makes large changes `INCOMPLETE` | Budget gives `NOT_EVALUATED (partial)`, never `PASS` | E12 |
| R5 | The effective-state digest (C6) is computed per tick; no measured cost. | Interactive latency target missed | Project Phase 4 runs synchronously on a bounded estate | K1 / E03 |
| R6 | Completeness evidence (C11) depends on each adapter reporting pages and totals. | Adapters without it never propose deletions, so stale entities persist | Safe failure: `unobserved`, never deletion | E01 |
| R7 | Kernel livepatch and distribution backports are not modelled (C12). | Exposure reported `VULNERABLE` or `UNKNOWN` when actually fixed | Conservative direction | Kernel workflow trace |

## 3. Deferred with explicit gates (not needed for synthetic Project Phase 4)

| Finding | What is deferred | Gate |
|---|---|---|
| DATA-03 | Legacy and customer migration, including its experimental proof | AC-O.17 plus owner approval; no `migrate-project` in any release before then |
| SEC-02 | Restore drill, deletion ledger and KMS custody | AC-O.15 before any customer deletion or DR claim; D-12 |
| SEC-03 | Anchor key custody and external checkpoint store | AC-O.16 before any evidence-integrity claim |
| DATA-01 | Destructive garbage collection and cross-workspace deduplication | AC-1.53 with the gated sweep enabled, plus review |

## 4. Environmental limitations of this remediation

These limited the evidence that could be produced. They are not product risks.
- The authoring container could not build the repository Dockerfile. It does not trust the proxy CA
  for `apk`, and `sqlite.org`, `distfiles.alpinelinux.org` and the Grype database hosts return 403.
  Same-image build, runtime and scan evidence therefore comes from GitHub Actions only.
- GitHub Actions artifact downloads were blocked, so SBOM and scan artifacts were read through job
  logs, not as files.
- `helm` and `k3d` are not installed locally. Helm and Kubernetes isolation results come from CI only.

## 5. Not authorized

Project Phase 3.1 authorizes none of the following:
- customer data ingestion
- legacy project migration
- pilots
- image publication
- production use
- any security exception
- any ADR or Product Owner decision
