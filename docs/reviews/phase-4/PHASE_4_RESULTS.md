# Project Phase 4 proof of concept: results record

**Date:** 2026-12-11/12 · **Executor:** Claude (Anthropic), Project Phase 4 thread · **Branch:**
`claude/project-thread-3uuds9` · **Specification:**
[PHASE_4_PROOF_OF_CONCEPT](../phase-3/PHASE_4_PROOF_OF_CONCEPT.md) (E01 – E12) and
[TECHNICAL_FEASIBILITY_PLAN](../TECHNICAL_FEASIBILITY_PLAN.md) (S1 – S5, H1, K1, R1).

**Status of this record:** the author's claims. Only an independent reviewer can accept them (see
[INDEPENDENT_REVIEW_BRIEF](INDEPENDENT_REVIEW_BRIEF.md)). This record does not take decision D-09
(accept Batfish) or D-03 (vendor set). The repository owner takes those decisions.

**Decision sought by the proof of concept:** can a team reproduce a service interruption from a
configuration edit and a concurrent host outage, explain its cause in the Workbench, and restore the
previous behaviour?

**Short answer:** the software path works on the small fixture. Every automated experiment matches
its oracle, and so do the real-software lab and the headless browser repeat. **The minimum slice
does not pass yet:** E08 needs two human role trials, which were not run. All oracles also have a
single author (see Deviations).

## Summary

| Card | Result | Evidence |
|---|---|---|
| **E01** domain model | **PASS.** 10 tests: handwritten manifest and edge counts, reorder, rename with name history, same address in another context, ambiguous match needs resolution, partial vs authoritative removal, duplicate pages, empty authoritative snapshot needs confirmation, manual equals import. | `tests/test_p4_twin.py::E01Identity` |
| **E02** revisions | **PASS** on PostgreSQL 16. A→B→A with ancestry; 50 contenders give 1 winner; an interrupted import leaves the head unchanged and the staging record `ABANDONED`; a pinned reader survives rollback, report-only GC and a process restart. | `E02Revisions` |
| **E03** temporal kernel | **PASS.** Paper oracle for the three-interval timeline; same-tick order is independent of input order; a derived event names its cause; checkpoint/restore continues to an identical log; replay with an unregistered engine is refused; cancellation is never complete; stale answers are rejected; missing membership gives UNKNOWN; a host with no resolved attachment gives UNKNOWN; a checkpoint from another configuration or event list is refused. | `E03Kernel` |
| **E04** configuration-derived F2 | **PASS, 20 of 20** against the pre-registered oracle, using the product Batfish adapter. Redacted and original configurations give equal answers. Real-software lab: 30 of 30 (shared with E05/E06; see the lab row). | [e04-batfish.json](artifacts/e04-batfish.json) |
| **E05** layer 2 | **PASS.** Product L2 engine against the oracle (prune, restore, alternate trunk, unknown mode). Lab membership and reachability match. | `E05Layer2`, lab row |
| **E06** coupling | **PASS.** FW rule removal gives DOWN with the causal chain to both DENY answers; A1 alone keeps the service UP; D1 alone UP; D1+D2 DOWN; App-ID gives UNKNOWN; a DHCP outage keeps the existing lease. Lab: application and DNS transactions, including a resolver whose port is open but that answers nothing. | `E06Coupling`, lab row |
| **E07** orchestration and verdicts | **PASS.** Frozen truth table on product code: 22 of 22. Estate cases: late answer after the seal, stale epoch (an answer claimed before the effective state changed), conflicting answers for one question (different evidence digests, standing in for divergent L2/L3 evidence), missing engine with one of two questions answered, optional check interrupted, gating FAIL dominating a missing gating answer, API/CLI/report projections of one seal, and a proven empty scope surviving the seal. | `E07Orchestration` |
| **E08** Workbench | **PARTIAL.** Headless browser repeat: 17 of 17 steps, 3 of 3 runs, about 2.5 s each. From a DOWN service to its cause takes **1 interaction** (AC-1.42 allows 3). **The 2 human role trials were not run.** | [e08-headless.json](artifacts/e08-headless.json), screenshots below |
| **E09** isolation | **PASS** on PostgreSQL. Permission matrix; a foreign object is indistinguishable from a missing one; revocation stops claim, publication and new runs; RLS with pooled rebinding and delete; cached results are not shared across workspaces. | `E09Isolation` |
| **E10** redaction | **PASS.** Epochs are incomparable and equality holds within one; the product token matches the frozen SEC-04 vectors; no canary survives; the E04 answers are equal before and after redaction. | `E10Redaction`, `redacted_equal` in e04-batfish.json |
| **E11** crash recovery | **PASS** on PostgreSQL. 30 interleavings of crash points with two workers; cancellation before and after finalization; database unavailable during settlement retries to one seal. | `E11Recovery` |
| **E12** cost and envelope | **PASS on the local profile**, with a smaller host than specified. Integrity is constant across 50, 500 and 5,000 nodes and 50,000 entities, with 3 cold and 5 warm samples each. Details below. | [e12.json](artifacts/e12.json) |
| **K1** kernel | **GO on every hypothesis.** 83,006 – 85,927 events/s; 1M events deterministic in 3 runs; checkpoint round trip 1.4 s at 100k events; incremental re-solve p95 0.04 ms with 0 mismatches against a full solve. | [k1.json](artifacts/k1.json) |
| **R1** tenancy and redaction | **GO.** RLS p95 overhead 0.9 % (point lookup) and 3.7 % (1,000-row manifest read) on 1M entity versions; AC-1.31, AC-1.33 (with a negative control) and AC-2.11 (with a positive control) pass. | [r1.json](artifacts/r1.json) |
| S1 – S5, H1 | Recorded separately. | [S1-S5-H1-2026-12-11](../spikes/S1-S5-H1-2026-12-11.md) |
| Estate lab (E04 – E06) | **30 of 30** locally in `per-vlan` mode. CI job `phase4-estate-lab` repeats it with real 802.1Q; see "CI" below for its state. | [estate-lab-comparison.json](artifacts/estate-lab-comparison.json) |

