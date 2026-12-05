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
3. Workspace ACLs remain in the application layer on top of RLS, and are now enforced on every stage, not only the API (§3.1).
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
| Backups | Deleted workspace data persisting | Crypto-shredding of workspace DEKs and redaction keys; backup retention bounded (TARGET_ARCHITECTURE §6.5). *Revised in Project Phase 3.1 (SEC-02): no irreversible-deletion claim while a backup can restore the wrapped keys; see §4.3.* | AC-O.12, AC-O.15 |

*Project Phase 3.1 note.* This table reviewed **tenant** boundaries. The Project Phase 3 review
(SEC-01) showed that restricted sibling workspaces inside one tenant were not isolated on the queue,
worker, cache, blob and export paths. §3.1 adds the workspace boundary; storage and caches are now
workspace-scoped (TARGET_ARCHITECTURE §6.1, §6.3).

### 3.1 Workspace-scoped authorization (Project Phase 3.1: SEC-01)

A tenant claim never authorizes a workspace action. Every stage checks `(principal, workspace,
action)` against the grant **in force at that moment**:

| Stage | Rule |
|---|---|
| API | Request authorized against the workspace grant. Every referenced ID is resolved within that workspace; a foreign ID returns not-found (no existence disclosure). |
| Queue | A job row binds `(tenant, workspace, actor, purpose, authorization epoch)`, set by the API from the authenticated principal and immutable. Conflicting reuse of a job ID is refused atomically. An authorized identical retry preserves its current state. |
| Worker claim | Re-checks the actor's grant. If revoked, the job ends `REVOKED` and nothing executes. The worker sets both `cyberforge.tenant` and `cyberforge.workspace` before any query; RLS filters on both. |
| Engine and cache | Inputs are resolved inside the job's workspace only. Caches are keyed by workspace (TARGET_ARCHITECTURE §6.3); there is no cross-workspace reuse in Project Phase 4. |
| Database and blob storage | Rows and blobs carry `workspace_id`; blob keys are `tenant/workspace/hash`; per-workspace DEKs. |
| Publication | Re-checks the grant inside the fenced publication transaction (TARGET_ARCHITECTURE §6.2). If revoked during execution, nothing becomes visible and the run is sealed `CANCELLED (authorization-revoked)`. Every input must belong to the job’s workspace. An existing output must independently match both the job and workspace. Identical authorized replay emits one logical effect. An ownership conflict leaves state unchanged. |
| Artifacts, reports, downloads | Authorized at access time, not at creation. |
| Export links | Bound to `(principal, workspace, artifact)`, ≤ 15 min, single use, and re-checked on use; a link created before a revocation fails after it. |

Fixture: `tests/fixtures/phase3_1/authorization_matrix.json` (31 operations across two restricted
sibling workspaces and a second tenant, with revocation before claim, during execution and before
download).


## 4. Configuration redaction (keyed tokens)

**Why it changed.** The first draft's `sha256-prefix` tokens allowed offline dictionary attacks against low-entropy secrets (Codex review). The design now uses workspace-scoped HMAC with separately protected keys.

**Pipeline** (ingest worker, before any persistence):
1. Vendor-profile secret patterns locate secret values: passwords, Cisco type 7 (reversible), type 5/8/9 hashes, Junos `$9$`, SNMP communities and v3 keys, PSKs, TACACS/RADIUS keys, private keys, API tokens. Hashes are redacted too, because they are crackable offline.
2. The secret is the exact byte string after vendor de-quoting. **It is not normalized** (no trimming, case folding or Unicode normalization; *corrected in Project Phase 3.1*, the Project Phase 2 text trimmed it).
3. Token in the canonical `cf-redact-v1` format (§4.1). The vendor profile renders the token into a syntactically valid form for that position, so Batfish parsing is unaffected (verified by reference cases).
4. A generic high-entropy detector flags residual secrets. An import with findings is held for review.
5. A redaction report (counts per kind, never values) is attached to the import change set.

