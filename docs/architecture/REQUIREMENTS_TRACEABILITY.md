# Requirements traceability

**Status:** Proposed. Created in the corrective review; extended in Project Phase 2 finalization (BR-15 – BR-17, FR-117 – FR-139, PB links) and in Project Phase 3.1 (acceptance criteria AC-1.45 – AC-1.54, AC-2.29, AC-O.14 – AC-O.17 for the Project Phase 3 findings; per-finding traceability in `docs/reviews/phase-3-remediation/REMEDIATION_REGISTER.md`). It connects **master specification (blocked, D-01) / brief requirement (PB) → business requirement → functional requirement → architectural component → ADR → increment → acceptance criteria**, and records gaps and contradictions found while building it. Consistency is checked mechanically: every non-withdrawn FR in [FUNCTIONAL_REQUIREMENTS](../product/FUNCTIONAL_REQUIREMENTS.md) appears in §2, and every AC cited here exists in [ACCEPTANCE_CRITERIA](../testing/ACCEPTANCE_CRITERIA.md). The check script is in ARCHITECTURE_REVIEW_RESOLUTION §5.

## 1. Business requirements

Source: the product requirements stated in the corrective-review brief (2026-12-02) and `docs/product-strategy.md`. **Column "Master spec ref" stays "pending D-01": no master specification exists. D-01 was resolved on 2026-12-03 by adopting the brief-stated baseline (alternative (a)), so this column is filled only if a specification is supplied later.** The brief-stated requirements PB-01 – PB-66 that each BR serves are listed in MASTER_SPEC_RECONCILIATION §8 (column BR). Each master-spec requirement must then map to a BR here, or create a new one.

| ID | Business requirement | Pillar | Master spec ref |
|---|---|---|---|
| BR-01 | One unified, versioned model of the enterprise estate (network, compute, platforms, services, security controls, business services) | All | pending D-01 |
| BR-02 | Simulate infrastructure behaviour under failures, changes and time, across layers, at stated fidelity | Simulate | pending D-01 |
| BR-03 | Validate proposed changes before execution, with verdicts, witnesses and evidence (primary commercial workflow) | Validate | pending D-01 |
| BR-04 | Validate and compare architectures; identify single points of failure | Validate | pending D-01 |
| BR-05 | Resilience: DR plan validation, capacity, latency and cost analysis | Simulate / Validate | pending D-01 |
| BR-06 | Network behaviour: L3, L2 (VLAN, STP, loops), DNS and DHCP | Simulate | pending D-01 |
| BR-07 | Cyber defence: exposure, security regressions, attack scenarios, synthetic telemetry, detection and IDS/IPS coverage, endpoints | Defend | pending D-01 |
| BR-08 | Practical professional training on realistic infrastructure | Defend | pending D-01 |
| BR-09 | Custom infrastructure scenarios | Simulate | pending D-01 |
| BR-10 | Trustworthy, reproducible, honestly labelled results | All | pending D-01 |
| BR-11 | Extensible to higher-fidelity simulation, emulation and real isolated execution without replacing the model | All | pending D-01 |
| BR-12 | Enterprise security: tenant isolation, secret protection, auditability, self-hosting and air-gap | Platform | pending D-01 |
| BR-13 | Integration with enterprise tooling (imports, CI, SIEM, webhooks) | Platform | pending D-01 |
| BR-14 | Server, OS, application and device lifecycle: patching, firmware, hardware replacement, compatibility | Simulate / Validate | pending D-01 |
| BR-15 | Cloud and hybrid infrastructure in the same model as on-premises estates | Simulate / Validate | pending D-01 |
| BR-16 | Critical infrastructure (OT) modelling and defensive security exercises | Defend | pending D-01 |
| BR-17 | Incident response: containment and recovery actions simulated on the model | Defend | pending D-01 |

## 2. Matrix: FR → BR → component → ADR → increment → AC

Components refer to TARGET_ARCHITECTURE §3.1 packages (`eng.` = `engines/`).

