# Project Phase 4 readiness

**Assessment:** the contracts that the remediation plan's **independent checkpoint 1** requires are
corrected and backed by diagnostic fixtures, so they are ready for that checkpoint. Project Phase 4
is **not authorized to start** until an independent reviewer completes checkpoint 1. This document
does not authorize it.

Source of the checkpoints: [REMEDIATION_PLAN](../phase-3/REMEDIATION_PLAN.md#independent-checkpoints).
Project Phase 4 scope and simplifications: [IMPLEMENTATION_ROADMAP, Project Phase 4 scope and entry
gates](../../roadmap/IMPLEMENTATION_ROADMAP.md).

## Checkpoint 1 · before formal integrated Project Phase 4

| Requirement (REMEDIATION_PLAN) | State | Evidence |
|---|---|---|
| Mark the scope of the intended synthetic reference estate | Done | Roadmap section "Project Phase 4 scope and entry gates": bounded synthetic estate of PHASE_4_PROOF_OF_CONCEPT, no customer data |
| Revised normative contract: ENG-01 | Ready for review | C1 – C3; T01 – T22; SQL races |
| Revised normative contract: SIM-01 | Ready for review | C6 – C9; timelines |
| Revised normative contract: NET-01 | Ready for review | C5; N1 – N4 |
| Revised normative contract: DOM-01, DOM-02 | Ready for review | C10, C11; identity, lifecycle, I1 – I6 |
| Revised normative contract: DATA-02 | Ready for review | C4; SQL fencing on PostgreSQL 16 |
| DOM-03 (kernel claim) | Ready for review | C12; H1 – H4 |
| SEC-01 (shared jobs or data) | Ready for review | C13; 31-op matrix |
| Resolve DATA-01 or keep physical GC disabled | GC disabled; storage workspace-scoped | C14; TARGET_ARCHITECTURE §6.4 |
| Another reviewer derives expected answers from the counterexamples | **Pending** | INDEPENDENT_REVIEW_BRIEF |
| "A revised document alone cannot close an experimental gate" | Acknowledged | Every contract stays unverified on product code until its E-experiment passes |

## Checkpoint 2 · before affected implementation

Not started. It requires E01 – E11 results for the minimum slice and E12 measurements on the target
local profile. The fixtures here can serve as frozen oracles for parts of E01, E02, E03, E07, E09,
E10 and E11; they do not replace those experiments.

## Checkpoint 3 · before a customer pilot or release

Not started and not in scope. It needs:
- REL-01: the gate is green from `6d67909` with SQLite removed; D-14 recorded as APPROVED (2026-12-03);
  sub-High matches still to be triaged
- the conditional owner decisions taking effect (D-03, D-04, D-05, D-10, D-12, D-13; D-09 after spikes)
- SEC-02 and SEC-03 verification
- Track O gates O-1, O-2, O-3, O-4 and O-10
- a promoted artifact that matches the tested one

## Priority order inside Project Phase 4 (if authorized)

1. ENG-01, DATA-02 (E07, E11): one fenced worker path and one sealed verdict, before any engine work
   publishes results.
2. SIM-01, NET-01 (E03, E04, E06): effective-state-bound engine requests and the full flow universe.
3. DOM-01, DOM-02, DOM-03 (E01): import identity, completeness and software state on the reference estate.
4. SEC-01 (E09): workspace authorization on real roles before a second workspace shares a worker.
5. DATA-01 (E02): storage workspace-scoped, GC report-only throughout Project Phase 4.

## Explicit non-goals

The following are not in Project Phase 4:
- large-scale simulator implementation
- plugin loading
- destructive GC
- cross-workspace deduplication
- vendor breadth beyond the reference profiles
- customer emulation
- customer data
- legacy migration
- production use
