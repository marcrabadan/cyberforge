# CyberForge

Local-first cyber defence and resilience training prototype.

## Run
Python 3.11+; no external Python dependencies.
```sh
python -m cyberforge
python -m unittest discover -s tests -v
```
Open exactly http://127.0.0.1:8080. Single-user loopback only; no authentication. Do not expose to a network.

## Operations console
- Overview: live workspace counters and navigation.
- Intelligence: CSV import, search, exact-version advisory candidates, patch impact, email and behavioral evidence triage.
- Digital Twin: dependency graph, outage injection and blast radius. All dependencies are required; graph displays up to 60 assets.
- Labs: six declarative introductory recovery exercises, isolated mission state, decision timeline and deterministic recovery assessment.
- Inventory persists in ~/.cyberforge/workspace.db (override CYBERFORGE_DATA). Other state is session-only. Do not import secrets.

Use Load example to populate synthetic inventory and advisories. Matching is offline and requires vendor verification. Evidence triage is not antivirus or phishing classification.

## Extend scenarios
Add a JSON file to scenarios/ with id, title, role, briefing, assets, initial_failures, objectives and evidence. Restart to discover it. No executable plugins are loaded.

## Optional Kubernetes demonstration
Requires Docker, kind and kubectl. Explicitly creates a dedicated disposable kind cluster; no pre-existing cluster is targeted. One benign synthetic health worker deployment per asset in the selected scenario is generated; initial failed assets start at zero replicas. Dependencies and actual application protocols are not emulated. This is not a secure sandbox for malware. Default kind networking does not guarantee egress isolation.
```sh
python -m cyberforge.runtime start --scenario silent-grid --confirm-dedicated-cluster
python -m cyberforge.runtime stop --confirm-dedicated-cluster
```
Stop explicitly to reclaim resources. Do not run on a host with sensitive workloads. No automatic expiry. Stop the lab explicitly.

## Remaining work
Vendor firmware/OS advisory coverage, authorized asset discovery, scanner/EDR integrations, actual patch orchestration, calibrated behavior models, scenario-specific Kubernetes packages and lifecycle management, professional mission scoring, Additional AI providers, multi-user authentication and authorization, OT safety models, hardened production deployment. The current app does not connect to production or execute malware.

CI runs unit tests, Python compilation and JavaScript syntax checks. Kubernetes and browser end-to-end testing are not included.

## Optional integrations
- OSV lookup: explicit consent sends package URLs and versions to the public OSV API. No host names or owners are transmitted. OSV resolves package version applicability; fixed versions and severity are not yet derived. Firmware/OS advisories still require imported vendor data.
- Local AI: start Ollama separately, install a model and set CYBERFORGE_OLLAMA_MODEL before starting CyberForge. The web UI sends the question only; the backend supports bounded user-supplied context. No automatic tool calls. AI results require verification.
- Runtime status: python -m cyberforge.runtime status --confirm-dedicated-cluster. The cluster name is generated per session and recorded locally. Stop explicitly.

## Professional decision exercises
Three additional progressive case studies (Black Ledger, Ghost Process, Silent Grid) use server-owned session state, choice-specific feedback and deterministic scoring. Add declarative JSON files under missions/. Sessions expire after one hour and are in-memory. These are branching-choice feedback exercises with fixed stage order, not live incident simulations or professional certification.

## Launch Kubernetes labs from the UI

Install Docker (running), kind and kubectl on the machine running CyberForge.
```sh
CYBERFORGE_ENABLE_K8S=1 python -m cyberforge
```
Open http://127.0.0.1:8080 → Training Labs → Live Kubernetes runtime.
Select a scenario, click Launch in Kubernetes, confirm, and monitor desired/ready replicas. Destroy lab removes the dedicated cluster. A provisioned status means the manifest was applied, not that every pod is ready. Only one managed cluster is allowed. The CLI and UI must not be used concurrently. The server must remain running during provisioning; after interruption, inspect and stop the retained cluster using the CLI if needed. UI access remains local-only, single-user and opt-in. No arbitrary kubeconfig, commands, or user-supplied workload manifests are accepted. This is not malware containment or a full emulation of the selected technologies.

## Run / down scripts and Helm charts

Install Python 3.11+, Docker, kind, kubectl and Helm 3.

- `./run.sh`: starts the host console with UI-managed Kubernetes labs. Each selected lab is now installed using the lab Helm chart.
- `./down.sh`: destroys the managed lab. Stop the foreground server with Ctrl-C first.
- `./run.sh --helm`: builds the app image, creates a dedicated local platform cluster, installs the app chart, and forwards port 8080 on loopback.
- `./down.sh --helm`: removes the platform release but retains its cluster and inventory PVC.
- `./down.sh --helm --purge`: deletes the dedicated platform cluster and all its data.

The app chart runs without Kubernetes credentials or Docker socket. Consequently UI lab provisioning is disabled in the Helm-hosted app; use the default host-console mode for UI-managed labs. Default kind networking may not enforce NetworkPolicy. Only synthetic benign lab workloads are supported. Charts and scripts require local validation.

## OrbStack on macOS
Enable Kubernetes in OrbStack settings, install Helm and kubectl, then run:
```sh
kubectl --context orbstack get nodes
./run.sh
```
The default host-console script detects the exact orbstack context and uses it rather than creating kind clusters. Alternatively:
```sh
CYBERFORGE_RUNTIME=orbstack CYBERFORGE_ENABLE_K8S=1 python -m cyberforge
```
Launch a lab from Training Labs. A unique cf-lab-* namespace is created with ownership labels, resource quota and restricted pod security, then the selected scenario's synthetic Helm workloads are installed. Destroy lab deletes only that verified namespace; OrbStack and unrelated workloads remain. All Kubernetes commands explicitly target the orbstack context. Use a dedicated lab-only OrbStack environment; namespace isolation and NetworkPolicy are not sufficient for hostile code. The platform --helm mode still uses the original separate kind cluster, and does not provide UI lab control. Stop the host server before running ./down.sh. OrbStack execution has not yet been integration tested.
