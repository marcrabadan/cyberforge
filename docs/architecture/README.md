# CyberForge target specification: reading guide

**Status:** Proposed. **Under corrective review in PR #7; not approved.** Baseline revision `b6cc1b8` (1.0.0-rc.1 plus the independent audit in `docs/audit/`). The corrective review resolved the Codex findings and restored the product identity ([ARCHITECTURE_REVIEW_RESOLUTION](ARCHITECTURE_REVIEW_RESOLUTION.md)). Independent approval is still pending. Decision D-01 was resolved on 2026-12-03 by adopting the brief-stated baseline in place of a master specification (alternative (a)).

**Product identity:** CyberForge is an **Enterprise Infrastructure Simulation, Architecture Validation and Cyber Defence Platform** ([MASTER_SPEC_RECONCILIATION](MASTER_SPEC_RECONCILIATION.md)). Change validation is a primary commercial workflow, and infrastructure simulation is a fundamental capability.

**Supersedes on approval:** `docs/roadmap.md`, the architecture sections of `docs/wiki/Architecture.md`, and the feature matrix in `docs/product-strategy.md` §5.

These documents form **one specification**. On disagreement, the precedence below decides, and the disagreement is a defect to fix in the lower-precedence document.

| Precedence | Document | Owns |
|---|---|---|
| 1 | [adr/](adr/) | Individual decisions (all Proposed) and the decision register |
| 2 | [SIMULATION_FIDELITY](SIMULATION_FIDELITY.md) | What any result may claim; verdict aggregation |
| 3 | [MASTER_SPEC_RECONCILIATION](MASTER_SPEC_RECONCILIATION.md) | Product identity, capability classification, MVP boundary |
| 4 | [TARGET_ARCHITECTURE](TARGET_ARCHITECTURE.md) | Components, persistence, contracts, deployment |
| 5 | [INFRASTRUCTURE_DOMAIN_MODEL](INFRASTRUCTURE_DOMAIN_MODEL.md) · [DEVICE_CAPABILITY_MODEL](DEVICE_CAPABILITY_MODEL.md) · [SIMULATION_ENGINE](SIMULATION_ENGINE.md) · [NETWORK_SIMULATION](NETWORK_SIMULATION.md) · [CHANGE_VALIDATION](CHANGE_VALIDATION.md) · [SECURITY_AND_ISOLATION](SECURITY_AND_ISOLATION.md) | Subsystem specifications |
| 6 | [../product/PRODUCT_VISION](../product/PRODUCT_VISION.md) · [FUNCTIONAL_REQUIREMENTS](../product/FUNCTIONAL_REQUIREMENTS.md) · [ENTERPRISE_USE_CASES](../product/ENTERPRISE_USE_CASES.md) · [FEATURE_DECISIONS](../product/FEATURE_DECISIONS.md) | Product scope |
| 7 | [../roadmap/IMPLEMENTATION_ROADMAP](../roadmap/IMPLEMENTATION_ROADMAP.md) · [MIGRATION_STRATEGY](../roadmap/MIGRATION_STRATEGY.md) · [../testing/ACCEPTANCE_CRITERIA](../testing/ACCEPTANCE_CRITERIA.md) | Sequencing, migration, acceptance |
| – | [REQUIREMENTS_TRACEABILITY](REQUIREMENTS_TRACEABILITY.md) | BR → FR → component → ADR → increment → AC; gaps and contradictions |
| – | [ARCHITECTURE_REVIEW_RESOLUTION](ARCHITECTURE_REVIEW_RESOLUTION.md) | Review findings, resolutions, verification status |
| – | [AUDIT_REVIEW](AUDIT_REVIEW.md) | Verdicts on the independent audit |

## Shared vocabulary

| Term | Meaning |
|---|---|
| **Workspace** | Tenant-owned container for one modelled estate (replaces "project") |
| **Manifest** | Immutable, content-addressed model content; `manifest_id = sha256(canonical manifest)`; deduplicated |
| **Revision** | Immutable history node: `revision_id` (ULID), manifest, parents, change set, author, time, chained `revision_digest`. A → B → A gives three revisions and two manifests. |
| **Branch** | Named pointer to a revision, updated by compare-and-swap |
| **Change set** | Typed operations against a base revision; the only model write path |
| **Scenario** | Declarative timeline of injects and conditions executed by the temporal kernel (Simulation Workbench, change plans, DR, security, training) |
| **Engine** | Implementation of the engine contract (ADR-0014), registered with capability coverage and fidelity |
| **Analysis run** | Immutable execution of engines on revisions with fixed parameters |
| **Check verdict** | `PASS`, `FAIL`, `UNKNOWN`, `NOT_EVALUATED`, `NOT_APPLICABLE` |
| **Aggregate verdict** | `PASS`, `FAIL`, `UNKNOWN`, `INCOMPLETE`. A gating `NOT_EVALUATED` can never give `PASS`. |
| **Risk acceptance** | Audited human decision to proceed despite a non-`PASS` aggregate; never alters the verdict |
| **Fidelity F0–F5** | Declared · Logical · Configuration-derived · Temporal · Emulated/executed in isolation · Observed |
| **Provenance** | `declared`, `imported:…`, `inferred:…`, `observed:…`, `emulated:…`, `simulated:…` |
| **MVP** | Increments 0–3 |
| **UC-01…UC-11, UC-S, UC-T** | Enterprise workflows, Simulation Workbench, professional training ([ENTERPRISE_USE_CASES](../product/ENTERPRISE_USE_CASES.md)) |
| **BR-xx / FR-xxx / AC-x.y** | Business requirement / functional requirement / acceptance criterion |
