# Security and isolation

**Status:** Proposed. Revised in the corrective review: keyed (HMAC) redaction tokens, key custody, lab-tier isolation. **ADR:** [0011](adr/0011-tenant-isolation-and-config-redaction.md), [0007](adr/0007-emulation-and-isolated-execution-tier.md). **Builds on:** `docs/threat-model.md`, `docs/audit/SECURITY_ASSESSMENT.md`.

## 1. What changes the threat model

Ingesting device configurations makes CyberForge a store of highly sensitive infrastructure data: credential hashes, SNMP communities, PSKs, AAA secrets, addressing and policy. The opt-in lab tier (Increment 8) additionally executes customer-supplied software images. Security requirements rise accordingly.

## 2. Assets and trust boundaries

| Asset | Sensitivity | Stored in |
|---|---|---|
| Redacted device configs | High | Blob store, per-workspace envelope encryption |
| **Redaction keys** `K_redact[ws, epoch]` | **Critical** (they allow dictionary attacks on tokens) | Only wrapped by the redaction KEK; plaintext only in ingest-worker memory |
| Data-encryption keys (DEKs) | High | Wrapped by the data KEK (separate from the redaction KEK) |
| Model, results, synthetic telemetry | High / Medium | PostgreSQL (RLS) |
| Audit log | Integrity-critical | Append-only, plus external export |
| Customer lab images (Increment 8) | Customer-licensed, possibly sensitive | Operator-approved registry reachable only from the lab host |

Boundaries: browser ↔ API (OIDC); API/worker ↔ PostgreSQL (roles, RLS); ingest worker ↔ KMS/KEK; worker ↔ Batfish (internal only); worker ↔ lab runner (mTLS, Increment 2 CI / Increment 8 customer tier); egress to advisory feeds, webhooks and optional AI (allow-listed).

## 3. Tenant isolation

1. PostgreSQL RLS on every tenant table (`tenant_id = current_setting('cyberforge.tenant')`). The runtime role is not table owner and has no `BYPASSRLS`. Jobs carry the tenant ID and set it per transaction.
2. Roles: `cyberforge_migrator` (DDL), `cyberforge_runtime` (DML; INSERT-only on `audit_events` and `revisions`), `cyberforge_worker` (runtime + jobs). **Only the ingest queue's worker process** has KMS/KEK access for redaction-key unwrap.
3. Workspace ACLs remain in the application layer on top of RLS.
4. Batfish: worker-only network access, random snapshot names, deletion after use unless cached by `manifest_id`, optional per-tenant instance. It never receives unredacted secrets or keys.
5. Blobs: tenant/workspace key prefixes; per-workspace DEKs wrapped by the data KEK.
6. Cross-tenant test matrix (AC-O.1) is a release gate.
7. **Shared-resource leakage review (Project Phase 2 finalization).** Every shared component was checked for a cross-tenant channel:

| Shared component | Leakage channel | Control | Verification |
|---|---|---|---|
| Content-addressed storage | Global dedup → existence oracle; shared rows break RLS (F-01) | Tenant-scoped keys `(tenant_id, hash)`; no cross-tenant conflict path (TARGET_ARCHITECTURE §6.1) | AC-1.31 |
| Engine caches | Cross-tenant reuse; stale reuse after profile/assumption change (F-02) | Tenant-scoped, complete input digest (§6.3) | AC-1.32 |
| Batfish | Snapshots visible to any client of the service; snapshot reuse across tenants (F-03) | Worker-only network; random per-tenant snapshot names; no cross-tenant reuse; deletion after run or cache eviction; optional per-tenant instance | AC-2.8, AC-2.22 |
| Job queue / workers | A job processed under the wrong tenant; a payload referencing another tenant's objects (F-11) | `jobs.tenant_id` immutable (set by the API from the authenticated principal); the worker sets `cyberforge.tenant` from the job row before any query; all referenced IDs are resolved under RLS (another tenant's ID resolves to "not found"); maintenance jobs iterate tenants, setting each in turn. No runtime role has `BYPASSRLS`. | AC-O.11 |
| Logs and traces | Config fragments, tokens or model data in logs (F-12) | Structured logs carry IDs only (existing `httpguard` omits payloads); engine adapters log question names and timings, never answers or config text; Batfish container logs are not shipped off-host by default | AC-2.23 |
| Reports and exports | Report links shared outside the tenant (F-12) | Reports are tenant-scoped resources behind normal authorization; downloadable exports use short-lived (≤ 15 min), single-tenant signed URLs; webhooks carry IDs and verdicts, not topology | AC-2.23 |
| Metrics | Tenant-identifying label values | Metrics labels contain no tenant names or model identifiers (route templates and engine names only) | AC-2.23 |
| Backups | Deleted workspace data persisting | Crypto-shredding of workspace DEKs and redaction keys; backup retention bounded (TARGET_ARCHITECTURE §6.5) | AC-O.12 |


## 4. Configuration redaction (keyed tokens)

**Why it changed.** The first draft's `sha256-prefix` tokens allowed offline dictionary attacks against low-entropy secrets (Codex review). The design now uses workspace-scoped HMAC with separately protected keys.

