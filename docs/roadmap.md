# Technical and functional roadmap

Historical planning record. For current behavior and release decisions use the [acceptance record](release-acceptance.md) and [deployment guide](production.md).

> **Note (2026-12-02):** A proposed replacement is under corrective architectural review in [roadmap/IMPLEMENTATION_ROADMAP.md](roadmap/IMPLEMENTATION_ROADMAP.md). It supersedes this file only after independent approval. See [architecture/README.md](architecture/README.md).

Source of planning: CyberForge space, roadmap v1.0. This repository starts from an empty main (only .gitignore); this alpha is a vertical slice, not the completed MVP. Prefer defensive outcomes and avoid unnecessary modules.

| Phase | Scope | Status |
| --- | --- | --- |
| 0 | Existing repository baseline, data contracts, threat model | Baseline inspected; formal ADR/threat model pending |
| 1 | CSV assets, components, projects, RBAC, audit | CSV assets and single-operator projects scaffolded; components, RBAC, audit pending |
| 2 | Graph, immutable snapshots, blast radius | Directed dependencies, interactive topology and redundancy groups (any-of prerequisites) implemented; capacity and failover timing are not modeled |
| 3 | CVE intelligence and prioritization | Imported exact-version advisory candidates; NVD/OSV/KEV/EPSS, vendor version matching pending |
| 4 | Kubernetes labs, evidence and scoring | Two curated exercises and fixed Job orchestration scaffolded; isolated controller, real lab networking and reconciliation pending |
| 5 | Reporting, acceptance, pilot | JSON report and unit tests; real end-to-end/benchmarks/pilots pending |
| P1 | SBOM, patch planning, EML and malware evidence, contextual labs | Offline metadata foundation; deeper safe static analysis and workflows pending |
| P2 | Integrations, dynamic malware sandbox, AI, high fidelity | Deferred until commercial/security validation |

## Acceptance gates

- CSV preview + atomic commit, repeat import without duplicates, 1,000-row fixture, errors by row.
- Asset/component identity and provenance; relationships with redundancy and cycles; snapshot immutability.
- CVE source evidence, vendor backport handling, unknown versions remain unknown; explain risk.
- Two meaningful defensive labs launched from UI; tests of cleanup, restart reconciliation, TTL, network isolation and quotas.
- RBAC/tenant separation in every object access, audit, artifact controls and backup/restore.
- 1,000 assets import ≤60 s, 5,000 edges simulation ≤5 s on documented hardware; lab launch ≤120 s; proposed objectives, not measured.
- Helm and OrbStack smoke tests; release only after integration and security review.
- Reports with evidence, assumptions, scores and mitigations.

## Architecture evolution

Current: FastAPI modular service, SQLite, static web UI, Kubernetes Jobs for benign synthetic evidence. Next: PostgreSQL migrations, OIDC/RBAC, independent job controller with persisted reconciliation, network-policy enforcement and dedicated execution environment, graph UI, package inventory. Never run real malware on the API cluster. Use vendor sources with license/rate-limit review and explicit freshness; no live production scanning or changes by default.

## Alpha 0.2 progress

- Zone-filtered SVG topology with selectable nodes, capped at 150 visible nodes.
- Optional PostgreSQL persistence with row locking and concurrent-write CI test; existing SQLite migration and normalized relational schema pending.
- Explicit public NVD/KEV/EPSS CVE and OSV package lookups with evidence stored separately; automated ingestion, applicability matching and source rate-limit/cache policy pending.
- Snapshot-bound exercises with context and logical impact, five curated templates; richer multi-step evaluation and network replicas pending.
- Optional separate PostgreSQL-backed controller, API token disabled in controller mode, deterministic job IDs and stop reconciliation. Dedicated execution namespace/cluster, stronger isolation, expiry/recovery policies, and production quotas pending.
- API journey, controller, intelligence fixtures, and PostgreSQL concurrency tests; Helm rendering added to CI.

## Alpha 0.3

Implemented inventory-linked OSV candidate refresh (public opt-in, bounded/cache), offline transactional SQLite→PostgreSQL migration, configured tenant RBAC and bounded audit, separate lab namespace and controller job permissions, namespace quota and lifecycle expiry. Tests cover tenant isolation, read-only permissions, private package exclusion and migration idempotence/conflicts. Remaining release gates: live source validation, vendor-specific CPE and backport matching, identity provider and immutable audit, cluster-level isolation for untrusted workloads, end-to-end live OrbStack deployment and commercial pilot. No live malware execution.

Live HTTP smoke script added (CI local mode and operator-run Kubernetes mode). Production isolation and actual OrbStack validation remain release gates.

## Unified 0.4
Integrated PR #1's declarative catalog, progressive missions, recovery assessment, evidence heuristics, patch impact, local mentor and navigation into PR #2. Recovery uses the canonical graph; controller can reconcile synthetic per-asset deployments. Real service protocols, browser E2E and live OrbStack isolation remain open.

## P0–P3 advanced training
Added an initial incident command center, four advanced tabletop labs, custom snapshot incidents, visual topology editor, architecture heuristics and personal competency reports. See docs/advanced-training.md. Production and live browser gates remain open.

## P4–P5
Implemented initial Scenario Studio, collaborative incidents with role-based actions, and six specialized sector scenarios. AI drafting is opt-in; production defaults to disabled and requires an approved HTTPS provider to enable. Manual authoring remains available. Real-time multi-user push, external identity provisioning and live model/staging validation remain open. See docs/sector-training.md.

## P6–P11
Initial implementations of fixed service fixtures, adaptive logical incidents, snapshot resilience assessment, SOC evidence workspace, comparative architecture what-if analysis and learning paths. Real protocol fidelity, independent staging checks and production validation remain open. See docs/enterprise-training.md.

## 0.9 validation
Real disposable protocol suite, incident-scoped normalized log imports, exhaustive single-failure assessment, Chromium E2E and cluster isolation/restore verification. Production release remains gated on representative deployment and independent review. See docs/validation.md.

## P12, P13, P14, P16, P18, P19
Initial connected range, offline IaC metadata import, scheduled modeled regression gates, control evidence themes, versioned declarative SDK and project governance/export. Remaining: full enterprise orchestration, authoritative framework mapping, provider-specific SSO/SCIM validation and managed integrations. P15 and P17 intentionally not included.

Optional browser SSO implementation, range desired-state checkpoints, evidence-weighted SDK score, explicit IaC dependency inference and offline CI gate added. The candidate adds scoped SCIM Users and signed webhooks. Customer IdP and receiver validation remain open.

P16 includes related official article/category/control references for traceability, not complete coverage or legal validation.

## 1.0.0-rc.1 stabilization
Versioned migrations, pooling, scheduler audit, regression identity, concurrent range tests, real browser SSO validation, observability and release engineering gates. Feature freeze; outstanding acceptance and remaining capability limitations are documented in docs/release-acceptance.md. Do not tag stable until verified.

## Redundancy groups
depends_on links can carry an optional redundancy group. Links from the same dependent with the same group are any-of: the dependent fails only when every member fails. One propagation engine serves simulation, patch planning, incidents, drills, single-failure assessment, design comparison and regression checks. Simulations report dependents running on reduced redundancy, and the architecture review flags groups whose members share a prerequisite (common-mode failure). Data without groups behaves as before. Capacity, partial degradation and failover timing remain unmodeled. See docs/product-strategy.md.
