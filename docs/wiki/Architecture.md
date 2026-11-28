# Architecture

FastAPI serves the static operator UI and API. SQLite is the local default; PostgreSQL is optional. Projects hold assets, component inventory, relationships, snapshots, evidence and exercise progress. A separate optional Kubernetes controller reconciles trusted synthetic lab workloads.

## Data flow

Inventory → dependency graph → immutable snapshot → logical impact analysis → defensive exercise → report.

A depends_on edge points from dependent to prerequisite. Exact version matches and OSV results are candidates, not verified vulnerabilities. Public CVE evidence uses NVD, CISA KEV and EPSS; public package coordinates may be queried through OSV after consent. No private package coordinates should be submitted.

[Home](Home.md)