## Gate assessment (author's view)

- **Gate A** (E01, E02, E09, E10, E11): evidence for every card on the small fixture.
- **Gate B** (E03 – E08): evidence for E03 – E07. **E08 is incomplete** until two human role trials
  are run. The headless repeat shows the task can be completed from stored evidence, but it cannot
  show that an engineer reaches the right conclusion unaided.
- **Gate C** (E12): measured on the local profile. F2 scale is in S2 (300 devices: 46 s, 10.2 GiB
  peak under a 12 GiB cap).
- **Minimum slice:** **not passed.** The rule is "E01 – E11 have their specific acceptance evidence
  and E12 has measured the fixture on the target local profile". E08 is missing its human trials,
  and the host is smaller than the target profile. Independent review is also outstanding.

## Environment

| Item | Value | Deviation |
|---|---|---|
| Host | Cloud container, 4 vCPU, 15.7 GiB RAM, Ubuntu 24.04, kernel without the `8021q` and `dummy` modules | Target profile: 32 GiB host (E12) and ≥ 8 vCPU (S2) |
| PostgreSQL | 16 (local), owner role plus application role `cf_twin_app` (no BYPASSRLS, not owner) | – |
| Batfish | `batfish/allinone@sha256:54cb0ed9…` with pybatfish 2026.8.19.3660, Docker `--internal` network | as in the spike record |
| Lab | FRR 8.4.4 (zebra, staticd), dnsmasq, netfilter, Linux namespaces with veth | `per-vlan` mode locally; 802.1Q only in CI |
| Browser | Playwright with Chromium (pre-installed), headless | – |
| Python | 3.13 locally; CI uses 3.12 | – |

