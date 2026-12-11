# Technical feasibility plan (Project Phase 4 spikes)

**Status:** Specification. **S1–S5 and H1 were executed on 2026-12-11 ([result record](spikes/S1-S5-H1-2026-12-11.md)). K1 and R1: see their own result records under `spikes/`.** Each spike is "done" only when its result record (template in §8) is committed and linked from the referenced ADR. Results are expected in Project Phase 4, after the independent architectural review (Project Phase 3).

**Project Phase 3.1 note.** The Project Phase 3 review restated these spikes as experiments E01 – E12
(`docs/reviews/phase-3/PHASE_4_PROOF_OF_CONCEPT.md`), which supersede the acceptance thresholds here
where they differ. Project Phase 3.1 added executable *diagnostic* fixtures for the corrected
contracts (`diagnostics/phase3_1/`, `tests/test_p31_*.py`). They are reference models, not spike
results: at Project Phase 3.1 no spike in this document had been executed, and K1 and R1 still need the product code.
R1 is extended to restricted sibling workspaces, revocation, pinned storage, deletion and audit
checkpoints (AC-1.53, AC-O.14 – AC-O.16).

## 1. Technology baseline (facts as of 2026-12-02)

"Verified" means checked in this session against a primary source (package registry, licence file in the upstream repository, container registry). "Documented" means stated by upstream documentation or secondary sources and **not** re-verified here.

| Technology | Role | Licence | Version / activity | Status | Key operational risk |
|---|---|---|---|---|---|
| Batfish (`batfish/allinone` image, `pybatfish` client) | L3 F2 engine (ADR-0004) | Apache-2.0 (PyPI metadata, verified) | pybatfish 2026.9.17.3748 (2026-09-18) and 2026.8.19.3660; image `latest` updated 2026-08-27, digest `sha256:54cb0ed94fd9a3c1…`; release tag `2025.07.07.2423`; daily `test-` builds (latest 2026-12-02) | Verified (activity); capabilities **documented only** | No same-named image tag for the newest clients (version pairing); JVM memory; no auth |
| Containerlab | Lab orchestration (ADR-0007) | BSD-3-Clause text (LICENSE in `srl-labs/containerlab`, verified) | Releases 0.73–0.79 dated Feb–Aug 2026 (release notes, documented) | Licence verified; versions documented | Privileged Docker host; NOS image licensing |
| FRRouting | Calibration oracle, lab stubs | Composite binary "GPLv2 or later" per COPYING (verified) | 10.7.0 is the newest release page found (documented); 2026 BGP/OSPF CVEs fixed in maintained branches (documented) | Licence verified | Run as separate process (no linking); GPL distribution review (Track O-9) |
| Linux network namespaces, veth, Linux bridge | Lab fabric, 802.1D STP oracle | GPL-2.0 (kernel) | Host kernel | Documented | Needs `CAP_NET_ADMIN`/root in CI runner |
| mstpd | RSTP/MSTP oracle | GPL-2.0 (LICENSE, verified) | – | Licence verified | Maintenance cadence to check in spike H1 |
| Firecracker | microVM backend | Apache-2.0 (LICENSE, verified) | 2026 releases reported by secondary sources (documented) | Licence verified | Requires KVM (`/dev/kvm`); not available on all CI runners |
| PostgreSQL 16 | System of record | PostgreSQL License (documented) | 16.15 used locally in this review | Verified (local run) | RLS performance at scale (spike R1) |
| Python / FastAPI / Uvicorn | Product runtime | PSF / MIT / BSD-3-Clause (PyPI, verified for FastAPI 0.165.0 and Uvicorn 0.55.0) | – | Verified | – |
| psycopg 3.3.9 | PostgreSQL driver (existing dependency) | **LGPL-3.0-only** (PyPI, verified) | – | Verified | Dynamic use is typical, but confirm in the Track O-9 licence review |
| univers 32.0.1 | Version ranges (ADR-0010) | Apache-2.0 AND BSD-3-Clause AND MIT (PyPI, verified) | – | Verified | – |
| React 19.3.1 / TypeScript 7.0.2 / Vite 8.4.1 / Cytoscape.js 3.35.0 | New UI (ADR-0012) | MIT / Apache-2.0 / MIT / MIT (npm, verified) | – | Verified | TypeScript 7 is a major new line: confirm toolchain compatibility in Increment 1 |
| Kubernetes / Helm | Enterprise deployment | Apache-2.0 (documented) | Existing chart lints and renders in CI (verified in CI run 46970213172) | Verified (CI) | – |

## 2. Spike S1–S5: Batfish (ADR-0004, ADR-0015; decisions D-03, D-09)

