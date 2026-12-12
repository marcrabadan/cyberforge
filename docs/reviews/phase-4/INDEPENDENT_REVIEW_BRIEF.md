# Independent review brief: Project Phase 4 proof of concept

**For:** an independent reviewer who did not write the Project Phase 4 code, configurations or
oracles.

**Purpose:** decide, card by card, whether the evidence in [PHASE_4_RESULTS](PHASE_4_RESULTS.md)
and [S1-S5-H1-2026-12-11](../spikes/S1-S5-H1-2026-12-11.md) meets the go/no-go column of
[PHASE_4_PROOF_OF_CONCEPT](../phase-3/PHASE_4_PROOF_OF_CONCEPT.md). Then decide whether the minimum
slice passes. The author claims it does **not** yet pass, because E08 has no human trials.

Your acceptance should follow the repository convention: a documentation-only PR with your
verdicts, written by you.

## What to review

| Area | Where |
|---|---|
| Oracles (pre-registered) | `tests/reference/phase4/EXPECTED.json` (`78cc151`), `tests/reference/phase4/estate/EXPECTED.json` (`c9745b1`) |
| Product slice | `cyberforge/twin/` (model, store, authz, verdict, worker, kernel, engines, redaction, estate, workbench) |
| Tests | `tests/test_p4_twin.py`, `tests/test_p4_workbench.py` |
| Harness and spikes | `spikes/phase4/` |
| Evidence | `docs/reviews/phase-4/artifacts/`, `docs/reviews/spikes/artifacts/2026-12-11/` |
| CI | job `phase4-estate-lab`; `test_p4_*.py` in the PostgreSQL step |
| Documents touched | ADR-0004 (spike results section, status still Proposed), IMPLEMENTATION_ROADMAP (Increment 2 task 1), TECHNICAL_FEASIBILITY_PLAN (status line), PRODUCT_OWNER_DECISIONS (D-09 evidence bullet) |

## Suggested procedure

1. **Derive before you read the oracles.**
   - Read the estate description in PHASE_4_PROOF_OF_CONCEPT and the configurations in
     `tests/reference/phase4/estate/configs/` and `candidates/`.
   - Write your own expected values for E04 (6 flows × 4 candidates), E05, E06 and E07.
   - Compare them with `EXPECTED.json`. A disagreement is either an oracle error or an ambiguity in
     the specification, and both are findings. This matters most because the oracles and the code
     have **one author** (deviation 1).
2. **Check that the oracles were not edited after the runs.**
   ```bash
   git log --format='%h %ad %s' --date=iso -- tests/reference/phase4/estate/EXPECTED.json tests/reference/phase4/EXPECTED.json
   ```
   Then compare the commit order with the first product and harness commits.
3. **Run the tests**, against a disposable database for the second command.
   ```bash
   python -m unittest discover -s tests -p 'test_p4_*.py' -v
   CYBERFORGE_DATABASE_URL=postgresql://user:pw@host:5432/disposable_db \
     python -m unittest discover -s tests -p 'test_p4_*.py' -v
   python scripts/check_architecture_docs.py
   ```
4. **Look for tests that cannot fail.** Pick three assertions (one in E07, one in E11, one in E09),
   break the product code they protect, and confirm that the test fails. R1 already has a negative
   control (GC without the lock leaves dangling references) and a positive control (dictionary
   attack with the key). Check that both are real.
5. **The estate lab.**
   - Open the latest `phase4-estate-lab` artifact. Confirm that `mode` is `8021q` and that there
     are 30 matches.
   - Read `spikes/phase4/run_estate_lab.py`. Confirm that it never reads `EXPECTED.json`, and that
     each observation is a real transaction (an HTTP marker, a DNS answer, a packet counter), not a
     constant.
6. **E04 adapter fixes** (deviation 6). The first run gave 18 of 20. Decide whether the two fixes
   are general corrections, or tuning toward the oracle:
   - `bidirectionalTraceroute` for replies;
   - `testFilters` for App-ID.
7. **E08.**
   - Run `spikes/phase4/run_e08.py` and look at the screenshots.
   - Then run the two human role trials the card requires. Give the participants only the task
     prompts, and record completion, wrong conclusions, elapsed time and actions.
   - The headless repeat alone does not meet the card.
8. **E12 and K1.**
   - Decide whether the smaller host (4 vCPU, 15.7 GiB) is acceptable for a pilot baseline.
   - Decide whether 16,500 requirements instead of 20,000 changes the K1 conclusion.
   - Note the two Increment 1 observations: whole-state blobs, and no gain from 4 in-process
     workers.

## Questions the author cannot answer

- Do EOS and PAN-OS behave as the oracle says? There is no licensed vendor reference here, so D-03
  stays conditional for them.
- Is there an open critical advisory against the pinned Batfish image? The G9 check could not reach
  OSV or GitHub from the author's session.
- Does a human engineer reach the right conclusion from the Workbench without help? That is E08's
  human trials.

## Your verdicts

For each of E01 – E12, K1 and R1, record one of these:
- **accept**;
- **accept with conditions** (name them);
- **reject** (name the missing evidence).

Then record a verdict on the minimum slice. The owner's decisions D-09 and D-03 are separate, and
they are not yours to take.
