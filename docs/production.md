# CyberForge deployment and operations

Use the PostgreSQL project profile for the console. The development source install uses SQLite. The container requires PostgreSQL. The [acceptance record](release-acceptance.md) lists the evidence still required before promotion.

## Prerequisites

- Managed PostgreSQL with encrypted storage, verified TLS (`sslmode=verify-full` and a trusted CA), point-in-time recovery and separate schema-owner and runtime roles. Use protected credentials and make the CA available to every database client. The runtime performs no production DDL.
- An approved, scanned image pinned by digest. Two or more API replicas, private Service, HTTPS ingress with TLS redirect, request size, time, connection and anonymous rate limits. Restrict egress to authorized endpoints. Redact query strings, callback codes, tokens and bodies from logs.
- An RS256 issuer and JWKS URL with exact issuer and audience. Require `token_use=access`, `sub`, `cf_tenant` and `cf_role` (admin/editor/viewer) under administrator control. Production rejects static tokens. Development principal-file admins are also tenant-scoped. The single development operator token has global project access and must stay on a trusted isolated installation.

## Deployment

Use the intended Kubernetes context and an existing namespace `cyberforge`. Supply Secret `cyberforge-postgres`, key `url`, with the **runtime** TLS DSN. Supply an ingress TLS Secret. Keep the migration DSN outside Kubernetes. Fill in the image digest, OIDC issuer, audience, JWKS URL, ingress class, hostname and TLS Secret in a protected override. Leave `labMode: local` during initial validation.

From the matching source checkout with its Python dependencies, export the owner DSN as `CYBERFORGE_DATABASE_URL` only for the migration process. Example SQL assumes a dedicated database, public schema and precreated `cf_runtime` login. Supply `PGSERVICE=cf_owner` through a protected PostgreSQL service file pointing to the same database.

```sh
python -m cyberforge.db_init
unset CYBERFORGE_DATABASE_URL
PGSERVICE=cf_owner psql -X -v ON_ERROR_STOP=1 <<'SQL'
GRANT USAGE ON SCHEMA public TO cf_runtime;
GRANT SELECT ON schema_versions TO cf_runtime;
GRANT SELECT, INSERT, UPDATE ON projects, scim_users TO cf_runtime;
GRANT SELECT, INSERT ON audit_events TO cf_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON request_limits TO cf_runtime;
SELECT version FROM schema_versions ORDER BY version;
SQL
helm upgrade --install cyberforge helm/cyberforge -n cyberforge \
  -f helm/cyberforge/values-production.yaml -f /secure/path/values.yaml --atomic --timeout 5m
kubectl -n cyberforge rollout status deployment/cyberforge --timeout=180s
curl -fsS "$BASE_URL/health"
curl -fsS "$BASE_URL/ready"
```

Expect versions 1, 2 and 3, a completed rollout and HTTP 200 on both probes. Confirm the runtime role cannot create objects, update or delete audit rows, or inherit owner permissions. Sign in as a tenant operator and confirm project visibility and a viewer write denial. In authorized disposable staging only, run `python scripts/smoke.py --url "$BASE_URL"` with a short-lived access token in `CYBERFORGE_TOKEN`. It writes a synthetic project and exercises a deprecated compatibility Job. Run the normal console journeys as well.

For controller mode, first validate a distinct restricted namespace and enforcing CNI as described in [validation](validation.md). Set `labNamespace` and `labMode: controller`. Only the controller should have workload-management access. Rehearse cleanup before permitting operators to start exercises. The local and controller API pods do not mount Kubernetes service credentials.

## Upgrade and recovery

1. Record the current image digest, chart values, revision (`helm history cyberforge -n cyberforge`), schema versions, timestamp and approved RPO/RTO. In a synthetic reference project save the project ID, export, model revision, snapshot digest and a known in-progress incident ID. Keep evidence private. Finish or stop live labs and confirm their workloads and run networking are gone.
2. Quiesce ingress writes, suspend the scheduler if installed, wait for active jobs to finish and stop API and controller writers. Include other clients. Preserve database roles, grants, CA, secrets and any external keys separately. Take a managed recovery point and a protected logical dump. Use a unique file path and a backup role able to read all required rows.
3. Rehearse on an empty isolated restore destination with the same roles and extensions. The following uses distinct service definitions. Keep restored controllers, scheduler and outbound integrations disconnected from real receivers.

```sh
set -eu
umask 077
backup=$(mktemp -d)
PGSERVICE=cf_backup pg_dump -Fc -f "$backup/project.dump"
pg_restore --list "$backup/project.dump" > "$backup/contents"
pg_restore --exit-on-error --single-transaction --dbname='service=cf_restore' "$backup/project.dump"
for db in cf_backup cf_restore; do
  for table in projects audit_events request_limits schema_versions scim_users; do
    PGSERVICE="$db" psql -XAt -v ON_ERROR_STOP=1 -c \
      "SELECT row_to_json(t)::text FROM $table t ORDER BY row_to_json(t)::text COLLATE \"C\"" > "$backup/$db-$table"
  done
done
for table in projects audit_events request_limits schema_versions scim_users; do
  cmp "$backup/cf_backup-$table" "$backup/cf_restore-$table" || exit 1
done
```