### 2.1 Version-selection procedure (reproducible)
1. On the spike date, list `batfish/allinone` tags (Docker Hub API). Choose the most recent **non-`test-`** tag, or `latest`, and record its **digest**. All runs use the digest, never the tag.
2. List pybatfish releases (PyPI). Choose the release whose date is closest to and not after the image's `last_updated`. Also run the compatibility smoke (§2.4 Q0) with the newest pybatfish. Record both outcomes.
3. *Hypothesis to confirm:* the numeric suffix in pybatfish versions (e.g. `.3748`) and `test-YYYY.MM.DD.NNNN` image tags share a build counter, which would allow exact pairing. If confirmed, prefer exact pairing.
4. Record image digest, pybatfish version, host OS and kernel, CPU model, RAM and Docker version in the result record.

### 2.2 Environment and isolation
A dedicated x86_64 host or VM, ≥ 8 vCPU and ≥ 32 GiB RAM, Docker Engine. Batfish runs with `--network` limited to a user-defined bridge reachable only from the spike driver container. Run once more with **no egress** (air-gapped behaviour). All configurations are fictional or redacted. No customer data.

### 2.3 Reference topologies (to be committed under `tests/reference/` in Project Phase 4)

| ID | Topology | Vendors | Purpose |
|---|---|---|---|
| T-FW | 3 zones (users, app, db) behind one firewall; 4 declared flows; candidate A (faithful migration), candidate B (adds an over-broad rule), candidate C (drops a required rule), candidate D (App-ID rule on a path) | PAN-OS candidate set; FRR + iptables variant as free control | UC-04; AC-2.1 – AC-2.3 |
| T-CORE | 2 core (OSPF), 2 edge (eBGP to 2 stub ISPs), 6 prefixes; candidate with one BGP neighbour missing; candidate with an incomplete interface map | FRR, Arista EOS, Cisco IOS-XE | UC-02; AC-2.4 |
| T-VLAN | 4 access, 2 distribution switches, VLANs 110/120, LAG uplinks; candidate prunes VLAN 120 from one trunk; candidate with native mismatch | Arista EOS, Cisco IOS | UC-03; AC-2.16; S3 |
| T-DUAL | Dual-homed service via 2 aggregation paths; shared-switch variant | FRR | Network SPOF; fork deactivation |
| T-SCALE | Generated 300-device leaf-spine plus edge (FRR and EOS syntax), 2,000 prefixes, 500 ACL lines | FRR, EOS | S2 memory and time |
| T-AWS | One VPC, 3 subnets, security groups, NACL, route tables, IGW, VPN gateway | AWS configuration format (as documented by Batfish) | S5 |
| T-REDACT | T-FW and T-CORE with canary secrets, redacted with HMAC tokens per profile | All above | Redaction does not reduce parse coverage |

### 2.4 Required analysis questions and expected results

| Q | Question (pybatfish at the pinned version) | Topology | Expected result (oracle) |
|---|---|---|---|
| Q0 | Initialize snapshot; `fileParseStatus`, `parseWarning`, `initIssues` | all | Per-file status available; unrecognized lines attributable to files and line numbers |
| Q1 | `reachability` for the 4 declared flows | T-FW base, A–D | Base and A: permitted as designed. B: `users→db tcp/5432` newly permitted. C: required flow denied. D: affected flows flagged by parse/feature warnings (→ CyberForge `UNKNOWN`) |
| Q2 | `differentialReachability` base vs candidate | T-FW B, C | Exactly the flows in Q1's deltas |
| Q3 | `searchFilters` (differential) on the firewall filters | T-FW B | Witness flow plus responsible rule name |
| Q4 | `bgpSessionStatus` / `bgpSessionCompatibility` | T-CORE base, candidate | Base: all sessions established. Candidate: the missing neighbour's session not established |
| Q5 | `routes` with reference snapshot | T-CORE | Critical prefixes' next hops unchanged in the faithful candidate; lost for the missing-neighbour candidate |
| Q6 | `fork_snapshot` with `deactivate_nodes`, then `reachability` | T-DUAL | Single-path deactivation keeps the flow; the shared switch's deactivation breaks it |
| Q7 | Parsed switchport/VLAN/LAG/STP structures (interface properties and related questions) | T-VLAN | Access/trunk/allowed/native VLANs and LAG membership retrievable per interface; STP priority and cost availability recorded per vendor (S3) |
| Q8 | `undefinedReferences` | T-CORE with a dangling ACL reference | Reported |
| Q9 | Cloud reachability | T-AWS | Security-group and route-table decisions match the hand-computed oracle (S5) |

**Independent oracles:**
- *FRR topologies:* run the same configs in the FRR + Linux-namespace harness (spike H1) and record RIBs, session states and ping/TCP probe results.
- *EOS:* cEOS in containerlab, if Arista's licence terms allow for the spike; otherwise documentation-derived expectations.
- *Cisco IOS-XE and PAN-OS:* hand-computed expectations, reviewed independently by two engineers before the run, with vendor documentation references.
- *AWS:* hand-computed security-group and route evaluation.

Expected results are committed **before** executing Batfish, to avoid fitting expectations to outputs.