**Pipeline** (ingest worker, before any persistence):
1. Vendor-profile secret patterns locate secret values: passwords, Cisco type 7 (reversible), type 5/8/9 hashes, Junos `$9$`, SNMP communities and v3 keys, PSKs, TACACS/RADIUS keys, private keys, API tokens. Hashes are redacted too, because they are crackable offline.
2. Each secret is normalized per kind (e.g. trimmed; case preserved).
3. Token:
   `<<redacted:{kind}:k{epoch}:{base32(HMAC-SHA256(K_redact[ws,epoch], "cf-redact-v1" ‖ 0x00 ‖ kind ‖ 0x00 ‖ secret))[0:26]}>>`
   That is 128 bits of tag. The vendor profile renders the token into a syntactically valid form for that position, so Batfish parsing is unaffected (verified by reference cases).
4. A generic high-entropy detector flags residual secrets. An import with findings is held for review.
5. A redaction report (counts per kind, never values) is attached to the import change set.

**Key custody.**

| Property | Rule |
|---|---|
| Generation | 256-bit CSPRNG per workspace per epoch |
| At rest | Only wrapped by the **redaction KEK**, stored in `workspace_keys`. The redaction KEK is distinct from the data KEK. |
| KEK location | Enterprise: KMS/HSM (unwrap via KMS API, audited). Air-gapped: file-based KEK on a separate volume mounted **only** into ingest-worker pods (decision D-12). |
| In use | Unwrapped in ingest-worker memory for the duration of a redaction job, then zeroized as far as the runtime allows. Never logged, never returned by any API, never sent to Batfish or the lab runner. |
| Rotation | New epoch on schedule or on demand. Old tokens keep their epoch. Secret-equality checks across epochs are `UNKNOWN` (original secrets are not retained). |
| Deletion | Workspace deletion destroys its wrapped keys (crypto-shredding of token linkability). |
| Audit | Every KEK unwrap is audited (workspace, epoch, job ID). The unwrap rate is a platform metric with an alert on anomalies. |

**Properties obtained:** equality within a workspace and epoch (e.g. "same PSK on both tunnel ends", "default community still in use on N devices"); no cross-workspace linkability; redacted configs and database dumps without the KEK give no dictionary oracle.

**Residual risk:** compromise of the ingest worker while it holds a key, or of both the wrapped key and the redaction KEK, enables dictionary attacks for that workspace and epoch. Mitigations are listed in ADR-0011.

**Not supported:** storing original secrets.

## 5. Application security

Retained (audit-verified): OIDC/JWKS, PKCE browser SSO, SCIM, rate limits, request size and deadline guard, CSP and security headers, consent-gated advisory egress, redirect-free outbound HTTP, signed webhooks.
Extended: audit with request, entity, change-set and revision IDs; INSERT-only audit and revisions for the runtime role; a **per-tenant hash chain** over audit events (each event stores the digest of its predecessor), verified by a scheduled job and on export, so deletion or edits by a privileged DB user are detectable (F-14); separate permissions `change:approve` and `change:accept-risk`; parser limits for configs, YAML, CSV, SBOM, zone files and NDJSON (existing YAML alias and depth guards retained). **Untrusted-input resource limits (F-15):** upload bundles are bounded in compressed size, uncompressed size, file count and per-file size, with the compression ratio checked (zip-bomb protection); archives may not contain links, absolute paths or `..`; each Batfish snapshot init and question runs under per-job time and memory limits, so a pathological config yields `NOT_EVALUATED (engine-failure)` without affecting other tenants; per-workspace concurrency limits apply to all engine jobs.
Removed attack surface: email/MIME parsing, behaviour triage, AI mentor.

## 6. Execution isolation

| Tier | Executes | Isolation |
|---|---|---|
| API / workers | CyberForge code and parsers | Non-root, read-only rootfs, no Kubernetes token, egress allow-list |
| Batfish | Batfish over redacted configs | Internal network only, no egress, resource limits |
| CI calibration harness (Increment 2) | FRR, Linux bridges, mstpd, BIND/Kea in namespaces with **fixture data only** | CI runners; no customer data |
| Lab tier (Increment 8, opt-in) | Customer NOS images, FRR, Linux services, microVMs with customer images and test suites | **Dedicated host or cluster**, separate from the platform; no route to platform, customer or internet networks; per-lab namespaces and bridges; microVMs for kernel-level isolation where customer images run; hard TTL (default 2 h); images only from an operator-approved registry; redacted configs only; verified teardown (resource counts back to baseline) |

**Never executed anywhere:** malware or exploits, user scripts in the API or workers, commands against customer production systems.

## 7. Synthetic security content

Synthetic OCSF events carry `metadata.product.name = "CyberForge Simulation"`, `labels: ["simulated", "run:<id>"]`, and model or documentation-range addresses. SIEM export requires explicit confirmation naming the target index, and is audited. Generated traffic for IDS rule execution (Increment 8) stays inside the lab tier.

## 8. Optional AI providers

Off by default (D-06). If enabled: tenant opt-in, an approved provider allow-list, redacted model data only, and never in validation or simulation paths.

## 9. Security acceptance gates

[ACCEPTANCE_CRITERIA](../testing/ACCEPTANCE_CRITERIA.md): AC-2.7 and AC-2.11 – AC-2.15 (redaction and keys), AC-2.8 (Batfish isolation), AC-8.3 (lab isolation), and Track O AC-O.1 – AC-O.7.