### 4.1 Canonical token format `cf-redact-v1` (Project Phase 3.1: SEC-04)

The Project Phase 2 text sliced 26 characters from the base32 encoding of the **full** 32-byte
digest. That leaves a final character with no canonical constraint and disagreed with ADR-0011
("truncated to 128 bits"), so two correct implementations could produce different tokens. The
normative format is:

```
token     = "<<redacted:" version ":" kind ":k" epoch ":" tag ">>"
version   = "v1"
kind      = 1*32( %x61-7A / DIGIT / "-" )          ; lower-case ASCII, e.g. psk, snmp-community
epoch     = "0" / ( %x31-39 *9DIGIT )              ; decimal, no leading zero, <= 4294967295
tag       = 26( %x41-5A / %x32-37 )                ; RFC 4648 base32 alphabet, upper case
mac_input = "cf-redact-v1" %x00 kind %x00 secret   ; secret = exact bytes, never normalized
key       = K_redact[workspace, epoch]             ; 32 bytes
tag       = base32( HMAC-SHA256(key, mac_input)[0:16] ) without the six "=" padding characters
```

- The tag is exactly 128 bits. The 26th character carries 3 data bits and 2 zero bits, so it must be
  one of `A E I M Q U Y 4`; any other final character is non-canonical and rejected.
- Parsers reject unknown versions, padding, lower-case tags, upper-case kinds, leading zeros and
  non-canonical tags. A new format is a new version (`v2`); `v1` tokens are never re-interpreted.
- Two tokens compare `EQUAL` or `DIFFERENT` only if version, kind and epoch match and both parse;
  otherwise the comparison is `INCOMPARABLE`, which a check reports as `UNKNOWN`.
- Deterministic test vectors computed outside Python with OpenSSL and coreutils are in
  `tests/fixtures/phase3_1/redaction_vectors.json`. Vector V1 equals the value the Project Phase 3
  reviewer computed independently. Two independent implementations
  (`diagnostics/phase3_1/redaction.py`) match every vector.
- Tokens produced by the Project Phase 2 pipeline description (unversioned, full-digest slice) are
  not valid `v1` tokens. No such tokens exist in any stored data: the pipeline is not implemented.

### 4.2 Key custody

| Property | Rule |
|---|---|
| Generation | 256-bit CSPRNG per workspace per epoch |
| At rest | Only wrapped by the **redaction KEK**, stored in `workspace_keys`. The redaction KEK is distinct from the data KEK. |
| KEK location | Enterprise: KMS/HSM (unwrap via KMS API, audited). Air-gapped: file-based KEK on a separate volume mounted **only** into ingest-worker pods (decision D-12). |
| In use | Unwrapped in ingest-worker memory for the duration of a redaction job, then zeroized as far as the runtime allows. Never logged, never returned by any API, never sent to Batfish or the lab runner. |
| Rotation | New epoch on schedule or on demand. Old tokens keep their epoch. Secret-equality checks across epochs are `UNKNOWN` (original secrets are not retained). |
| Deletion | Workspace deletion destroys its wrapped keys in the live system. What that does and does not guarantee is stated in §4.3. |
| Audit | Every KEK unwrap is audited (workspace, epoch, job ID). The unwrap rate is a platform metric with an alert on anomalies. |

**Properties obtained:** equality within a workspace and epoch (e.g. "same PSK on both tunnel ends", "default community still in use on N devices"); no cross-workspace linkability; redacted configs and database dumps without the KEK give no dictionary oracle.

**Residual risk:** compromise of the ingest worker while it holds a key, or of both the wrapped key and the redaction KEK, enables dictionary attacks for that workspace and epoch. Mitigations are listed in ADR-0011.

**Not supported:** storing original secrets.

### 4.3 Deletion guarantees (Project Phase 3.1: SEC-02)

The Project Phase 2 claim that crypto-shredding makes "residual copies in backups unreadable" is
withdrawn. Wrapped keys are stored in `workspace_keys` in the same PostgreSQL database that is
backed up; restoring a backup taken before the deletion restores the wrapped keys, and the KEK still
unwraps them. The product therefore states only what it can prove:

