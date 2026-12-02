# CyberForge production release candidate

This is a hardened deployment profile, not a production certification. Do not enable live workloads before validating cluster isolation.

## Prerequisites
- Managed PostgreSQL with encrypted storage, backups, verified TLS (sslmode=verify-full and trusted CA), least-privilege app credentials. Production does not run schema DDL at startup. Initialize schema with a migration credential before deploying.
- OIDC issuer with signed RS256 access tokens, exact issuer and audience and administrator-managed claims token_use=access, cf_tenant and cf_role (admin/editor/viewer). Tenant admins are tenant-scoped. The application accepts access tokens through its existing token input; interactive SSO/refresh is not implemented. Use short-lived tokens.
- Kubernetes with two API replicas, TLS ingress, private Service, ingress controller enforcing TLS redirect, request size/timeouts, IP and connection rate limits. Configure a trusted CA for PostgreSQL, DNS and restricted network egress at platform level. No automatic external scan or host access.
- Build, scan and publish the image in your own registry; deploy by immutable digest, not a tag.

## Deployment
Create an existing Secret cyberforge-postgres with key url using your secret manager. Do not commit credentials. Ensure the namespace exists and TLS Secret is issued for the public hostname. Copy values-production.yaml and fill in image (digest), OIDC and ingress fields. Set labMode=local unless a separately isolated training namespace has been validated.

```sh
helm upgrade --install cyberforge helm/cyberforge -n cyberforge \
  -f helm/cyberforge/values-production.yaml -f /secure/path/values.yaml --atomic --timeout 5m
```

Run python -m cyberforge.db_init using the migration owner's TLS DSN first. Grant the runtime role SELECT/INSERT/UPDATE on projects, SELECT/INSERT on audit_events (no UPDATE or DELETE), and SELECT/INSERT/UPDATE/DELETE on request_limits; grant schema USAGE, not ownership or CREATE. The chart expects existing database and TLS secrets. Configure network isolation at the cluster level; TLS termination does not automatically imply a redirect or secure ingress configuration. API has no Kubernetes token in local or controller mode. Only trusted synthetic lab images are supported.

## Operations
/health is process liveness; /ready queries database. Correlate logs using x-request-id. Forward JSON request events to centralized logs; log policy must exclude credentials and bodies. Structured request events are emitted through uvicorn.error at INFO. Disable default access logs if request paths contain sensitive object identifiers. Application quotas: 4 MiB request, 100 projects/tenant, 64 MiB per stored project, 120 reads/30 writes per authenticated user per minute. Configure ingress limits for anonymous and slow clients and keep upstream JWKS protected. Audit rows are appended transactionally with successful writes, and are not immutable against database admins; export to write-once storage with restricted access. Existing embedded audit histories remain in project JSON; migration/backfill is not automatic. Apply retention and deletion policies based on agreements.

Use managed database point-in-time recovery. Verify restoration on an isolated instance, record RPO/RTO, test Helm rollback and keep a pre-deploy backup. Monitor PostgreSQL locks, request duration/error rates, connection use, audit growth and lab cleanup. Run the existing smoke script using a short-lived access token. Do not run destructive tests against production.

## Release gates (required)
- CI unit/integration, dependency audit, image build, chart validation.
- Staging with real IdP/JWKS rotation, issuer/audience/tenant tests, TLS and ingress limits.
- Browser end-to-end including login/token renewal, project switching and lab flows.
- Real PostgreSQL backup/restore and load/concurrency tests, connection budget and migration rehearsals.
- Image/SBOM scanning, vulnerability remediation, supply-chain provenance and independent security review.
- Kubernetes restricted admission, network-policy enforcement, resource quotas and cleanup under controller restarts, if enabled.
- On-call alerts, incident runbook, privacy/retention signoff, pilot acceptance.

Do not claim production-ready until these gates pass. This profile does not include interactive OIDC login, normalized relational storage, versioned schema migrations, immutable external audit, live cluster verification or production monitoring infrastructure.

Optional Scenario Studio generation: off by default. Enable only an approved private HTTPS Ollama-compatible gateway with operator-managed model and token Secret, verified TLS, restricted egress, data handling approval and explicit user consent. Manual authoring needs no model. See [sector training](sector-training.md). Real provider connectivity and security must be validated in staging; no model has operational tools.

## Automated verification in 0.9
CI now exercises browser workflows, database dump/restore, real isolated protocol transactions and the chart network policy using a disposable k3d cluster. These checks do not certify the target environment. Run the isolation verification on a disposable representative cluster with the intended CNI and restricted admission; CI also exercises actual controller reconciliation and cleanup on the disposable cluster; repeat in the representative staging cluster. Production OIDC browser SSO and token renewal, real IdP TLS, performance SLOs, backup retention/PITR, external monitoring and independent security signoff remain gates.

0.10 adds optional browser OIDC Authorization Code + PKCE with in-memory token renewal; configure the public client and issuer-origin endpoints as described in [governance](governance.md). Production IdP browser validation, provider logout/revocation, SCIM and independent security acceptance remain required. Do not treat the feature as a certified SSO integration.

