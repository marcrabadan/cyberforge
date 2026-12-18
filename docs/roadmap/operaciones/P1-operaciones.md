# P1 · Interactive operations

**Proposed owners** · Network, systems, database administration and security teams. This phase depends on [P0](P0-estado.md) and covers sections 5–10 and 15.

## Implemented practice

[Interactive Labs](../../product-website.md) now supports a two-host rollout with a candidate advisory, verified runtime, tested rollback point and incompatible adapter. A second lab stages five layers under a 40-minute window. The network exercises distinguish an absent return route from a verified drop and model separate IPv4 and IPv6 paths. Branch access has independent DHCP, clock, signature, certificate and policy checks. Linux inode exhaustion and Oracle listener, process, account and ledger checks have independent failure conditions.

Review the [Windows and Oracle evidence guide and query examples](event-reference.md). The simulated terminal accepts only listed commands. The viewer supports bounded patterns over sanitized rows. Run `node scripts/test_operations.js` for failure and recovery paths, then `python scripts/build_product_site.py` for end-to-end checks.

## Rehearse a project change

Load **Order platform**, open **Exposure** and select **Rehearse patch**. Choose the level and mode before starting. The server recalculates candidate identifiers from current evidence and rejects stale submissions. Only local exact candidates with a distinct recorded fixed version qualify. This includes matching installed components. Unknown versions and OSV records without a precise fix remain in the investigation queue.

The exercise uses `core.impact` on the project dependency graph with a ceiling of 500 assets and 2,000 links. It compares a pilot outage against any pre-existing simulated peer fault. The predicted count excludes the pilot and already unavailable assets. The table shows up to 40 relevant links. An absent dependency gives no proof of availability. The result remains private to the project participant. Staging changes only the simulated installed version. Verification changes the modeled running version. An unsafe attempt rolls back. The candidate in Exposure stays unchanged in all cases. Exams withhold the outcome until submission.

## Scope still to validate or extend

These targets include the completed examples above. Shared topology and configuration state across the terminal, saved inventory and arbitrary imported assets remains open. The browser cases have authored inputs. Full operating system, database and vendor networking coverage is pending.

| Area | Target scope | Acceptance test |
|---|---|---|
| Topology and terminal | Make the editor, subnets, interfaces, configuration, dependencies and flows share the same state. Extend device-specific commands and document their syntax and errors. | Moving a port to another VLAN changes the path and events. An unknown command leaves the model unchanged and launches no external process. |
| Networking | Extend coverage to IPv6, MAC and neighbor tables, trunks, STP, LACP, dynamic routing, NAT, ACLs, MTU, QoS, VPNs, Wi-Fi and segmentation. Model conflicts, packet loss and latency. | Require evidence for both directions of an asymmetric path. Test authorized connectivity, guest denial and an unknown result when configuration is missing. |
| Network services and protection | Add DNSSEC, DHCP, time synchronization, directory services, AAA, proxies, TLS, nftables, Windows Firewall and access policies. | Fixing DNS leaves an incorrect ACL in effect. Test certificate expiry and DHCP address exhaustion independently. |
| Vulnerabilities | Link applicable CVEs, running versions, SBOMs, CVSS, EPSS, KEV, exposure, exceptions and mitigations to the change plan. | Keep candidate findings unconfirmed when context is missing. Test a false positive and verify that rolling back a fix reopens the risk. |
| Patching | Extend the two-server example to operating systems, kernels, runtimes, dependencies, images, Kubernetes, firmware, hypervisors and storage. Include a maintenance window, pilot rollout, incompatibility, restorable backup and monitoring after the change. | Demonstrate a rolling update without downtime and a failed update with rollback. Installing a fixed package leaves the finding open until the fixed version is running. |
| Windows and Linux | Expand coverage of accounts, AD, GPOs, permissions, services, tasks, updates, hardening, systemd, journald, disk space, inodes, memory, startup and mandatory access controls. | Stale credentials lock the account again. A service that has exhausted its inodes continues to fail even with free disk space. |
| Databases | Add sessions, locks, transactions, SQL plans, privileges, auditing, backups, migrations and restores for Oracle and PostgreSQL. Then cover additional SQL engines, document stores, caches and indexes. | Distinguish an unavailable listener, a locked account and an exhausted process limit. Require transaction reconciliation before closure. |
| Logs | Expand Windows, Linux, Oracle, network, Kubernetes, application, cloud and SIEM sources. Add time filters, grouping, charts, evidence collection, correlation and documented query subsets. | Compare clock skew, duplicates and missing events. Produce a timeline and a testable hypothesis. A single 4625 event cannot establish an incident. |

## Reference review checklist

- **Windows** · Document providers, fields and explanations for 4624, 4625, 4634, 4648, 4672, 4688, 4720, 4726, 4728, 4740, 4768, 4769, 4776, 1102, 7045 and 6008.
- **Oracle** · Explain the context and how to distinguish possible causes for ORA-00020, 00054, 00060, 01017, 01031, 01555, 01653, 04031, 12154, 12514, 12516, 12541 and 28000.
- **Queries** · Review the bounded grammars and add explicit execution deadlines for regular expressions, grep, awk, journalctl, Get-WinEvent, SQL, LogQL, Kusto, Kibana and SPL. Evaluate queries only against simulated data and authorized samples.
