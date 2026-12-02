# ADR-0003: Multi-fidelity engines, mandatory result envelope, non-bypassable verdict aggregation

**Status:** Proposed (revised in the corrective review) · **Date:** 2026-12-02

## Context
The audit's central product finding: results were credible for their actual question (logical dependency), but the UI, reports and positioning implied more (network, timing, recovery). Mixed-revision rendering (A12) and a mixed-unit score (A13) made it worse.

The first draft's aggregation rule (any FAIL → FAIL; otherwise any gating UNKNOWN → UNKNOWN; otherwise PASS) let a gating `NOT_EVALUATED` fall through to `PASS` (Codex review). That happens in supported configurations: developer mode without Batfish, and devices on generic profiles. A change could be approved with its gating network checks never run.

## Decision
- Engines are organized by fidelity level F0–F5 (SIMULATION_FIDELITY §2), and each check declares its level.
- Every analytical response carries the **result envelope** (SIMULATION_FIDELITY §4).
- Check verdicts: `PASS`, `FAIL`, `UNKNOWN`, `NOT_EVALUATED`, `NOT_APPLICABLE`.
- **Aggregate verdicts: `PASS`, `FAIL`, `UNKNOWN`, `INCOMPLETE`**, per SIMULATION_FIDELITY §5.2. Any gating `NOT_EVALUATED` gives `INCOMPLETE`. `PASS` requires every gating check to be `PASS` or conservatively `NOT_APPLICABLE`, and at least one `PASS`.
- **Preflight** rejects runs whose gating checks cannot be evaluated (`422 profile-not-runnable`) unless the caller explicitly accepts an `INCOMPLETE` outcome.
- **Verdicts are never edited.** The first draft's waivers are replaced by **risk acceptance**, a separate, audited lifecycle step with its own permission. It leaves the verdict unchanged everywhere.
- The UI renders only from the envelope's revisions and manifests.

## Alternatives
- *Treat NOT_EVALUATED as UNKNOWN:* conflates "input not understood" with "nothing could look". Different remedies (fix input vs deploy or enable engine) justify distinct outcomes.
- *Waivers that convert to PASS:* rejected. They make `PASS` mean different things in different reports.
- *Single high-fidelity engine:* not credible or affordable (NETWORK_SIMULATION §2).

## Consequences
+ `PASS` has one meaning everywhere. + Deployments missing an engine cannot silently approve changes.
− More visible `INCOMPLETE` results in small deployments, which is honest. − Profiles must declare scope selectors carefully so `NOT_APPLICABLE` is computed conservatively.

## Verification
AC-1.7, AC-1.14, AC-1.15, AC-1.16, AC-1.17, AC-2.3, AC-2.9.