## Deviations

Every one of these is a departure from the specification or a change made after a run. None
changed an oracle file: `tests/reference/phase4/estate/EXPECTED.json` and
`tests/reference/phase4/EXPECTED.json` are unchanged since their pre-registration commits (`c9745b1`, `78cc151`).

1. **Single author.** The same author wrote the configurations, the oracles and the
   implementation. Independence comes only from commit order (oracle first) and from real
   software (FRR, Linux netfilter, dnsmasq, PostgreSQL). The specification asks for an independent
   author for the expected results.
2. **E08 without humans.** No role trials were run. Only the headless repeat exists.
3. **Smaller host** for E12 and S2 (see Environment).
4. **Lab mode.** This kernel has no `8021q` module, so the local lab uses one bridge per VLAN and
   one wire per VLAN on each trunk (`per-vlan`). That mode checks membership and topology, not
   802.1Q tagging. The CI job runs on GitHub-hosted Ubuntu with real 802.1Q, and it now fails
   instead of falling back.
5. **Test bugs fixed during the work. These were not oracle changes.**
   - E09 `setUp` reused a workspace tag.
   - An E03 test expected an answer for an identical effective state to be stale. Reusing identical
     states is correct (C6), so the test now uses events that keep the digest changing.
   - The redaction vector format was misread.
6. **Adapter bugs found by E04, fixed in product code** before the 20-of-20 result. The first run
   gave 18 of 20.
   - Replies were traced as new flows and denied by the stateful firewall. The adapter now uses
     `bidirectionalTraceroute`.
   - The App-ID guard never fired because traces do not name PAN-OS rules. It now uses `testFilters`.
7. **Lab harness fixes.** Each affected only how a fact was observed.
   - `pkill dnsmasq` stopped both resolvers. The harness now stops them per host.
   - A tcp/22 check was hard-coded. It is now a real listener with a control probe.
   - On the CI runner, `conntrack -L` returned no entries. The forward-path evidence for the
     removed return route is now a counting rule in a1's INPUT chain. That is a stronger
     observation, and the oracle row is unchanged.
   - The first 802.1Q run in CI gave 29 of 30: c2's SYN never reached a1 once the return route was
     removed. The runner's namespaces inherit loose reverse-path filtering, which drops a packet
     whose source has no route back. The fixture firewall declares no reverse-path check (PAN-OS
     has no uRPF unless a zone protection profile enables it), so the lab now sets `rp_filter=0`
     on fw and r1 explicitly instead of inheriting the host value.
   - The 802.1Q probe's bridge name `b` was parsed by ip(8) as `broadcast`.
   - 802.1Q membership is now read from `bridge -j vlan show`.
8. **K1:** 16,500 requirements instead of 20,000. The kernel memoizes evaluation by effective-state
   digest; that is part of the measured design.
9. **E12 harness fix.** At 5,000 nodes some services were DOWN. The harness published FAIL without
   a witness, and the product correctly rejected it (C1: a FAIL needs a witness). The integrity
   check caught this. The harness now sends the requirements that are not UP as the witness.
10. **E08 F2 answers** are not computed live. The Workbench uses answers that the product Batfish
    adapter computed for the 7 configuration combinations it offers (`run_workbench_f2.py`,
    `cyberforge/twin/workbench_f2.json`). Any other configuration gets L3 UNKNOWN, never a guess.
11. **Evidence files** were first left out of git, because the repository's `.gitignore` ignores
    every `artifacts/` directory. CI then failed on the missing E04 artifact. They are now
    force-added, and the spike `SHA256SUMS` still verify.
