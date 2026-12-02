# CyberForge target specification — reading guide

**Status:** Approved (2026-12-02) for architectural review. Baseline revision `b6cc1b8` (1.0.0-rc.1 plus the independent audit in `docs/audit/`).
**Supersedes:** `docs/roadmap.md`, the architecture sections of `docs/wiki/Architecture.md`, and the feature matrix in `docs/product-strategy.md` §5. Those files stay in place, marked superseded, until the migration in [MIGRATION_STRATEGY](../roadmap/MIGRATION_STRATEGY.md) retires them.

This folder and its siblings form **one specification**. When two documents seem to disagree, the precedence below decides, and the disagreement is a defect to fix in the lower-precedence document.

| Precedence | Document | Owns |
|---|---|---|
| 1 | [adr/](adr/) | Individual binding decisions and their rationale |
| 2 | [SIMULATION_FIDELITY](SIMULATION_FIDELITY.md) | What any result may claim. Every other document defers to it on fidelity. |
| 3 | [TARGET_ARCHITECTURE](TARGET_ARCHITECTURE.md) | Components, deployment, persistence, contracts |
| 4 | [INFRASTRUCTURE_DOMAIN_MODEL](INFRASTRUCTURE_DOMAIN_MODEL.md) · [DEVICE_CAPABILITY_MODEL](DEVICE_CAPABILITY_MODEL.md) | Entities, identity, revisions, capabilities, vendor profiles |
| 4 | [SIMULATION_ENGINE](SIMULATION_ENGINE.md) · [NETWORK_SIMULATION](NETWORK_SIMULATION.md) · [CHANGE_VALIDATION](CHANGE_VALIDATION.md) | Engine semantics, network analysis, validation pipeline |
| 4 | [SECURITY_AND_ISOLATION](SECURITY_AND_ISOLATION.md) | Platform security, tenant and lab isolation |
| 5 | [../product/PRODUCT_VISION](../product/PRODUCT_VISION.md) · [FUNCTIONAL_REQUIREMENTS](../product/FUNCTIONAL_REQUIREMENTS.md) · [ENTERPRISE_USE_CASES](../product/ENTERPRISE_USE_CASES.md) · [FEATURE_DECISIONS](../product/FEATURE_DECISIONS.md) | Product scope and decisions per existing subsystem |
| 6 | [../roadmap/IMPLEMENTATION_ROADMAP](../roadmap/IMPLEMENTATION_ROADMAP.md) · [MIGRATION_STRATEGY](../roadmap/MIGRATION_STRATEGY.md) · [../testing/ACCEPTANCE_CRITERIA](../testing/ACCEPTANCE_CRITERIA.md) | Sequencing, migration, acceptance |
| — | [AUDIT_REVIEW](AUDIT_REVIEW.md) | Which audit findings were confirmed, escalated, challenged or rejected, with evidence |

## Shared vocabulary (used identically in every document)

| Term | Meaning |
|---|---|
| **Workspace** | Tenant-owned container for one modeled estate. Replaces today's "project". |
| **Model revision** | Immutable, content-addressed version of the whole infrastructure model. |
| **Branch** | Named mutable pointer to a revision (`main`, `proposal/fw-replacement`). |
| **Change set** | Ordered, typed operations against a base revision that produce a candidate revision. |
| **Analysis run** | Execution of one or more engines against one or more revisions with fixed parameters. Immutable once complete. |
| **Check** | A single validation question with a verdict (`PASS`, `FAIL`, `UNKNOWN`, `NOT_EVALUATED`). |
| **Invariant** | Workspace-defined assertion that every candidate must satisfy (e.g. "Internet zone cannot reach DB zone on any port"). |
| **Fidelity level F0–F5** | Declared · Logical · Configuration-derived · Temporal · Emulated · Observed. Defined in [SIMULATION_FIDELITY](SIMULATION_FIDELITY.md). |
| **Provenance** | Origin of a fact: `declared`, `imported:<adapter>`, `inferred:<rule>`, `observed:<source>`, `simulated:<run>`. |
| **Result envelope** | Mandatory wrapper on every analytical response: revision(s), engine versions, fidelity, assumptions, unknowns, coverage. |
| **Use cases UC-01…UC-11** | The eleven enterprise workflows in [ENTERPRISE_USE_CASES](../product/ENTERPRISE_USE_CASES.md). |
| **Phases 0–7, Track O** | Roadmap increments in [IMPLEMENTATION_ROADMAP](../roadmap/IMPLEMENTATION_ROADMAP.md). |

## Note on the master product specification

The "master product specification" referred to in the review brief was not present in the repository or in the review session. The target vision here comes from the review brief (enterprise infrastructure simulation and change validation first, cyber defence second), the existing `docs/product-strategy.md`, and the audit. [PRODUCT_VISION §8](../product/PRODUCT_VISION.md#8-challenges-to-the-master-specification) states the positions taken against common over-reach in such specifications. Decision **D-01** (approved 2026-12-02): this specification set is the target product definition. A master specification supplied later is reconciled through a superseding ADR.