| Deletion state | Meaning | When reported |
|---|---|---|
| `DELETED_FROM_LIVE_SYSTEM` | Rows, blobs, caches, snapshots, lab artifacts and wrapped keys removed from the live system; completion recorded. | After the deletion job; always reported with `backup_expiry = latest backup time + retention`. |
| `PURGED_FROM_BACKUPS` | Every backup that contained the workspace has expired under the retention policy. | After `backup_expiry`. |
| `CRYPTOGRAPHICALLY_ERASED` | Irreversible: no surviving copy of the workspace keys can be unwrapped. | **Only** if key custody is outside the database backups (per-workspace KEK versions in a KMS/HSM, destroyed on deletion), so a restored database holds wrapped keys that no KEK can unwrap. Not available in the air-gapped file-KEK profile. |

Restore procedure: a restore applies the **deletion ledger** (workspace ID, deletion time; kept
outside the database backup, with the audit anchor of §5.1) before the API starts, and re-runs any
deletion recorded after the backup time. A restore that cannot read the ledger does not start the
API. Historical artifacts already exported to the customer (reports, downloads) are outside the
product's control and are stated as such. Project Phase 4 makes no deletion claim beyond
`DELETED_FROM_LIVE_SYSTEM`; it uses synthetic data only.

## 5. Application security

Retained (audit-verified): OIDC/JWKS, PKCE browser SSO, SCIM, rate limits, request size and deadline guard, CSP and security headers, consent-gated advisory egress, redirect-free outbound HTTP, signed webhooks.
Extended: audit with request, entity, change-set and revision IDs; INSERT-only audit and revisions for the runtime role; a **per-tenant hash chain** over audit events (each event stores the digest of its predecessor), verified by a scheduled job and on export, so edits by a privileged DB user inside the chain are detectable (F-14; truncation and restore are covered by §5.1); separate permissions `change:approve` and `change:accept-risk`; parser limits for configs, YAML, CSV, SBOM, zone files and NDJSON (existing YAML alias and depth guards retained). **Untrusted-input resource limits (F-15):** upload bundles are bounded in compressed size, uncompressed size, file count and per-file size, with the compression ratio checked (zip-bomb protection); archives may not contain links, absolute paths or `..`; each Batfish snapshot init and question runs under per-job time and memory limits, so a pathological config yields `NOT_EVALUATED (engine-failure)` without affecting other tenants; per-workspace concurrency limits apply to all engine jobs.
Removed attack surface: email/MIME parsing, behaviour triage, AI mentor.

### 5.1 Audit checkpoints and trust anchor (Project Phase 3.1: SEC-03)

A hash chain alone cannot show that a suffix was removed: restoring a consistent earlier backup, or
a privileged user truncating the tail, leaves a valid shorter chain. The corrected design:

- A **checkpoint** `{tenant, seq, head digest, time}` is produced at least every 15 minutes and on
  every approval and risk acceptance, and MAC'd with an **anchor key** that neither the runtime role,
  the database owner nor the backup operator can use (KMS key with sign-only grant for the
  checkpoint job; in the air-gapped profile, a key on a separate volume mounted only into the
  checkpoint job).
- Checkpoints are written **outside** the database and its backups: an append-only object store
  with retention lock (Enterprise) or a write-once export directory (single node), and optionally
  to the customer's SIEM.
- Verification of an export or a restored database compares the chain with the latest checkpoint:
  `VERIFIED`, `TRUNCATED` (the chain ends before the checkpoint), `FORKED` (the digest at the
  checkpoint's sequence differs), `INVALID_CHECKPOINT` (MAC fails) or `UNANCHORED` (no checkpoint
  available; integrity only relative to the export's own head, and reported as such).
- Residual: events after the latest checkpoint can still be lost undetected; the window is the
  checkpoint interval.
- Reference model: `diagnostics/phase3_1/audit.py`; test `AuditCheckpointTest`.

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