| FR | BR | Component(s) | ADR | Increment | AC |
|---|---|---|---|---|---|
| FR-001 | BR-01, BR-10 | model | 0002 | 1 | AC-1.1, AC-1.11, AC-1.13 |
| FR-002 | BR-01 | model | 0002 | 1 | AC-1.2 |
| FR-003 | BR-01, BR-03 | changes, model | 0002 | 1 | AC-1.3, AC-1.51 |
| FR-004 | BR-10 | model | 0002 | 0, 1 | AC-0.1, AC-1.3, AC-O.17 |
| FR-005 | BR-03 | model | 0002 | 1 | AC-2.10 |
| FR-006 | BR-10 | model, ingest | 0003 | 1 | AC-1.24 |
| FR-007 | BR-01 | model | 0002 | 1 | AC-1.1 |
| FR-008 | BR-01 | model, jobs | 0002 | 1 | AC-1.25 |
| FR-009 | BR-10, BR-12 | model | 0002 | 1 | AC-1.12 |
| FR-010 | BR-01, BR-13 | ingest | 0002 | 1 | AC-0.2, AC-1.3 |
| FR-011 | BR-01, BR-13 | ingest | 0002 | 1 | AC-1.4, AC-1.50 |
| FR-012 | BR-01, BR-14 | ingest | 0002 | 1 | AC-1.3 |
| FR-013 | BR-01, BR-06 | ingest, eng.network | 0004, 0011 | 2 | AC-2.6, AC-2.7 |
| FR-014 | BR-01, BR-06 | ingest | 0015 | 2 | AC-2.16 |
| FR-015 | BR-01, BR-13 | ingest | 0002 | 2 | AC-2.19 |
| FR-016 | BR-14 | ingest | 0002 | 3 | AC-3.13 |
| FR-017 | BR-03 | ingest, changes | 0008 | 3 | AC-3.6 |
| FR-018 | BR-05 | ingest | 0003 | 4 | AC-4.5 |
| FR-019 | BR-01 | ingest, model | 0002 | 1 | AC-1.1, AC-1.4, AC-1.50, AC-1.51 |
| FR-020 | BR-01 | model | 0002, 0008 | 1–7 | covered per entity by increment ACs |
| FR-021 | BR-02 | eng.logical | 0008 | 1 | AC-1.6 |
| FR-022 | BR-02, BR-06 | eng.logical, eng.network | 0008, 0014 | 3 | AC-3.1, AC-3.2 |
| FR-023 | BR-10 | profiles, validation | 0003, 0014 | 2 | AC-1.16, AC-2.9 |
| FR-024 | BR-07 | model | 0009 | 6 | AC-6.1 |
| FR-025 | BR-05 | model | 0005 | 4 | AC-4.1 – AC-4.4 |
| FR-030 | BR-02 | eng.logical | 0008 | 1 | AC-1.6, AC-1.7 |
| FR-031 | BR-04 | eng.logical | 0008 | 1 | AC-0.8, AC-1.7 |
| FR-032 | BR-04, BR-06 | eng.network, eng.logical | 0004, 0014 | 3 | AC-3.3 |
| FR-033 | BR-03, BR-06 | eng.network | 0004 | 2 | AC-2.1, AC-2.2 |
| FR-034 | BR-03, BR-07 | eng.network | 0004 | 2 | AC-2.1 |
| FR-035 | BR-03, BR-06 | eng.network | 0004 | 2 | AC-2.4 |
| FR-036 | BR-02, BR-09 | eng.temporal | 0005 | 1 | AC-1.18, AC-1.20, AC-1.48, AC-1.49 |
| FR-037 | BR-14 | eng.temporal, eng.logical | 0005 | 3 | AC-3.7 |
| FR-038 | BR-05 | eng.temporal, validation | 0005 | 4 | AC-4.1 – AC-4.4 |
| FR-039 | BR-07 | eng.security | 0009 | 6 | AC-6.1 – AC-6.3 |
| FR-040 | BR-07 | eng.security | 0009 | 6 | AC-6.8 |
| FR-041 | BR-11 | eng.lab | 0007 | 8 | AC-8.1 – AC-8.4 |
| FR-042 | BR-02, BR-09 | eng.temporal, scenarios | 0005 | 1 | AC-1.19 |
| FR-050 | BR-07, BR-14 | vuln | 0010 | 0, 3 | AC-0.4, AC-3.8, AC-1.52 |
| FR-051 | BR-07, BR-10 | vuln | 0010 | 0 | AC-0.4 |
| FR-052 | BR-07 | vuln | 0003 | 0 | AC-0.3 |
| FR-053 | BR-07 | vuln, eng.network | 0014 | 3 | AC-3.10 |
| FR-054 | BR-07, BR-03 | vuln, validation | 0014 | 3 | AC-3.10 |
| FR-055 | BR-07 | vuln (existing intelligence) | – | – | existing suite (`tests/test_intelligence.py`, `tests/test_vulnerability.py`) |
| FR-060 | BR-03 | changes | 0002 | 1 | AC-1.17, AC-1.28 |
| FR-061 | BR-03 | changes | 0002 | 1–5 | per-op ACs: AC-1.20, AC-2.4, AC-3.4, AC-3.7, AC-4.6, AC-5.2 |
| FR-062 | BR-03 | validation | 0003 | 1 | AC-1.15, AC-1.16, AC-1.54 |
| FR-063 | BR-03, BR-10 | validation | 0003 | 1 | AC-1.14, AC-1.15, AC-1.22, AC-1.45, AC-1.47 |
| FR-064 | BR-03, BR-04 | validation | 0003, 0014 | 1, 2 | AC-1.8, AC-2.5 |
| FR-066 | BR-03 | changes, validation | 0002 | 3 | AC-3.9 |
| FR-067 | BR-03 | changes | 0002 | 2 | AC-2.10 |
| FR-068 | BR-04 | validation | 0003 | 3 | AC-3.5 |
| FR-069 | BR-13 | api, cli | 0003 | 2 | AC-2.9 |
| FR-070 | BR-10 | validation, api | 0003 | 0, 1 | AC-1.10, AC-1.13 |
| FR-071 | BR-10 | ui | 0003, 0012 | 0 | AC-0.5 |
| FR-072 | BR-10 | ui | 0003, 0012 | 1 | AC-1.10, AC-1.23 |
| FR-073 | BR-03 | reports | 0003 | 1 | AC-1.10 |
| FR-074 | BR-01 | ui | 0012 | 2 | AC-2.20 |
| FR-075 | BR-10 | validation, ui | 0003 | 0 | AC-0.6 |
| FR-080 | BR-12 | platform | – | – | existing suite (`tests/test_production.py`, `tests/test_provisioning.py`, `tests/test_access_correlation.py`) |
| FR-081 | BR-12 | platform | 0011 | O | AC-O.1 |
| FR-082 | BR-12 | platform | 0011 | 1 | AC-1.27, AC-O.3 |
| FR-083 | BR-13 | platform, jobs | 0006 | 1 | AC-1.26 |
| FR-084 | BR-12 | platform, jobs | 0006 | O | AC-O.10 |
| FR-090 | BR-06 | eng.l2 | 0015 | 2 | AC-2.16 |
| FR-091 | BR-06 | eng.l2 | 0015 | 5 | AC-5.1, AC-5.2 |
| FR-092 | BR-06 | eng.l2 | 0015 | 5 | AC-5.3 |
| FR-093 | BR-06 | eng.services | 0014 | 5 | AC-5.4 |
| FR-094 | BR-06 | eng.network, eng.services | 0014 | 3, 5 | AC-3.11, AC-5.5 |
| FR-095 | BR-05 | eng.capacity | 0014 | 4 | AC-4.6 |
| FR-096 | BR-05 | eng.capacity | 0014 | 4 | AC-4.10 |
| FR-097 | BR-05 | eng.capacity | 0014 | 4 | AC-4.7 |
| FR-098 | BR-05, BR-04 | eng.capacity, reports | 0003 | 4 | AC-4.8 |
| FR-099 | BR-07 | eng.security, eng.network | 0009, 0014 | 6 | AC-6.5 |
| FR-100 | BR-07 | model, eng.security | 0009 | 5, 6 | AC-5.5, AC-6.7 |
| FR-101 | BR-14 | validation | 0003 | 4 | AC-4.9 |
| FR-102 | BR-14, BR-11 | ingest (F5), eng.lab | 0007 | 4, 8 | AC-4.11, AC-8.5 |
| FR-103 | BR-02, BR-09 | scenarios, eng.temporal, ui | 0005 | 1 | AC-1.23 |
| FR-104 | BR-08 | training | 0013 | 7 | AC-7.1 – AC-7.4 |
| FR-105 | BR-14 | validation | 0003 | 3 | AC-3.12 |
| FR-106 | BR-11 | eng.contract | 0014 | 1 | AC-1.21 |
| FR-107 | BR-11 | eng.lab | 0007 | 8 | AC-8.1 – AC-8.4 |
| FR-108 | BR-11, BR-06 | eng.lab | 0007 | 8 | AC-5.4 (harness reference run), AC-8.4 |
| FR-109 | BR-11, BR-14 | eng.lab | 0007 | 8 | AC-8.5 |
| FR-110 | BR-11, BR-07 | eng.lab | 0007 | 8 | AC-8.6 |
| FR-111 | BR-10, BR-11 | eng.lab (CI harness) | 0007, 0003 | 2 | AC-2.17 |
| FR-112 | BR-10 | validation | 0003, 0014 | 1 | AC-1.16 |
| FR-113 | BR-03, BR-12 | changes | 0003 | 1 | AC-1.17 |
| FR-114 | BR-12 | ingest, platform.keys | 0011 | 2 | AC-2.7, AC-2.11 – AC-2.15, AC-2.29 |
| FR-115 | BR-06, BR-07 | eng.services, eng.network | 0014 | 5 | AC-5.6 |
| FR-116 | BR-05 | external adapter | 0014 | post-8 | none (priority W: deliberately unscheduled) |
| FR-117 | BR-01, BR-02 | ui, changes | 0002, 0012 | 1 | AC-1.39 |
| FR-118 | BR-02, BR-06 | ui, eng.network | 0004, 0012 | 2 | AC-2.25 |
| FR-119 | BR-09, BR-10 | scenarios, eng.temporal | 0005 | 1 | AC-1.40 |
| FR-120 | BR-10 | scenarios, validation, eng.contract | 0003, 0005, 0014 | 1 | AC-1.35, AC-1.36, AC-1.45, AC-1.46 |
| FR-121 | BR-04 | scenarios, reports | 0003 | 1, 3 | AC-1.41 |
| FR-122 | BR-10 | ui, validation | 0003 | 1–2 | AC-1.42 |
| FR-123 | BR-02, BR-09 | eng.temporal, changes | 0005, 0002 | 2 | AC-2.26 |
| FR-124 | BR-15 | ingest, eng.network | 0004 | 3, 5 | AC-3.14, AC-5.7 |
| FR-125 | BR-06 | model, validation | 0002 | 2 | AC-2.27 |
| FR-126 | BR-01, BR-07 | eng.logical, eng.security | 0008, 0009 | 1, 6 | AC-1.43 |
| FR-127 | BR-16 | model, eng.network, training | 0004, 0013 | 2, 7 | AC-2.28, AC-7.5 |
| FR-128 | BR-17 | eng.security, changes | 0009 | 6 | AC-6.9 |
| FR-129 | BR-01, BR-05 | eng.logical, eng.capacity | 0008 | 1, 4 | AC-1.44 |
| FR-130 | BR-12 | model, platform | 0002, 0011 | 1 | AC-1.31, AC-1.32, AC-O.14 |
| FR-131 | BR-01, BR-10 | model, jobs | 0002, 0006 | 1 | AC-1.33, AC-1.34, AC-1.46, AC-1.53 |
| FR-132 | BR-10 | validation, scenarios | 0003 | 1 | AC-1.37 |
| FR-133 | BR-10 | validation, eng.contract | 0003, 0014 | 1 | AC-1.38, AC-1.45 |
| FR-134 | BR-12 | platform, jobs | 0002, 0011 | O | AC-O.12, AC-O.15 |
| FR-135 | BR-12 | platform | 0011 | 1 | AC-O.13, AC-O.16 |
| FR-136 | BR-12 | ingest, eng.network | 0011 | 2 | AC-2.24 |
| FR-137 | BR-12 | jobs, platform | 0006, 0011 | 1 | AC-O.11, AC-O.14 |
| FR-138 | BR-12 | platform, reports | 0011 | 1–2 | AC-2.23 |
| FR-139 | BR-12 | eng.network | 0004, 0011 | 2 | AC-2.22 |
| NFR-01 | BR-10 | all engines | 0003, 0005 | 1 | AC-1.18; global DoD 5 |
| NFR-02 | BR-12 | api | 0001 | O | AC-O.6 |
| NFR-03 | BR-01, BR-10 | model, validation | 0001 | 1–2 | AC-1.29, AC-O.6 |
| NFR-04 | BR-12 | jobs | 0006 | 1 | AC-1.9 |
| NFR-05 | BR-12 | platform | 0011 | O | AC-O.1 – AC-O.10 |
| NFR-06 | BR-12 | ui | 0012 | 1 | AC-1.30 |
| NFR-07 | BR-12 | deployment, platform.keys | 0011 | 2 | AC-2.21 |
| NFR-08 | BR-10 | CI | 0003 | 0 | AC-2.17; global DoD 6 |
| NFR-09 | BR-11 | engines | 0014 | 1 | AC-1.21 |

