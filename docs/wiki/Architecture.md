# Architecture

FastAPI serves the static operator UI and API. SQLite is the local default; PostgreSQL is optional. Projects hold assets with typed security attributes, relationships with redundancy groups, per-asset software components, advisories, snapshots, evidence and exercise progress. One asset-type catalog (`cyberforge/static/asset-types.json`) is shared by the server and the browser. A separate optional Kubernetes controller reconciles trusted synthetic lab workloads.

## Data flow

Inventory → dependency graph → immutable snapshot → logical impact analysis → defensive exercise → report.

Every relationship points from the dependent to its prerequisite. `runs_on`, `attached_to` and `depends_on` spread failure; `connects_to` is context only. Members of a redundancy group are alternatives: the dependent fails only when all of them fail. See [Infrastructure inventory](Infrastructure-Inventory.md).

Exact version matches and OSV results are candidates, not verified vulnerabilities; patches and OS builds can suppress a match. The architecture review adds prevention checks from recorded configuration. See [Vulnerability detection](Vulnerability-Detection.md). Public CVE evidence uses NVD, CISA KEV and EPSS; public package coordinates may be queried through OSV after consent. No private package coordinates should be submitted.

[Home](Home.md)