## 1.0 release candidate migration
Before upgrading, stop writers and run `python -m cyberforge.db_init` with the schema-owner credential. The forward-only schema migrations create and maintain `schema_versions`; grant runtime SELECT on that table in addition to previous grants. The production API/controller/scheduler refuse to start with an outdated schema. Production PostgreSQL connections use a per-process bounded pool (max eight connections); size database connection limits for all replicas. Restore a backup to roll back schema changes. The scheduler records successful retention/regression operations transactionally in persistent audit. The regression CLI now requires trusted expected project, candidate snapshot and both snapshot digests; this is identity binding, not signature/authenticity verification.

The optional browser revocation URL must use the same HTTPS issuer origin. Clearing session always removes tokens and the visible project; when configured the client requests refresh-token revocation. This is not provider-wide logout or instantaneous revocation of already issued JWTs. CI exercises the public-client flow against a disposable TLS Keycloak instance, including refresh rotation and revocation; the browser test accepts the disposable self-signed certificate, while the API verifies it using the test CA. Validate your actual provider and TLS in staging.

Observability: configure `observability.metricsSecret` (Secret key `token`, at least 24 characters) for the authenticated `/metrics` endpoint. Scrape each API pod directly with a bearer token; do not expose credentials or public scrape endpoints. Metrics use bounded route templates and status codes. Optional `observability.otlpEndpoint` is an operator-controlled HTTPS OTLP HTTP `/v1/traces` endpoint; spans sample 10% and omit payload, user and project identifiers. API structured logs include sampled trace IDs. CI includes a small routine-read latency smoke; it is not a production SLO or a 100-user capacity test. See release acceptance for representative load testing.

Optional SCIM subset: `scim.tokenSecret` points to a Secret with `tokens.json` mapping tenant IDs to SHA256 digests of separate high-entropy (24+ characters) provisioning tokens. For configured tenants all API users must have an active SCIM record whose immutable externalId equals the IdP access token subject. Provision before enabling or administrators will be locked out. `/scim/v2/Users` supports create, get/list with exact filters and pagination, replace, patch active/userName, and soft delete. No role assignment, groups, password management, bulk operations or full SCIM interoperability claim. SCIM records and operations are tenant-scoped; provisioning cannot elevate OIDC roles. Migration v3 requires runtime SELECT/INSERT/UPDATE grants on scim_users. Validate actual IdP mapping and deprovisioning in staging. SCIM audit operations are stored under synthetic scope scim:TENANT; restrict DB access and export under operator procedure.

Optional outbound webhooks: configure `webhooks.configSecret` with key `webhooks.json` mapping tenant IDs to `{url,secret}`; URL is an approved HTTPS endpoint and secret is 32+ high-entropy characters. Enable project notifications explicitly in Administration, and enable the scheduler. Only minimal opaque project/reference IDs, event type and timestamps are sent for incident completion or regression failure. No evidence, user identities, tokens or inventory. HMAC-SHA256 covers `timestamp + '.' + exact UTF-8 body`; receiver verifies timestamp and signature and deduplicates event ID. No redirects/proxy; restrict egress at deployment. Persistent outbox retries up to five times, with bounded leases and at-least-once delivery; in-flight delivery cannot be recalled. Disable cancels queued events. Admin can inspect status and overflow. Actual ticketing/SIEM receiver integration remains deployment-specific.

Production container disables Uvicorn raw URL access logging to avoid leaking authorization callback codes and SCIM query parameters; use the route-template structured HTTP log instead. Configure ingress logging to redact query strings and authorization headers. Unknown JWKS key IDs are refresh-throttled per process (15 seconds); use ingress limits as well, and allow for bounded delay during key rotation. Do not rely on application rate limiting alone.

## Multiple providers
See [identity and AI provider configuration](providers.md). Keycloak broker aliases support social and enterprise upstream logins without changing the trusted issuer. OpenAI, Anthropic, private Ollama and OpenAI-compatible inference are operator-configured and tenant-allowlisted; credentials are server-side only. Validate actual upstream OAuth and inference endpoints before deployment.

### Runtime image hardening
The application image uses the supported Python 3.12 Alpine 3.23 variant, applies available distribution updates, and requires binary Python wheels so a compiler toolchain is not installed in the runtime. The Debian-based image scan on run 46037419219 reported 82 high-severity matches covering 24 CVEs, with no fixes listed for those matches. Changing distributions reduces the installed OS package set but does not prove that shared libraries are patched. CI and release publication retain the blocking high/critical scan, including unfixed findings, and preserve the package database. CI also starts the actual image as UID 10001 with a read-only root filesystem and tests imports, CA trust and the HTTP workflow. Kubernetes lifecycle tests exercise the same Dockerfile. Do not promote until the new scan and runtime tests pass; review any residual CVEs against upstream advisories rather than suppressing them.

Temporary security backport candidate: see [runtime library backports](security-backports.md). This is a source rebuild with local APK revisions, not an official patched Alpine package release; remove it in favor of vendor packages once available. The strict raw image scan remains mandatory.