## 3. Coverage by business requirement

| BR | FRs | MVP coverage (Increments 0–3) | Post-MVP |
|---|---|---|---|
| BR-01 | 001–012, 014–016, 019, 020, 074 | Full | – |
| BR-02 | 021, 022, 030, 036, 042, 103 | Full (F1, F2, F3) | – |
| BR-03 | 003, 005, 017, 033–035, 054, 060–069, 073, 113 | Full | Increment 4–5 ops |
| BR-04 | 031, 032, 064, 068, 098 | Full except cost | Cost (4) |
| BR-05 | 018, 025, 038, 095–098, 116 | None (**decision D-10**) | 4; 116 external |
| BR-06 | 013, 014, 022, 032–035, 090–094, 108, 115 | L3, VLAN domains, DNS/DHCP reachability | STP, loops, DNS/DHCP behaviour (5); real services (8) |
| BR-07 | 024, 034, 039, 040, 050–055, 099, 100, 110, 115 | Applicability, exposure, policy regressions | Scenarios, telemetry, IDS, endpoints (6); Suricata (8) |
| BR-08 | 104 | None | 7 |
| BR-09 | 036, 042, 103 | Full | Extended per increment |
| BR-10 | 004, 006, 009, 023, 051, 063, 070–072, 075, 111, 112, NFR-01/03/08 | Full | – |
| BR-11 | 041, 102, 106–111, NFR-09 | Contract and CI calibration | Lab tier (8) |
| BR-12 | 009, 080–082, 084, 113, 114, NFR-02/04–07 | Gates O-1–O-4 before pilot | O-5–O-9 |
| BR-13 | 010, 011, 015, 069, 083 | Full | SIEM export (6) |
| BR-14 | 012, 016, 037, 050, 101, 102, 105, 109 | Patching waves, firmware, replacement, port fit | Constraints and F5 import (4); microVM (8) |
| BR-15 | 124 | Import and F1 (Inc 3) | F2 conditional on spike S5 (5) |
| BR-16 | 127, 104 | OT reachability invariants (Inc 2) | OT exercises (7) |
| BR-17 | 128 | None | Inc 6 |

