# Project Phase 4 spike harness

Disposable experiment code for the spikes in
[TECHNICAL_FEASIBILITY_PLAN](../../docs/reviews/TECHNICAL_FEASIBILITY_PLAN.md). It is **not product
code** and is not imported by `cyberforge/`. Results are recorded under
[`docs/reviews/spikes/`](../../docs/reviews/spikes/).

| Script | Spike | Needs |
|---|---|---|
| `run_batfish.py` | S1, S3, S5 question set | pybatfish, a Batfish service (`BF_HOST`) |
| `compare.py` | engine and lab answers vs `tests/reference/phase4/EXPECTED.json` | – |
| `run_lab.py`, `frr_lab.py` | H1 FRR/Linux-namespace oracle | root, FRR, iproute2, iptables, netcat |
| `run_redact.py` | T-REDACT (G6) | pybatfish, Batfish |
| `run_scale.py`, `gen_scale.py` | S2 (G3) | Docker, cgroup v1 memory accounting |
| `run_repro.py`, `run_pairing.py`, `bfcontainer.py` | S4 (G4, G5, pairing) | Docker |

`run_batfish.py` and `run_lab.py` never read the oracle. Only `compare.py` does.