4. Expect identical rows while writers are paused. Encrypt and retain the dump per policy and securely dispose of comparison files. For an older database compare its existing tables before migration. Run the deployment migration and grants on the clone, then test the candidate against that clone. Reopen the reference project, compare its report and snapshot, resume the incident and verify an unauthorized account cannot read it. Record recovery time and last recovered transaction. Repeat with managed PITR and failover under representative load.
5. For an approved upgrade, repeat the migration, grants and rollout against the backed-up target with writers paused. Migrations are forward-only, transactional and retryable. After interruption check schema history and rerun `python -m cyberforge.db_init` as owner. Never insert missing version numbers manually. Verify probes, data and access before restoring traffic, controller and scheduler. Check pending deliveries for duplicate events.
6. If the schema is unchanged, restore the previous approved chart with `helm rollback cyberforge "$REVISION" -n cyberforge --wait`. Helm rollback does not revert data. If incompatible, keep writes stopped, restore the prior recovery point to a fresh instance, validate it with the prior digest, switch the runtime Secret and restart all consumers. Reconcile post-backup writes before reopening. Preserve the failed instance for diagnosis.

For SQLite conversion use the [project-only importer](../README.md#sqlite-to-postgresql-migration). It reads the source in read-only mode. Embedded audit stays in each project. Archive standalone audit and provisioning records separately and reconcile user identities before cutover.

## Monitoring and troubleshooting

- `/health` checks liveness. For a failing `/ready`, check TLS trust, grants, connectivity and schema history before restarting. Inspect `kubectl -n cyberforge logs deployment/cyberforge --tail=100` and correlate `x-request-id`. Scrape every API replica using `observability.metricsSecret` (key `token`, 24+ characters) at bearer-protected `/metrics`. Verify unauthorized scrapes fail. Optional `observability.otlpEndpoint` uses HTTPS OTLP HTTP ending in `/v1/traces` with 10% sampling.
- Route errors, high request duration, connection saturation, failed CronJobs, backup age and orphaned labs to a named on-call team. Check `cyberforge_http_requests_total` and `cyberforge_http_duration_seconds`, PostgreSQL locks, pool use and audit growth. Budget up to eight connections per project process plus administrative headroom. Project profile limits include 4 MiB requests, 100 projects per tenant, 64 MiB per project and 120 reads/30 writes per authenticated user per minute. For 429 honor Retry-After.
- For 401 check issuer, audience, clock, JWKS and claims. Unknown key refresh is throttled for 15 seconds per process. For 403 check role, ACL and SCIM active state. A 404 can mean hidden project or incident. On 409 reload the model and review concurrent changes. A stalled controller needs its own logs, namespace RBAC, pod events, quotas and CNI checks. Preserve network policies until cleanup finishes.
- Audit is transactional for project mutations. Export to restricted write-once storage to protect against database administrators. Review retention and isolate backup access.

## Optional integrations

Browser login supports an approved public OIDC client, S256 PKCE, in-memory refresh and optional same-origin refresh-token revocation. See [governance](governance.md). Local clearing does not end the provider session or invalidate an existing access JWT. Retest the production IdP, TLS, broker and key rotation independently.

Optional SCIM subset: `scim.tokenSecret` points to a Secret with `tokens.json` mapping tenant IDs to SHA256 digests of separate high-entropy (24+ characters) provisioning tokens. For configured tenants all API users must have an active SCIM record whose immutable externalId equals the IdP access token subject. Provision before enabling or administrators will be locked out. `/scim/v2/Users` supports create, get/list with exact filters and pagination, replace, patch active/userName, and soft delete. No role assignment, groups, password management, bulk operations or full SCIM interoperability claim. SCIM records and operations are tenant-scoped; provisioning cannot elevate OIDC roles. Migration v3 requires runtime SELECT/INSERT/UPDATE grants on scim_users. Validate actual IdP mapping and deprovisioning in staging. SCIM audit operations are stored under synthetic scope scim:TENANT; restrict DB access and export under operator procedure.

Optional outbound webhooks: configure `webhooks.configSecret` with key `webhooks.json` mapping tenant IDs to `{url,secret}`; URL is an approved HTTPS endpoint and secret is 32+ high-entropy characters. Enable project notifications explicitly in Administration, and enable the scheduler. Only minimal opaque project/reference IDs, event type and timestamps are sent for incident completion or regression failure. No evidence, user identities, tokens or inventory. HMAC-SHA256 covers `timestamp + '.' + exact UTF-8 body`; receiver verifies timestamp and signature and deduplicates event ID. No redirects/proxy; restrict egress at deployment. Persistent outbox retries up to five times, with bounded leases and at-least-once delivery; in-flight delivery cannot be recalled. Disable cancels queued events. Admin can inspect status and overflow. Actual ticketing/SIEM receiver integration remains deployment-specific.

The project outbox uses five attempts. A separately provisioned PostgreSQL versioned workspace uses its own signed v2 outbox for change, validation and invariant events, up to six attempts. A configured tenant endpoint there may receive revision IDs and invariant witnesses. Review this data before opting in. The console Helm profile and `db_init` provision only project storage. The optional workspace API additionally requires the model and twin schemas, restricted roles, explicit workspace grants and, in production, `CYBERFORGE_MODEL_APP_PASSWORD` and `CYBERFORGE_TWIN_APP_PASSWORD`. Absent storage returns 503. Do not use CI passwords in a deployment.

See [provider configuration](providers.md) for administrator-approved identity brokers and optional Scenario Studio models. Keep external providers disabled until egress and privacy reviews pass.

## Release gates (required)

Use [release acceptance](release-acceptance.md) to track exact-commit CI and independent evidence. The PostgreSQL-only image ships without SQLite. The [backport history](security-backports.md) records the retirement of temporary rebuilds. Preserve the strict high/critical image scan, including unfixed matches, and verify the actual digest, SBOM, runtime and signature before promotion.
