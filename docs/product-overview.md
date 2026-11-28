# CyberForge

**Understand. Simulate. Defend.**

CyberForge is a cyber defense and resilience workbench that helps security teams understand enterprise infrastructure, assess potential exposure, rehearse operational failures, and practice incident response in controlled environments.

> **Release status:** `1.0.0-rc.1` on [`feature/production-hardening`](https://github.com/marcrabadan/cyberforge/tree/feature/production-hardening). The `main` branch is an earlier development alpha. This candidate is not an approved production release. See the [release acceptance criteria](https://github.com/marcrabadan/cyberforge/blob/feature/production-hardening/docs/release-acceptance.md).

## Why CyberForge?

Security teams need to understand how vulnerabilities, infrastructure dependencies and defensive decisions interact. Training on generic systems can miss the dependencies and business context that make real incidents difficult.

CyberForge connects infrastructure modeling with vulnerability intelligence, resilience simulation, and hands-on defensive exercises. Teams can use a model of their own infrastructure without connecting to production systems.

## What you can do

| Capability | Outcome |
| --- | --- |
| Infrastructure intelligence | Import assets, components and relationships; inspect candidate advisories from NVD, CISA KEV, EPSS and OSV. |
| Visual infrastructure designer | Model zones and dependencies, import offline IaC metadata, create immutable snapshots and inspect architecture heuristics. |
| Resilience simulation | Model failure propagation, assess single-asset impact, compare baseline and candidate designs, and run regression plans. |
| Incident Command Center | Practice investigation, evidence preservation, containment, communication and authorized recovery. |
| SOC Investigation Workspace | Search synthetic events, review authorized imported evidence and document conclusions. |
| Cyber defense training | Explore decision missions, recovery exercises, sector scenarios, collaborative roles and learning paths. |
| Scenario Studio and Lab SDK | Author reviewed, versioned text-only scenarios on a saved infrastructure snapshot. |
| AI-assisted learning | Optional OpenAI, Anthropic, Ollama or compatible endpoints, with explicit consent and approved configuration. |
| Governance | Evidence-backed illustrative control themes, access policies, audit, retention and integration exports. |

## A typical workflow

1. Import an asset inventory and component list (CSV) or supported offline IaC metadata.
2. Define relationships and create a snapshot of the infrastructure.
3. Review candidate vulnerabilities and patch-impact planning.
4. Simulate failure and study cascading dependency impact.
5. Run a defensive exercise and evaluate decisions and recovery.
6. Compare a proposed architecture and export a report.

## Who is it for?

Security architects, SOC analysts, cyber defense teams, infrastructure and DevSecOps engineers, security instructors and organizations exploring operational resilience.

## Training scenarios

Selected examples: **Black Horizon**, **Ghost Process**, **DNS Eclipse**, **Broken Update**, **Zero Trust Migration**, **Critical Grid**, **Care Continuity**, **Sovereign Shield** and **The Human Factor**. Scenario mechanics vary; some use the shared fixed decision engine.

## Getting started

Use the release candidate branch for the capabilities described here. Python 3.12+ is required.

```bash
git clone https://github.com/marcrabadan/cyberforge.git
cd cyberforge
git checkout feature/production-hardening
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export CYBERFORGE_ENV=development
export CYBERFORGE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
printf '%s\n' "$CYBERFORGE_TOKEN"
uvicorn cyberforge.api:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>, connect with the token and create a project. Import `examples/assets.csv`, `examples/relationships.csv` and optionally `examples/advisories.json` (fictional data). Create a snapshot, simulate a dependency failure and start a lab. Do not expose the development profile publicly.

For OrbStack, use the repository's `scripts/run.sh` and `scripts/down.sh` with an explicitly selected context. Read the deployment guide before enabling a Kubernetes lab controller.

## Architecture & integrations

FastAPI, SQLite (development) or PostgreSQL, tenant RBAC, optional OIDC/Keycloak SSO, Helm deployment and an independent lab controller. Kubernetes exercises use trusted synthetic workloads in a dedicated namespace where configured; a separate disposable protocol suite exercises PostgreSQL, RabbitMQ and Keycloak. External AI and identity providers require credentials and configuration.

## Safety boundaries

- Vulnerability matches are **candidates**, not proof of exposure; verify vendor applicability.
- Simulated availability is logical, not a measured service-level guarantee.
- No production scanning, automatic patch deployment, malware execution or arbitrary workload execution.
- The Kubernetes range has bounded predefined exercises; it is not an arbitrary enterprise replica or hostile-code sandbox.
- Governance checks are illustrative, not regulatory certification. SCIM/webhook subsets require interoperability validation.

## Documentation & contribution

- [Technical README (current candidate)](https://github.com/marcrabadan/cyberforge/blob/feature/production-hardening/README.md)
- [Production deployment](https://github.com/marcrabadan/cyberforge/blob/feature/production-hardening/docs/production.md)
- [Provider configuration](https://github.com/marcrabadan/cyberforge/blob/feature/production-hardening/docs/providers.md)
- [Enterprise training](https://github.com/marcrabadan/cyberforge/blob/feature/production-hardening/docs/enterprise-training.md)
- [Governance and range](https://github.com/marcrabadan/cyberforge/blob/feature/production-hardening/docs/governance.md)
- [Release acceptance](https://github.com/marcrabadan/cyberforge/blob/feature/production-hardening/docs/release-acceptance.md)

Feedback from cyber defense professionals, architects, SOC teams and instructors is welcome. Please do not share secrets, production inventory or identifiable evidence in public issues.