## 4. Use cases → requirements

| Use case | BR | Key FRs | Increment | Key ACs |
|---|---|---|---|---|
| UC-01 Import | BR-01, BR-13 | 010–016, 019 | 1–3 | AC-1.3, 1.4, 2.6, 2.19, 3.13 |
| UC-02 Core router | BR-03, BR-06, BR-14 | 033–035, 061, 105 | 2 | AC-2.4, 2.17 |
| UC-03 VLAN migration | BR-03, BR-06 | 090, 061, 091–092 (post) | 2–3 (5) | AC-2.16, 3.4 (5.1–5.3) |
| UC-04 Firewall | BR-03, BR-07 | 033, 034, 064, 114 | 2 | AC-2.1–2.3, 2.5 |
| UC-05 Kernel fleet | BR-14 | 016, 037, 050, 101 (post) | 3 (4, 8) | AC-3.7, 3.8 (4.9, 8.5) |
| UC-06 Firmware failure | BR-02, BR-14 | 036, 061 | 1–2 | AC-1.20 |
| UC-07 Compromised workstation | BR-07 | 024, 039, 040, 099, 100 | 6 | AC-6.1–6.8 |
| UC-08 DR | BR-05 | 018, 025, 038 | 4 | AC-4.1–4.5 |
| UC-09 SPOF | BR-04 | 031, 032 | 1, 3 | AC-1.7, 3.3 |
| UC-10 Compare architectures | BR-04, BR-05 | 068, 098 | 3 (4) | AC-3.5 (4.8) |
| UC-11 Simultaneous changes | BR-03 | 066 | 3 | AC-3.9 |
| UC-S Workbench | BR-02, BR-09 | 036, 042, 103 | 1 | AC-1.18–1.20, 1.23 |
| UC-T Training | BR-08 | 104 | 7 | AC-7.1–7.4 |
| Workbench capabilities (PB-51 – PB-64) | BR-01, BR-02, BR-04, BR-09, BR-10 | 117–123 | 1–2 | AC-1.39 – AC-1.42, AC-2.25, AC-2.26 |

