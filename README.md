# CyberForge

**Cyber defense and resilience workbench.**

Understand enterprise infrastructure, assess vulnerability exposure, rehearse operational changes and train incident response — without connecting to production systems.

[![CI](https://github.com/marcrabadan/cyberforge/actions/workflows/ci.yml/badge.svg)](https://github.com/marcrabadan/cyberforge/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-blue)
![Release candidate](https://img.shields.io/badge/status-1.0.0--rc.1-orange)

**Release status:** 1.0.0-rc.1 is a release candidate, not an approved production release. The production deployment profile is subject to the [release gates](docs/production.md#release-gates-required).

## Why CyberForge?

CyberForge connects infrastructure intelligence with defensive training. Teams can import their asset inventory, identify candidate vulnerabilities, understand business-service dependencies and practice recovery decisions in a controlled environment. It is designed for security architects, SOC analysts, infrastructure teams and cyber defense training.

## Capabilities

| Area | Features |
| --- | --- |
| **Home** | Project readiness checklist driven by real project state, summary metrics, top exposure, recent exercises, ten example environments with real products and CVEs |
| **Infrastructure** | Layered inventory (network, compute, platform and data, applications, endpoints) with placement ("runs on"), network attachment, dependencies and redundancy; structured editor, placement tree, data-quality checks, layered topology, CSV import and export, offline IaC import |
| **Exposure** | Remediation queue showing each candidate's blast radius, known-exploited flag and fix; advisory import; NVD / CISA KEV / EPSS / OSV lookups |
| **Impact** | Outage simulation drawn on the dependency map with failure paths, redundancy groups and reduced-redundancy warnings, single-point-of-failure assessment, architecture review with common-mode checks, design comparison, regression checks |
| **Exercises** | One library for incident command, recovery labs, decision missions and quick drills; exercises on your own model; evidence investigation; scenario authoring and SDK |
| **Readiness and Governance** | Competency and learning paths, printable readiness report, control evidence, project access and retention, JSON exports |
| **Local AI mentor** | Optional Ollama guidance in development host mode; no automatic project-data export or tool execution |
| **Platform** | FastAPI, SQLite or PostgreSQL, tenant RBAC, audit records, Helm deployment and an independent Kubernetes lab controller |

Vulnerability results are candidates requiring vendor verification. Simulations describe logical dependencies, not verified production service availability. CyberForge does not execute malware, scan production networks or apply patches to real systems.

## Architecture

```mermaid
flowchart TD
    UI[Browser operations console] --> API[FastAPI]
    IDP[OIDC identity provider] -. access tokens .-> UI
    API --> AUTH[Authentication and tenant RBAC]
    AUTH --> SERVICES[Inventory / Intelligence / Simulation / Training]
    SERVICES --> DB[(SQLite development / PostgreSQL)]
    SERVICES --> FEEDS[NVD / KEV / EPSS / OSV]
    CTRL[Optional lab controller] --> DB
    CTRL --> LAB[Dedicated Kubernetes lab namespace]
    LAB --> JOBS[Fixed Jobs and synthetic asset Deployments]
```

The API and controller share persistent project state. The API does not mount Kubernetes credentials in controller mode. Only the controller manages trusted synthetic workloads in the dedicated lab namespace. Production defaults to logical simulation without live lab execution.

## Quick start

Requirements: Python 3.12+ and pip.

```bash
git clone https://github.com/marcrabadan/cyberforge.git
cd cyberforge
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export CYBERFORGE_ENV=development
export CYBERFORGE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
printf '%s\n' "$CYBERFORGE_TOKEN"
uvicorn cyberforge.api:app --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000), paste the generated token into the operator token field and connect. Keep the token private. The development profile is for loopback or a trusted local environment only.

### Try your first exercise

1. Sign in and create a project. Home shows a five-step path and the next step to take.
2. To explore first, choose one of the ten **Example environments** on Home and load it into the current empty project or a new project. They range from a single web server to a multi-region platform, and include a small office, a virtualized server room, a multi-site WAN, an internet provider edge with BGP and a manufacturing plant. Each comes with exercises; see [examples/environments](examples/environments). They use real products, versions and CVEs, checked against NVD, CISA KEV and Microsoft; the companies, hostnames and addresses are fictional.
3. Or, in **Infrastructure**, import [assets.csv](examples/assets.csv) and [relationships.csv](examples/relationships.csv), then add [advisories.json](examples/advisories.json) (two real CVEs, including a Windows one with a fixed build) in **Exposure**.
4. In **Exposure**, review the remediation queue and select **Show blast radius** on a candidate to see what depends on that asset.
5. Select **Rehearse incident** on the same candidate to run an incident on your own model, or choose any exercise in the **Exercises** library.
6. In **Governance**, build the readiness report and print or save it as PDF. Download the project report as JSON for archiving.

See [product strategy](docs/product-strategy.md) for the product assessment, positioning and roadmap behind this workflow.

[examples/iac](examples/iac) has Kubernetes, Docker Compose, Terraform plan and Ansible inventory files you can import in **Infrastructure**, with notes on what each format brings in. [components.csv](examples/components.csv) illustrates package inventory. External OSV correlation is opt-in and queries only explicitly public package coordinates. Never mark confidential package names as public.

## Training catalog

| Professional decision missions | Recovery scenarios |
| --- | --- |
| Black Ledger | Agent Override |
| Ghost Process | Event Storm |
| Silent Grid | Ghost Process |
| | Iron Shield |
| | Patch Storm |
| | Silent Grid |

Five additional quick contextual exercises cover patching, endpoint containment, DMZ outages, phishing and malware triage. The declarative catalogs live in [cyberforge/catalog](cyberforge/catalog). Mission decisions and recovery state are persisted per project; scoring is server-side.

In controller mode, recovery exercises can create one benign Deployment per scenario asset. Simulated failures change desired replica counts and the UI reports observed readiness. These are synthetic workloads, not full service-protocol emulation.

## Deployment options

| Mode | Database | Authentication | Labs |
| --- | --- | --- | --- |
| Local development | SQLite by default | Operator token or configured principals | Logical simulation |
| OrbStack development | PostgreSQL (the container image ships no SQLite) | Development bearer authentication | Fixed Jobs; controller mode supports per-asset Deployments |
| Production profile | PostgreSQL with verified TLS | OIDC access tokens | Logical by default; optional validated controller |

### OrbStack (no kind)

Install Docker, Helm and kubectl, and enable Kubernetes in OrbStack. Select the local context:

The container image ships no SQLite, so provision PostgreSQL first and create a Secret in the
`cyberforge` namespace with key `url` containing the connection string:

```bash
kubectl config use-context orbstack
export CYBERFORGE_TOKEN="$(openssl rand -hex 32)"
export CYBERFORGE_DATABASE_SECRET=cyberforge-postgres
./scripts/run.sh
```

In a separate terminal:

```bash
kubectl --context orbstack -n cyberforge port-forward svc/cyberforge 8000:8000
```

Open http://127.0.0.1:8000 and use the token from the first terminal. The script refuses to run when the current Kubernetes context does not match ORB_CONTEXT (default: orbstack).

For the independent controller, also set:

```bash
export CYBERFORGE_LAB_CONTROLLER=1
./scripts/run.sh
```

The script prepares a separate restricted lab namespace. This mode requires a CNI that enforces NetworkPolicy. To remove the release, use `./scripts/down.sh`; persistent data and secrets are retained. The scripts are intended for development, not production.

### Production deployment

Read the [production deployment and operations guide](docs/production.md) before deploying.

Prerequisites:

- Kubernetes, Helm, TLS ingress with HTTPS enforcement and ingress-level rate limits.
- PostgreSQL with verified TLS (`sslmode=verify-full`), backups and distinct migration/runtime credentials.
- OIDC provider issuing RS256 access tokens with the configured issuer, audience and administrator-managed `token_use`, `cf_tenant` and `cf_role` claims.
- Registry image built, scanned and referenced by immutable SHA-256 digest.
- Existing database connection Secret and ingress TLS Secret.

Initialize the database schema with the migration credential before deploying:

```bash
# Set CYBERFORGE_DATABASE_URL securely to the migration owner's TLS DSN first.
python -m cyberforge.db_init
```

Grant the runtime role only the permissions documented in the production guide. Supply deployment-specific values in a protected local file based on [values-production.yaml](helm/cyberforge/values-production.yaml).

```bash
helm upgrade --install cyberforge helm/cyberforge \
  --namespace cyberforge \
  -f helm/cyberforge/values-production.yaml \
  -f /secure/path/values.yaml \
  --atomic --timeout 5m
```

The production profile requires at least two API replicas, a digest-pinned image, TLS ingress and OIDC. Static operator tokens and direct Kubernetes lab mode are rejected. The browser currently accepts an externally obtained access token; optional browser SSO and token renewal require an approved public OIDC client.

Keep `labMode: local` until the dedicated lab namespace, admission controls, network isolation and cleanup have been validated.

## Data and configuration

| Variable | Purpose |
| --- | --- |
| CYBERFORGE_ENV | development (default) or production |
| CYBERFORGE_TOKEN | Local development operator token |
| CYBERFORGE_PRINCIPALS_JSON | Optional development bearer principals and roles |
| CYBERFORGE_DB | SQLite path for source installs (default cyberforge.db); not available in the container image, which ships no SQLite |
| CYBERFORGE_DATABASE_URL | PostgreSQL DSN; required by the container image and the Helm chart; verified TLS in production |
| CYBERFORGE_OIDC_ISSUER / AUDIENCE / JWKS_URL | OIDC configuration; each name uses the CYBERFORGE_OIDC_ prefix |
| CYBERFORGE_LAB_MODE | local, kubernetes (development), or controller |
| CYBERFORGE_OLLAMA_MODEL | Optional local mentor model; disabled in production |

### CSV formats

```csv
asset_id,type,hostname,zone,criticality,environment,site,owner,ip_address,vlan,os,os_version,vendor,model,firmware_version,software,software_version
```

Only the first five columns are required. Asset types, grouped by layer:

| Layer | Types |
| --- | --- |
| Network | `firewall`, `router`, `switch`, `load_balancer`, `network_segment` (VLAN or subnet) |
| Compute | `server`, `hypervisor`, `virtual_machine`, `kubernetes_cluster`, `kubernetes_node`, `storage` |
| Platform and data | `database`, `message_queue`, `cache`, `identity`, `dns` |
| Applications | `application`, `service` |
| Endpoints | `pc`, `ot_device` |
| Other | `other` |

Rules for the optional columns:

- `environment` is one of `production`, `staging`, `test`, `development` or `dr`. Common spellings such as `prod`, `stage`, `uat`, `qa` and `dev` are converted.
- `ip_address` holds up to eight addresses or address/prefix values, separated by commas. For a `network_segment` it is the subnet, for example `10.0.20.0/24`.
- `vlan` is 1–4094. A `VLAN` prefix such as `VLAN10` is accepted.
- `hostname` and `zone` are limited to 255 characters, and `site` and `owner` to 200.
- `software` and `software_version` record the product an asset runs, such as a database engine. Advisories with `"component": "software"` match them, just as `os` and `firmware` advisories match the OS and model/firmware fields.

Security and operations attributes go in `attr.<name>` columns, or in the asset editor. Which attributes each type uses is defined in [asset-types.json](cyberforge/static/asset-types.json). Lists are comma-separated and yes/no values accept `true`, `false`, `yes` or `no`. Attribute columns may hold up to 64 KiB, enough for 500 installed patches or 64 BGP peers, so an exported file imports again unchanged.

Importing updates existing assets column by column. A column that is not in the file keeps its stored value, so an older or partial export never erases attributes. An `attr.<name>` column that is present but empty clears that one attribute. Columns CyberForge does not know are listed as ignored, and attribute-like columns with the wrong prefix (such as `attr_base_os`) are rejected.

| For | Attributes |
| --- | --- |
| Applications and data services | `deployment` (container, kubernetes, virtual_machine, bare_metal, serverless, saas), `container_image`, `image_digest` (`sha256:…`), `base_os`, `language`, `language_version`, `framework`, `internet_facing`, `listening_ports` (`443/tcp, 53/udp`), `authentication`, `data_classification` |
| Servers, VMs, nodes and PCs | `os_build`, `last_patched` (YYYY-MM-DD), `installed_patches` (for example `KB5050001`), `auto_updates`, `endpoint_protection`, `disk_encryption` (PCs) |
| Routers, firewalls, switches | `mgmt_access` (out_of_band, internal, internet), `mgmt_protocols`, `snmp_version`, `aaa`, `config_backup`, `routing_protocols`, `bgp_asn`, `bgp_peers` (JSON list of `neighbor`, `remote_asn`, `auth` none/md5/tcp-ao, `max_prefix`, `rpki_rov`, `inbound_filter`, `description`) |

### Software inventories and vulnerability detection

Each asset can carry a software list:

- **SBOMs:** import CycloneDX or SPDX JSON from syft, trivy or `docker sbom` in the asset editor. Package URLs are mapped to OSV ecosystems: PyPI, npm, NuGet, Maven, Go, crates.io, RubyGems and Packagist, plus Debian, Ubuntu and Alpine OS packages, scoped to the distribution release and listed by source package (syft's `upstream` qualifier, trivy's `SrcName`/`SrcVersion` properties or SPDX `sourceInfo`). Entries are skipped, with the reason shown, when they have no package URL, no version or an unrecognised distribution, or a package type CyberForge does not check yet, such as `rpm` or `generic`. The image, digest, base OS and dominant language can fill empty attributes; values that fail validation are reported and left out. Pretty-printed SBOMs are compacted before upload; the request limit is 4 MB.
- **Privacy:** packages are public only when you say so at import. Even then, the application the SBOM describes and names starting with your private prefixes (such as `@acme/`) stay private and are never sent to OSV.
- **Installed software:** for servers and PCs, import a CSV with `name,version` and optional `ecosystem` (default `Application`).
- **Project-wide:** the components CSV under **Import and export** replaces every asset's list at once.

Vulnerability candidates come from three sources:

- **Local advisories (offline):** `os`, `firmware` and `software` advisories match exact product and version. `software` advisories also match installed applications and packages. An advisory with `fixed_patch` (such as a KB number) is not reported for assets whose `installed_patches` include it. An `os` advisory with `fixed_build` (such as `10.0.17763.6293`) is not reported for assets whose `os_build` is that build or later in the same release. Windows cumulative updates replace each other, so the build is the reliable patch level.
- **OSV (opt-in):** only packages explicitly marked public, and only after you confirm, are sent to OSV as ecosystem, name and version. A check covers up to 500 packages in one batch request, then fetches details for up to 100 new records within 30 seconds. Details include the CVE, taken from `aliases` or, for Debian, Ubuntu and Alpine records, from `upstream`. Anything not reached is reported, and the next check continues. Results are cached for 24 hours; a package with more than 100 records is flagged.
- **NVD, CISA KEV and EPSS:** lookups for a CVE you type.

### Prevention checks

The architecture review also flags configuration that invites compromise:

- management interfaces reachable from the internet, and management over telnet, HTTP, FTP or TFTP;
- SNMP v1 or v2c;
- administrator sign-in with local accounts only, and devices without configuration backups;
- services with no authentication (high when internet-facing);
- BGP peers without inbound prefix filters, session authentication, a maximum-prefix limit or RPKI origin validation;
- container images on a moving tag without a digest;
- workloads without an SBOM;
- patches older than 30 days (high after 90);
- PCs without disk encryption, and servers, hypervisors, VMs, nodes and PCs without automatic updates or endpoint protection;
- internet-facing assets with known exploited or high-scoring vulnerabilities on a recorded version.

Snapshots record topology, not software, so assessments of a snapshot skip the SBOM check.

Deleting an asset in the inventory editor also deletes its software list, after confirmation.

[examples/sbom](examples/sbom) has CycloneDX, SPDX and installed-software examples.

```csv
source_id,target_id,relation_type,group
```

```csv
asset_id,ecosystem,name,version,public
```

Direction is always the asset first, then what it needs. Relationship types:

| Type | Meaning | Failure propagates |
| --- | --- | --- |
| `runs_on` | Placement: the asset runs on a server, hypervisor, virtual machine, Kubernetes cluster or node, or an asset of type `other` | Yes |
| `attached_to` | The asset needs this `network_segment` | Yes |
| `depends_on` | The asset needs this service, data store or device | Yes |
| `connects_to` | Traffic flow, for security review | No |
| `hosts` | Legacy context link | No |

An asset runs on one host at a time. To show replicas or failover across several hosts, put the hosts in one redundancy group. Placement loops are rejected.

The group column is optional and applies to `runs_on`, `attached_to` and `depends_on`. Links from the same asset that share a group name form a redundancy group: the asset fails only when every member of the group fails. A group needs at least two members of one relationship type, and group names follow the asset ID format. Links without a group are mandatory, so files without a group column behave as before. For example, a load balancer with two web servers:

```csv
source_id,target_id,relation_type,group
lb,web-01,depends_on,web-pool
lb,web-02,depends_on,web-pool
lb,firewall,depends_on,
```

Redundancy assumes that the remaining members have enough capacity and fail over instantly. The architecture review flags redundancy groups whose members share a prerequisite, such as two DNS servers on the same switch. Re-importing assets updates matching IDs; relationship and component commits replace their respective lists. Criticality is 1–5.

### SQLite to PostgreSQL migration

Run this from a source install (the container image ships no SQLite). Stop all writers, back up SQLite, set CYBERFORGE_DATABASE_URL to the destination and initialize its schema. Validate, then apply:

```bash
python -m cyberforge.migrate /path/to/cyberforge.db
python -m cyberforge.migrate /path/to/cyberforge.db --apply
```

The migration is transactional and idempotent for identical project records; conflicts abort the import. Verify migrated data before resuming writes. Historical embedded audit records are not automatically backfilled into the new audit table.

## Security and operations

Production uses verified OIDC access tokens, tenant-scoped roles, database-backed authenticated rate limits and transactional audit events. The application limits request bodies to 4 MiB, projects to 100 per tenant and stored project data to 64 MiB per project. Audit records are not immutable against database administrators; export them to appropriate restricted storage.

- `GET /health`: process liveness.
- `GET /ready`: database readiness.
- `X-Request-ID`: request correlation.
- Structured HTTP events: status, route template, duration and request ID, without request bodies or tokens.
- Development API documentation: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs); disabled in production.

Use a managed backup/restore strategy, centralized logs, ingress protections, security updates and an independent security review. Do not expose the development profile publicly or treat namespace isolation as a sandbox for hostile code.

## Testing

```bash
python -m unittest discover -s tests -v
node --check cyberforge/static/app.js
node --check cyberforge/static/graph.js
helm lint helm/cyberforge
```

For PostgreSQL-specific tests, point CYBERFORGE_DATABASE_URL at a disposable test database, not production.

The application, protocol lab and CI use the runtime versions in `requirements-constraints.txt`.
Refresh the constraints from a clean Python 3.12 environment and exercise API requests, the
PostgreSQL suite, the controller and the security scan together. FastAPI's request telemetry
depends on the OpenTelemetry logger API. Both packages may install successfully even when
their call signatures differ.

With a local server running:

```bash
python scripts/smoke.py
# For a Kubernetes-backed instance:
python scripts/smoke.py --require-kubernetes
```

The smoke test creates a synthetic project and retains it for inspection. CI includes unit and API integration tests, PostgreSQL concurrency and migration tests, authentication tests, HTTP smoke, Helm guardrails, dependency audit and container build. Check the [actual workflow results](https://github.com/marcrabadan/cyberforge/actions) before accepting a release.

## Roadmap and release gates

See [technical roadmap](docs/roadmap.md) and [production guide](docs/production.md).

Before commercial production: validate real IdP integration and token renewal, browser end-to-end flows, staging load and backup/restore, container scanning and supply-chain provenance, cluster isolation (if enabled), monitoring, retention and independent security review. Vendor-specific firmware/OS applicability, capacity-aware redundancy and failover timing, and full protocol emulation remain future work.

CyberForge is a defensive training and infrastructure analysis platform. It does not claim to be an antivirus, penetration-testing service or certified production security control.

## 0.6 advanced training (P0–P3)
Incident Command Center: four authored advanced scenarios plus snapshot-based custom exercises, conditional outcomes, simulated time, risk, exposure, evidence, dependency-weighted availability and illustrative cost units. Infrastructure includes a visual draft editor (150 visible assets), atomic revision-checked saves and declared-control architecture heuristics. Competency reports summarize the current operator's completed incidents in a project. No live exploitation, real cost estimates, compliance certification, or automatic changes to production. See docs/advanced-training.md.

## 0.7 scenario authoring and sector exercises (P4–P5)
Scenario Studio supports manual authoring and optional local Ollama drafting of bounded text-only scenarios. Explicit human review is required before publication; published drafts use a selected immutable snapshot and the fixed defensive engine. AI authoring is off by default in production; an operator may configure a trusted HTTPS model gateway and explicit consent. Manual authoring remains available. Collaborative incidents support facilitator, commander, analyst, containment, recovery and observer roles, explicit same-tenant membership by subject ID, attributed decisions, optimistic revisions and separate team scores. Refresh shared exercises to see other decisions. Six fictional sector labs cover industrial continuity, payment integrity, financial fraud, electric utility, healthcare and water utility continuity; restoration requires sector-specific authorization gates. See [P4–P5 guide](docs/sector-training.md).

## 0.8 enterprise simulation (P6–P11)
Fixed HTTP services with real DNS loopback and in-memory database checks, local queue and identity fixtures in controller recovery mode; adaptive logical incident pressure, 12 additional authored incidents, snapshot resilience scoring, searchable synthetic SOC events and evidence notes, baseline/candidate design comparison with explicit alternative dependencies, and instructor-managed learning paths with historical personal results. See [enterprise simulation guide](docs/enterprise-training.md). Real cluster isolation and browser validation remain release gates. These are bounded training models, not actual enterprise protocols for every service, live attacks, or verified security certifications.

## 0.9 validation and real protocol lab
Run `./scripts/protocol-lab.sh` to exercise real disposable PostgreSQL SQL, RabbitMQ AMQP, and Keycloak OIDC services on an internal Docker network. No host ports are exposed. The normalized JSONL output can be imported into an incident in SOC Investigation Workspace with explicit authorization and source provenance. The existing Kubernetes recovery pods still use bounded service fixtures; the real-protocol suite is a separate disposable lab, not a live replacement in every recovery exercise. Resilience now evaluates every supported asset for single-failure impact. CI adds Chromium UI tests, database backup/restore and a disposable k3d isolation and controller lifecycle check (not kind). Run `./scripts/verify_isolation.sh --context orbstack --confirm-disposable` against a disposable local environment; requires kubectl, Helm and Python with PyYAML. See docs/validation.md for release boundaries.

## 0.10 infrastructure lifecycle and governance
Connected Enterprise Range (fixed gateway/backend HTTP dependency in controller mode), offline IaC metadata import, scheduled snapshot regression plans, evidence-backed illustrative control checklists, reviewed versioned SDK templates, project-level access policy, optional incident retention and pull-based integration JSON. Four additional tabletop labs: Sovereign Shield, The Human Factor, Broken Update and Zero Trust Migration. See [governance and range guide](docs/governance.md). The new release remains a candidate; SCIM, external webhooks, complete clause-level compliance coverage and arbitrary enterprise topology deployment are not implemented.

Optional browser SSO (Authorization Code with PKCE and in-memory renewal), range checkpoints, SDK evidence and weights, and an offline regression gate CLI are documented in the governance guide. Real IdP browser integration must be validated in staging.

## 1.0 release candidate
The release candidate adds versioned migrations, bounded PostgreSQL pooling, transactional scheduled audit, regression result identity binding, concurrent range/restart tests, optional browser refresh-token revocation, protected Prometheus metrics, optional OTLP tracing and improved UI table navigation. See [production guide](docs/production.md), [threat model](docs/threat-model.md) and [release acceptance](docs/release-acceptance.md). Stable 1.0.0 publication remains gated on exact-commit CI, container scanning, independent security review and representative deployment acceptance. Do not treat this candidate as a certified production release.

Release candidate enterprise additions: opt-in tenant-scoped SCIM user lifecycle, signed minimal webhook outbox and scenario-specific debriefs for eight priority labs. These integrations require approved deployment configuration and staging validation. No stable release tag has been created.

## Authentication and AI providers
Optional Keycloak-brokered sign-in choices for Google, Microsoft Entra ID, GitHub, GitLab, Okta, Auth0 and other compatible IdPs. Choose approved OpenAI, Anthropic Claude, self-hosted Ollama or OpenAI-compatible inference in AI mentor and Scenario Studio. See [provider configuration](docs/providers.md). External provider credentials and deployments are not bundled.