12. **Automated review findings fixed after the first results.** Codex reviewed the PR at `13f0fd6`
    and found four real defects; each now has a regression test that fails on the old code:
    - `claim` and `publish` did not recheck the run actor's grant, so a revocation did not stop
      queued or in-flight work (AC-O.14). Both now check it; `create_run` does too.
    - A proven empty-scope result (`NOT_APPLICABLE` with its `scope_proof`) lost the proof when
      stored, so the seal turned it into `NOT_EVALUATED`. The proof is now persisted.
    - A provider or client with no resolved attachment had no L2 fact, so an L3 permit stood in for
      missing connectivity. It now contributes `UNKNOWN`.
    - A checkpoint was bound only to the inventory manifest, so it could resume against another
      configuration or event list. It now carries a scenario identity covering configuration,
      assumptions, estate, events and horizon.
    E12, K1 and the E08 repeat were run again on the fixed code; the numbers above are the new ones.
    The grant check costs about 20 % of queue time at 5,000 nodes (3.6 s → 4.4 s wall).
13. **Not run:**
    - the DHCP relay lab for a fresh client (only the model predicate is tested);
    - RSTP (mstpd is not packaged);
    - a licensed vendor oracle for EOS and PAN-OS;
    - the G9 advisory check (OSV and other GitHub repositories are blocked from this session).

## Details

### E04 – E06 on the estate lab

Real FRR, netfilter policy written from the PAN-OS intent, HTTP servers returning a marker, and
dnsmasq resolvers, all in Linux namespaces. The lab never reads `EXPECTED.json`; a separate
comparison script does. 30 of 30 checks match, including these:
- the removed return route: the forward SYN reaches a1, and the reply is lost;
- the prohibited tcp/22 flow, with a control probe showing that the listener is up;
- VLAN 120 pruned and restored, and the alternate trunk;
- A1 down alone, D1 down alone, D1 and D2 down;
- a resolver whose UDP port is open but that returns no answer, which is not DNS;
- teardown leaves no namespaces.

### E08 Workbench

`cyberforge/twin/workbench.py` is a separate FastAPI application, deliberately outside the
product API, with one HTML page. It covers the whole task:
- from a blank project, import the estate;
- edit the FW rule and the trunk;
- simulate, and step a reboot of a1;
- show the causal chain, with each cause traced to the revision edit or event that injected it
  and to the entity versions with provenance;
- compare runs, and revert;
- reopen a historical run after a new edit.

The App-ID coverage note and a budget failure (`BUDGET_EXCEEDED`; times after the cut are shown as
"not evaluated", not UP) stay visible after a page reload. The headless repeat
(`spikes/phase4/run_e08.py`) checks each step against `EXPECTED.json`.

| Screenshot | Shows |
|---|---|
| [e08-fw-rule-removed.png](artifacts/e08-fw-rule-removed.png) | Timeline after the FW rule edit |
| [e08-cause.png](artifacts/e08-cause.png) | Causal chain after one click on the DOWN cell |
| [e08-historical.png](artifacts/e08-historical.png) | Historical run reopened after a later edit, still on r2 |

Observation: the trunk edit needs L2 to see the outage. Batfish locates a1 directly on the
firewall sub-interface, so its L3 answer for the pruned trunk is still PERMIT. The coupled answer
is DOWN because the L2 engine supplies the cut. This is the intended split of fact ownership, and
it shows that F2 alone would miss this change.

### E12 cost and envelope (medians; warm unless noted)