## 5. Gaps and contradictions found while building this matrix

| # | Finding | Type | Resolution |
|---|---|---|---|
| T1 | FRs without a dedicated acceptance criterion: FR-006, 008, 015, 016, 040, 060 (stale), 074, 082, 083, 084, 102 (F5), NFR-03 (admission), NFR-06, NFR-07 | Missing AC | **Fixed:** AC-1.24 – 1.30, AC-2.19 – 2.21, AC-3.13, AC-4.11, AC-6.8, AC-O.10 added |
| T2 | FR-065 (waivers converting UNKNOWN to approval) contradicted the corrected aggregation rule | Contradiction | **Fixed:** FR-065 withdrawn; FR-113 risk acceptance |
| T3 | The first draft's FR-001 ("identical content yields identical revision ID") contradicted the history requirements and the migration's linear chain | Contradiction | **Fixed:** FR-001/009 and ADR-0002 rewritten |
| T4 | BR-05 (resilience) has no MVP coverage although DR is a regulatory driver | Scope tension | **Open:** D-10 |
| T5 | BR-08 (training) was frozen in the first draft though part of the product vision | Contradiction with vision | **Fixed:** FR-104, Increment 7 |
| T6 | BR source is the brief, not the master specification | Missing input | **Open:** D-01 |
| T7 | FR-116 (packet-level) has no increment | Deliberate | Priority W; external integration only on demand |
| T8 | Sigma rule content licences (Detection Rule License) and pySigma (LGPL) are not reviewed | Missing review | **Open:** added to Track O-9 scope (licence review) |
| T9 | FR-055 and FR-080 rely on the existing suite rather than new ACs | Acceptable | Existing tests are regression evidence; they ran green in this review (ARCHITECTURE_REVIEW_RESOLUTION §5) |
| T10 | NFR-02/03 numbers are targets with no measurement | Unverified assumption | Labelled targets everywhere; O-5 must measure them before any claim |
| T11 | Project Phase 2 finalization correctness findings F-01 – F-15 had no requirements | Missing requirement | **Fixed:** FR-130 – FR-139, ACs per ARCHITECTURE_REVIEW_RESOLUTION §7 |
| T12 | Brief-stated Workbench and capability-area requirements (PB-36 – PB-64) lacked FRs | Missing requirement | **Fixed:** FR-117 – FR-129 |
| T13 | Internal roadmap "Phase N" collided with external project phases | Ambiguity | **Fixed:** internal phases renamed Increments 0–8; external phases are "Project Phase 2/3/4" |
| T14 | Master specification requirements cannot be traced | Missing input | **BLOCKED:** D-01 |
