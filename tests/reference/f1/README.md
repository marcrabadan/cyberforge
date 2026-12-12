# F1 reference suite: the audit's 3,024-case oracle

`tests/test_reference_f1.py` ports the independent oracle of the technical audit
([SIMULATION_ACCURACY](../../../docs/audit/SIMULATION_ACCURACY.md), "Independent oracle") into CI
(AC-0.8, test set `ref-f1-oracle`).

- 48 seeded six-asset graphs (seed 1501), each with a mandatory cycle, two independent redundancy groups on
  one dependent, a mandatory link next to those groups, and a context-only link.
- Every graph is accepted by the relationship validator and tested with all 63 nonempty sets of initially
  failed assets: 48 × 63 = 3,024 cases.
- The oracle evaluates every node in synchronous rounds on the original prerequisites until nothing changes.
  The product walks a reverse dependency index. Only the final affected sets are compared.

What it shows: the Boolean propagation rules agree with an independent implementation on these graphs. What it
does not show: accuracy against a customer's real infrastructure.
