# CyberForge

Cyber defense and resilience workbench. **Development alpha**, not production-ready.

Three areas: Intelligence (inventory, exact-version advisory matching, offline evidence), Infrastructure (relationships, immutable snapshots, dependency impact), Labs (curated defensive exercises and optional Kubernetes jobs).

## Run locally

Python 3.12+:
```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export CYBERFORGE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
echo "$CYBERFORGE_TOKEN"
uvicorn cyberforge.api:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000, paste token, create a project, import examples/assets.csv and examples/relationships.csv. Import examples/advisories.json (fictional data) in Intelligence, create a snapshot, simulate failure of an asset, and start an exercise. The UI token stays in memory. API docs at /docs. Local mode uses SQLite and simulated lab results; Kubernetes mode uses benign Jobs only.

```sh
python -m unittest discover -s tests -v
```

## OrbStack Kubernetes (no kind)

Select your local OrbStack context explicitly. Install Helm and Docker. Set CYBERFORGE_TOKEN to a strong random token. Run `./scripts/run.sh` (builds local image; install into current context only if it matches ORB_CONTEXT, default orbstack). Then use the port-forward printed by script. `./scripts/down.sh` removes the release; the separately created PVC is retained. The namespace and PVC are intentionally not deleted.

Lab Jobs execute a fixed, benign exercise, not attacker tools or user-supplied commands. No arbitrary workload execution. The namespace is shared with the development API; network policy selects lab pods and denies ingress/egress (requires CNI enforcement). A separate execution cluster/runtime and independent controller are required before untrusted workloads. See docs/roadmap.md.

## Data

Asset CSV: asset_id,type,hostname,zone,criticality,os,os_version,vendor,model,firmware_version. Relationship CSV: source_id,target_id,relation_type (depends_on, connects_to, hosts). depends_on is dependent → prerequisite. Import replaces listed asset IDs, not unspecified assets. Exact product/version advisory matches are **candidate** findings, not proof of vulnerability. Simulation is conservative logical reachability; redundancy modeling is pending. No production connections, live scanning or malware execution.

## Limitations

Single operator token, one SQLite instance, no multi-tenant RBAC or external advisory sync, no authentic dynamic malware analysis, no automatic production changes. Lab Jobs are benign evidence generation, not full network replicas. Job cleanup uses Kubernetes TTL and explicit stop. Production security, load tests, Helm smoke tests, richer labs and pilot validation remain open.

## Development alpha 0.2

The Infrastructure graph groups nodes by zone, supports filtering and selection, and caps rendering at 150 visible nodes. Select a snapshot and target to create a contextual exercise. Public CVE lookup queries NVD, CISA KEV and EPSS; public package coordinates query OSV. Results are saved as evidence and exported, not automatically treated as verified vulnerabilities or merged into the exact-version advisory matcher. Source outages are distinct from not-listed results. External requests are synchronous and explicitly initiated; no asset hostnames or topology are submitted. Never send private package coordinates.

PostgreSQL is optional: set CYBERFORGE_DATABASE_URL to an existing PostgreSQL database connection string. New instances bootstrap the project table; SQLite data migration is not automatic. To use the separate controller in Kubernetes, create a Secret with key url in the release namespace, and deploy using `helm upgrade --install cyberforge helm/cyberforge -n cyberforge --set labMode=controller --set databaseSecret=YOUR_SECRET` (after the standard PVC/token setup). API pods then have no mounted Kubernetes API token; only the controller has Job permissions. The controller reconciles stored requests every three seconds. Controller and workloads still share a namespace in this development chart: this is not a secure sandbox for arbitrary code. Kubernetes smoke and recovery testing remain necessary.

## Alpha 0.3 — operator controls

Optional multi-user bearer RBAC: configure CYBERFORGE_PRINCIPALS_JSON as a secret JSON array of records with user, tenant, role (admin/editor/viewer), and sha256 (lowercase hex digest of a randomly generated >=32-byte token). Admins can read all tenants; editors can create and modify their own tenant's projects; viewers are read-only. When configured, legacy token is disabled. Existing projects belong to tenant "default". In Helm use an existing Secret with key principals.json and set principalsSecret. Rotate high-entropy tokens out of band. This is not OIDC and audit is a bounded, mutable project journal, not a tamper-proof compliance log.

Component CSV (examples/components.csv) enables inventory correlation. Only rows with public=true are queried after explicit consent, up to 5 distinct coordinates per refresh; cached successful evidence is fresh for 24 hours. Private packages never leave the instance via correlation. OSV results are candidates; manually queried CVE aliases can enrich KEV context. No automatic broad NVD CPE applicability or vendor backport proof.

Migration: stop all writers, back up SQLite, set CYBERFORGE_DATABASE_URL, run `python -m cyberforge.migrate /path/to/cyberforge.db` for source validation, then repeat with --apply. Destination conflicts roll back the entire import; exact repeats skip identical projects. Verify records and restart only after backup and review.

Controller Helm mode now requires a pre-created distinct lab namespace with restricted Pod Security admission, network-policy enforcement, and no unrelated workloads. Set labNamespace explicitly (run.sh uses cyberforge-labs when CYBERFORGE_DATABASE_SECRET names a pre-existing PostgreSQL connection Secret). Controller Role is scoped to the lab namespace; API does not mount Kubernetes credentials. All lab namespace traffic is denied by default, resource quotas are set and exercises expire after 30 minutes. This is isolation for trusted synthetic workloads only, not for untrusted malware; use dedicated nodes/cluster and sandbox runtime for that. OrbStack live smoke remains an operator task.

### Deployment smoke test

With the development instance running and port-forward active, run `python scripts/smoke.py --require-kubernetes` using an editor or admin token in CYBERFORGE_TOKEN. This creates a synthetic smoke project, imports a two-node infrastructure, simulates a dependency failure, waits for the benign Kubernetes Job, submits an answer, checks the report, and requests cleanup. It retains the synthetic project for inspection. Omit --require-kubernetes for the local HTTP test, which also runs in CI. The script does not prove CNI policy enforcement; validate that independently in your OrbStack cluster before allowing other workloads.

## Unified CyberForge (0.4)

This branch integrates the PR #1 training catalog, operations-center navigation, offline evidence triage, patch-impact planning and optional loopback Ollama mentor into PR #2's authenticated FastAPI/SQL persistence architecture. Six recovery scenarios and three progressive decision missions are bundled in cyberforge/catalog. Mission progress persists per project and uses server-side scoring. Recovery shares the canonical dependency engine. The mentor is enabled by CYBERFORGE_OLLAMA_MODEL and requires Ollama on the API server's loopback (host mode, not a separate pod by default). No automatic project data is sent. The old PR #1 HTTP server and host subprocess runtime are deliberately not included. Live cluster and browser visual verification remain required.

In controller mode only, recovery scenarios reconcile one fixed benign Deployment per asset in the dedicated lab namespace, scale replicas for synthetic failure and recovery, display observed ready replicas and clean up on stop/completion/30-minute expiry. This is not actual service-protocol emulation. Quotas apply; multiple concurrent scenarios may exhaust the namespace limit. Legacy direct Job mode retains logical recovery only. No kind or host subprocess runtime is used.

## Production profile (0.5 release candidate)
See docs/production.md for OIDC access-token claims, PostgreSQL TLS, ingress, audit, backup and staging gates. Production refuses static bearer credentials and direct Kubernetes mode. The browser accepts an IdP-issued access token; interactive SSO is not bundled. Do not expose the development profile publicly.
