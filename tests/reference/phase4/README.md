# Project Phase 4 reference topologies (spikes S1–S5, H1)

Inputs for the Batfish spikes specified in
[TECHNICAL_FEASIBILITY_PLAN §2](../../../docs/reviews/TECHNICAL_FEASIBILITY_PLAN.md) and the FRR/Linux
calibration harness (spike H1, §4). Every configuration is fictional. Addresses use private and
documentation ranges. No customer data.

| Directory | Topology | Vendors / format | Candidates | Questions |
|---|---|---|---|---|
| `t-fw/` | One firewall, zones users/app/db, four declared flows | IOS-XE, EOS, PAN-OS (set format), Linux/iptables (oracle-only control) | base, A faithful migration, B over-broad rule, C dropped rule, D App-ID (PAN-OS) | Q1, Q2, Q3 |
| `t-core/` | 2 core (OSPF), 2 edge (eBGP to 2 stub ISPs), 6 external/internal prefixes | FRR | base, missing BGP neighbour, dangling route-map reference | Q0, Q4, Q5, Q8 |
| `t-dual/` | Service reached over two aggregation paths; shared-node variant | FRR | dual, shared | Q6 |
| `t-vlan/` | 2 distribution, 4 access switches, VLANs 110/120, LAG uplinks | EOS, IOS | base, VLAN 120 pruned on a1, native-VLAN mismatch on a3 | Q7 (S3) |
| `t-aws/` | One VPC, 3 subnets, SGs, NACL, route tables, IGW, VGW | AWS `describe-*` JSON | base | Q9 (S5) |
| `t-redact/` | T-FW (IOS-XE, EOS) and T-CORE with canary secrets | as above | redacted at run time with `cf-redact-v1` tokens | G6 |
| T-SCALE | Generated at run time by `spikes/phase4/gen_scale.py` | EOS | 100 / 200 / 300 devices | S2 (G3) |

FRR nodes are stored as plain `frr.conf` files. The spike harness packages them into the format the
engine expects; packaging never changes a configuration line. `lab.json` gives the links and hosts
the namespace oracle builds.

## Oracle

[`EXPECTED.json`](EXPECTED.json) holds the expected answers. They were written by hand from the
configurations and vendor documentation, and committed before any engine or lab run (see the git
history: the commit that adds this directory contains no engine output). After a run, a
disagreement is recorded in the spike result under `docs/reviews/spikes/`. It is never fixed by
editing `EXPECTED.json`.

**Limit of independence.** The plan asks for two engineers to review hand-derived IOS-XE and PAN-OS
expectations before the run. One author (Claude) wrote both the configurations and the expectations.
For FRR and Linux the real software in the H1 harness is a second, independent oracle. For EOS,
IOS-XE, IOS and PAN-OS there is none here: no licensed image was available.
