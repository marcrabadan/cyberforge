# Technical risk register

**Status:** Living document, as of the end of Project Phase 2 (2026-12-02). Likelihood and impact use H/M/L and are judgements, not measurements. "Gate" names the evidence that retires or confirms the risk.

| ID | Risk | L | I | Owner | Mitigation | Gate / trigger | Status |
|---|---|---|---|---|---|---|---|
| R-01 | Master specification contains requirements that conflict with the architecture or are missing from it | M | H | Product owner | Reconciliation procedure (MASTER_SPEC_RECONCILIATION §9); conflicts resolved by ADR | D-01 | **Open, blocked on input** |
| R-02 | Batfish vendor coverage insufficient for the D-03 set | M | H | Network eng. | Coverage gate → `UNKNOWN`; narrow vendors; alternatives (FEASIBILITY §7) | Spike S1 (G1, G2) | Open |
| R-03 | Batfish client/image version pairing is unreliable (no same-named image tags for the newest clients) | M | M | Platform | Pin by digest; compatibility smoke; pairing hypothesis tested | Spike S4 (G4, G9) | Open |
| R-04 | Batfish memory and time exceed targets at customer scale | M | H | Platform | Per-tenant sizing; NFR-03 revision; question batching | Spike S2 (G3) | Open |
| R-05 | Batfish lacks the L2/STP structures for the L2 engine | M | M | Network eng. | Profile-specific extractors | Spike S3 (G7) | Open |
| R-06 | Cloud F2 support insufficient | M | M | Network eng. | F1 only; `NOT_EVALUATED`; re-plan FR-124 | Spike S5 (G8) | Open |
| R-07 | In-house kernel or F1 too slow for interactive Workbench use | L | H | Architecture | Incremental solving; envelope narrowing | Spike K1 | Open |
| R-08 | In-house STP results wrong for vendor deviations (PVST+, defaults) without licensed images | M | M | Network eng. | Calibrate where possible; profile claims only with reference cases | AC-5.1 | Open |
| R-09 | Cross-tenant leakage through a shared component not yet identified | L | H | Security | Leakage table (SECURITY_AND_ISOLATION §3.7); cross-tenant matrix | AC-O.1, independent review | Open |
| R-10 | Redaction misses a secret form for a vendor | M | H | Security | Profile patterns + entropy detector + canary tests; import held on findings | AC-2.7, AC-2.11 | Open |
| R-11 | Redaction key custody unavailable (no KMS) at customers | M | M | Security | File KEK on a separate volume (air-gapped profile) | D-12 | Open |
| R-12 | Image vulnerability gate blocked by CVE-2026-119586 (SQLite CLI; no upstream fix) | **H (current)** | M | Security owner | Scoped VEX with expiry; remove SQLite from the production image | D-14 | **Mitigated in code 2026-12-03** (`6d67909`: SQLite removed, gate green on one image ID); D-14 recorded as APPROVED 2026-12-03; **closed in code**, pending independent review |
| R-13 | Future base-image updates break pinned security assumptions again | M | M | Platform | Version floors instead of exact pins (done); named assertions | CI | Mitigated |
| R-14 | Users read `INCOMPLETE`/`UNKNOWN` as product weakness | M | M | Product | Preflight explanations; engine availability guidance | Pilots | Open |
| R-15 | Customers lack L1 data, flow inventories, durations and demands | H | M | Product | Assumptions in envelopes; flow suggestions; zone invariants | Pilots | Open |
| R-16 | MVP estimate (~40 weeks) too optimistic | M | H | Product + Eng. | Re-estimate after each increment; spikes first | Increment reviews | Open |
| R-17 | GPL/LGPL obligations in the lab tier or dependencies (FRR, mstpd, psycopg) | L | M | Legal + Platform | Separate processes, no linking; licence review | Track O-9 | Open |
| R-18 | Lab tier escape when running customer images | L | H | Security | microVMs, network isolation, TTL, approved registry | AC-8.3, O-8 | Open (Increment 8) |
| R-19 | Specification complexity exceeds team capacity | M | H | Architecture | Anti-speculation rules (SIMULATION_ENGINE §12); increments as vertical slices | Project Phase 3 review | Open |
| R-20 | Documentation consistency mistaken for architectural correctness | M | M | Architecture | The checker is explicitly structural (PHASE_3_REVIEW_BRIEF §5); independent review | Project Phase 3 | Open |