| Workload | Entities | Wall, cold / warm (s) | CPU (s) | PostgreSQL CPU (s) | Peak RSS (MiB) | Stored blob (bytes) | Edit + commit (s) | Diff (s) | F1 sweep (s) | Jobs, 1 worker (s) | Queue delay p95, 4 workers (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 50 nodes | 125 | 0.068 / 0.050 | 0.04 | 0.02 | 43 | 25,888 | 0.004 | 0.004 | 0.0001 | 0.017 (5 questions) | 0.010 |
| 500 nodes | 1,250 | 0.32 / 0.33 | 0.22 | 0.16 | 52 | 256,424 | 0.029 | 0.027 | 0.0005 | 0.12 (50) | 0.10 |
| 5,000 nodes | 12,500 | 4.4 / 4.3 | 3.5 | 1.8 | 155 | 2,600,037 | 0.36 | 0.45 | 0.007 | 1.52 (500) | 1.31 |
| 50,000 entities | 50,000 | 6.0 / 5.9 | 5.0 | 1.1 | 474 | 9,741,353 | 1.59 | 2.24 | – | – | – |

Checks:
- the small run takes well under 120 s;
- the 5,000-node F1 sweep takes 7 ms, against a 60 s target;
- the incremental re-solve p95 at 5,000 nodes is well under 200 ms;
- integrity is constant across sizes.

Observations for Increment 1:
1. The prototype stores each revision as one whole-state blob. At 50,000 entities, one edit
   rewrites about 4.9 MB, and edit plus commit takes 1.6 s. The per-entity manifests of ADR-0002
   are needed before large estates.
2. Four worker threads in one process were no faster than one, at about 330 jobs/s. Claims are
   serialized by the `ORDER BY question … SKIP LOCKED` query and by the Python GIL. Measure
   multi-process workers before making a concurrency claim.

### R1

- **RLS overhead.** 1,000,000 entity versions and 400,000 manifest rows per table, in two tenants.
  Each read path was measured 4,000 and 400 times, interleaved at random, on an RLS-forced table
  and on an identical table without RLS (both queries filter by tenant). Tenant B's rows are
  invisible to A on the RLS table and visible on the control.
- **AC-1.31.** Tenant A's insert of content that tenant B holds uncommitted returns in 0.4 ms. The
  control is a second insert in the same tenant, which blocks until its lock timeout.
- **AC-1.33.** The test ran 3 rounds of 200 materializations deduplicating onto old unreferenced
  content, against a batched sweeper with a 600 s grace period and a per-tenant shared/exclusive
  advisory lock. It left 0 dangling references, collected all 50 true garbage objects, and
  collected no young object. The negative control, without the lock, left 6 – 7 dangling
  references per round, so the stress exercises the race. AC-1.53: deleting tenant B's copy of an
  identical object leaves tenant A's copy readable.
- **AC-2.11.** The secrets were low-entropy (`public`, `Summer2026!`). The attacker tried 436
  candidate tags: SHA-256, SHA-256 prefixes, and HMAC keyed with every stored value. None matched.
  The positive control matched both tokens once the derived workspace key was used.

## CI

The `phase4-estate-lab` job and the PostgreSQL step (`test_p4_*.py`, which now includes the
Workbench API tests) run on every push to the PR. The state of the latest run is reported in the PR
description, not here, because this file is committed before the run finishes.

## Reproduce

```bash
export CYBERFORGE_DATABASE_URL=postgresql://user:pw@localhost:5432/disposable_db
python -m unittest discover -s tests -p 'test_p4_*.py' -v
python spikes/phase4/run_k1.py k1.json
python spikes/phase4/run_r1.py r1.json
python spikes/phase4/run_e12.py e12.json
python spikes/phase4/run_e08.py e08.json shots/          # needs node + playwright
sudo python3 spikes/phase4/run_estate_lab.py lab.json && python3 spikes/phase4/compare_estate_lab.py lab.json
BF_HOST=… python spikes/phase4/run_e04.py e04.json         # pybatfish venv, pinned image
BF_HOST=… python spikes/phase4/run_workbench_f2.py cyberforge/twin/workbench_f2.json
```

## Open items for the owner

1. **D-09 and D-03** are the owner's decisions. The evidence is in the spike record and in E04.
2. **E08 human trials.** Two role trials (an infrastructure engineer and one other role) using only
   the task prompts, plus a reviewer who compares their answers with the oracle.
3. **Independent acceptance review** of this record, following the brief.
4. **Before any vendor claim:** a licensed reference for EOS and PAN-OS, and the G9 advisory check
   from a host that can reach OSV and GitHub.