### 2.5 Measurements
For each topology: snapshot init wall time; per-question wall time (median of 5); Batfish container peak RSS (cgroup `memory.peak`, or `docker stats` sampling at 1 s); driver CPU time. T-SCALE also scales to 100/200/300 devices to estimate the growth curve.

### 2.6 Go/no-go criteria

| # | Criterion | Mandatory? |
|---|---|---|
| G1 | Q0–Q6 and Q8 results match oracles for FRR and for at least 2 of {EOS, IOS-XE, PAN-OS}; every mismatch is explained and attributable | Mandatory |
| G2 | Parse status identifies unrecognized lines per file (the coverage gate is implementable) | Mandatory |
| G3 | T-SCALE (300 devices): init ≤ 10 min and peak memory ≤ 16 GiB on the spike host (NFR-03 target) | Mandatory (thresholds revisable by PO with evidence) |
| G4 | Digest-pinned image and client pair reproduce identical answers across 3 runs | Mandatory |
| G5 | Works with no egress | Mandatory |
| G6 | T-REDACT: parse coverage unchanged by HMAC tokens | Mandatory |
| G7 | S3: L2 structures available for EOS and IOS | Conditional: affects ADR-0015 effort, not the Batfish go/no-go |
| G8 | S5: AWS reachability matches the oracle | Conditional: gates FR-124 F2 only |
| G9 | S4: project activity in the past 12 months (releases or images); no unpatched critical issue in the service | Mandatory |

**On failure:** (a) G1 fails for one vendor → drop that vendor from D-03; (b) G3 fails → per-tenant Batfish sizing or a reduced NFR-03 envelope (PO decision); (c) G1, G2 or G9 fails broadly → alternatives in §7.

## 3. Spike S3: see §2 (Q7, G7)

## 4. Spike H1: FRR and Linux-namespace calibration harness (ADR-0007)
- **Goal:** prove that CI can produce reference results from real software.
- **Environment:** a GitHub-hosted Ubuntu runner with sudo (network namespaces); FRR packages from the distribution or FRR's official repository (record version); `mstpd` from the distribution (record version).
- **Cases:** T-CORE (FRR), T-DUAL (FRR), a 3-switch triangle with 802.1D (Linux bridge) and RSTP (mstpd).
- **Outputs:** RIB dumps (`vtysh -c "show ip route json"`), BGP summary JSON, bridge port states (`bridge -d link`, `mstpctl showport`), probe results.
- **Go:** deterministic outputs across 3 runs; runtime ≤ 10 min; teardown leaves no namespaces.
- **No-go alternatives:** a self-hosted runner, or containerlab on a dedicated host.

## 5. Spike K1: temporal kernel and Workbench interactivity (ADR-0005)
- **Goal:** validate the kernel design and interactive latency hypotheses with a throwaway prototype (not product code).
- **Cases:** 1,000,000-event synthetic scenario; F1 incremental re-solve on a 5,000-entity, 20,000-requirement graph after single-entity transitions; checkpoint serialize and restore of kernel state at 100k events.
- **Measurements:** events/s, p95 re-solve latency, checkpoint size and time; determinism (byte-identical logs across 3 runs).
- **Go (hypotheses):** ≥ 50k events/s; p95 re-solve ≤ 200 ms; checkpoint round trip ≤ 2 s; deterministic.
- **No-go:** narrow the Workbench envelope or redesign incremental solving before Increment 1.

## 6. Spike R1: tenancy and redaction primitives (ADR-0002, ADR-0011)
- **Goal:** validate RLS with tenant-scoped content addressing on PostgreSQL 16, and the HMAC redaction pipeline.
- **Cases:** prototype schema for `entity_versions`/`manifests`/`revisions` with RLS; 2 tenants; concurrent identical inserts (AC-1.31); GC race stress (AC-1.33); a dictionary-resistance test with positive control (AC-2.11).
- **Measurements:** RLS overhead on read paths (p95 with and without RLS, 1M entity versions).
- **Go:** all three tests pass; RLS overhead ≤ 20 % p95 (hypothesis).

## 7. Alternatives if Batfish is no-go
1. Narrow the vendor set to those that pass G1 (lowest cost).
2. A commercial verification engine behind ADR-0014 (licensing and self-hosting constraints; customer-supplied).
3. F4-first L3 for FRR-compatible estates (lab tier promoted earlier; covers routing, weak for vendor firewalls).
4. Scoped in-house analysis for ACL/zone policy only on a single vendor (high cost; last resort).

In every case, Increments 0–1 (model, change core, kernel, Workbench) proceed unchanged, because they do not depend on Batfish.

## 8. Result record template (`docs/reviews/spikes/<ID>-<date>.md`)
`Spike ID · date · executor · commit SHA · environment (host, kernel, CPU, RAM, Docker) · versions and digests · inputs (topology IDs and hashes) · expected results (committed before run, with SHA) · actual results · measurements · deviations and explanations · go/no-go per criterion · artifacts (logs, JSON outputs with SHA-256) · decision requested`.
