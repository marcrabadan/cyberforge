# Security and isolation

**Status:** Approved (2026-12-02). **ADR:** [0011](adr/0011-tenant-isolation-and-config-redaction.md). **Builds on:** `docs/threat-model.md`, `docs/audit/SECURITY_ASSESSMENT.md`.

## 1. What changes the threat model

Ingesting **device configurations** turns CyberForge into a store of the customer's most sensitive infrastructure data. Configurations contain credential hashes, SNMP communities, pre-shared keys, TACACS/RADIUS secrets, internal addressing and policy. A breach would be a reconnaissance gift to an attacker. Security requirements therefore rise from "application-enforced tenancy" to defense in depth.

## 2. Assets and trust boundaries

| Asset | Sensitivity | Stored in |
|---|---|---|
| Device configs (redacted) | High | Blob store, encrypted per workspace |
| Redaction vault (original secret → token mapping) | **Not stored by default** | – (opt-in only, see §4) |
| Model entities (topology, addressing, flows) | High | PostgreSQL (RLS) |
| Analysis results (paths, witnesses) | High | PostgreSQL / blobs |
| Synthetic telemetry | Medium (reveals topology) | PostgreSQL |
| Audit log | Integrity-critical | PostgreSQL append-only plus external export |

Boundaries: browser ↔ API (OIDC); API ↔ PostgreSQL (runtime role, RLS); worker ↔ Batfish (internal network only); worker ↔ blob store; emulation runner (separate host, Phase 7); egress to advisory feeds, webhooks and optional AI (allow-listed).

## 3. Tenant isolation

1. **Database-enforced.** Every tenant-owned table has `tenant_id NOT NULL` and a PostgreSQL row-level security policy `USING (tenant_id = current_setting('cyberforge.tenant')::uuid)`. The API and workers set the tenant per transaction from the authenticated principal or job record. The runtime role is not table owner and has no `BYPASSRLS` (fixes audit A23).
2. **Separate roles:** `cyberforge_migrator` (DDL), `cyberforge_runtime` (DML on tenant tables, INSERT-only on audit), `cyberforge_worker` (as runtime, plus job tables). Background jobs carry the tenant ID and set it before any query.
3. **Workspace ACLs** (existing project ACL semantics) stay in the application layer on top of RLS.
4. **Batfish** has no authentication or tenancy. Controls: it is reachable only from workers (NetworkPolicy/firewall); snapshot names are random per run; snapshots are deleted after the run unless cached by revision hash; and for strict tenants, a dedicated Batfish instance per tenant (deployment option). Batfish never sees unredacted secrets.
5. **Blob store:** object keys prefixed by tenant/workspace; envelope encryption with per-workspace data keys wrapped by a deployment KMS key (file-based KEK for air-gapped installs).
6. **Tests (Track O, mandatory):** a cross-tenant matrix covering every API route plus every job type, run with two tenants and the role set {admin, editor, viewer, project-restricted, deprovisioned}. Positive and negative assertions are stored as release evidence.

## 4. Configuration redaction

Redaction runs **before** persistence, in the ingest worker, on every config file:

- Profile-specific patterns (shipped per vendor profile, tested with fixtures) replace secrets (passwords, hashes, keys, communities, PSKs, certificates' private parts) with stable tokens `<<redacted:kind:sha256-prefix>>`. The token keeps equality: two identical secrets map to the same token, which allows "same PSK on both ends" checks without the secret.
- A generic high-entropy detector flags remaining suspicious strings. The import is held for review if any are found.
- A redaction report is attached to the import change set.
- **Batfish compatibility:** tokens are syntactically valid in the secret positions for each supported vendor (verified by reference cases). A config whose redaction breaks parsing fails the coverage gate rather than being stored raw.
- Storing original secrets is **not supported** in the target scope.

## 5. Application security (retained and extended)

Retained from 1.0.0-rc.1 (audit-verified): OIDC/JWKS validation, PKCE browser SSO, SCIM, rate limits, request size and deadline guard, CSP and security headers, consent-gated advisory egress, redirect-free outbound HTTP, signed webhooks.

Extended:
- Audit events gain request ID, entity IDs and change-set ID, plus redacted before/after digests. The runtime role is INSERT-only, with periodic external export.
- Parsers for untrusted input (configs, YAML, CSV, SBOM, NDJSON) run in the worker with per-file size, time and memory limits. The existing YAML alias/depth guards in `iac.documents` are retained.
- Removed attack surface: email/MIME parsing, behavior triage and AI mentor are removed ([FEATURE_DECISIONS](../product/FEATURE_DECISIONS.md)).
- Supply chain: pinned Batfish image digest, SBOM for all images, signature verification at deploy, and retiring the custom OS backports when vendor packages pass gates (audit A25).

## 6. Execution environment isolation

| Tier | Executes | Isolation |
|---|---|---|
| API / workers | Only CyberForge code and the parsers | Non-root, read-only rootfs, no Kubernetes API token, egress allow-list |
| Batfish | Batfish JVM over redacted configs | Internal-only network, no egress, resource limits |
| Emulation (Phase 7) | Customer-supplied NOS images | **Separate host or cluster** from the platform; no route to platform networks or the internet; per-lab namespaces and bridges; hard TTL (default 2 h); images pulled only from an operator-approved registry; labs destroyed and verified gone (resource count back to baseline) |
| Real execution (Phase 7, optional) | Customer VM images for kernel/app canaries | MicroVMs or VMs (Firecracker/QEMU-KVM) on the emulation host; same network rules |

**Never executed anywhere:** malware, exploits, user-supplied scripts in the API or workers, and commands against customer production systems.

## 7. Synthetic security content

Synthetic telemetry (Phase 6) is schema-valid OCSF with realistic fields, so it is clearly marked: every event carries `metadata.product.name = "CyberForge Simulation"`, `metadata.labels = ["simulated", "run:<id>"]`, and documentation-range or workspace-model IP addresses. The export path requires an explicit confirmation naming the target SIEM index, to prevent synthetic data contaminating production detection pipelines.

## 8. Optional AI providers

Off by default (D-06, approved). If enabled: tenant-level opt-in, an approved-provider allow-list, and prompts built from redacted model data only. Self-hosted providers are preferred.

## 9. Security acceptance gates

Defined in [ACCEPTANCE_CRITERIA §4](../testing/ACCEPTANCE_CRITERIA.md) (Track O): RLS matrix, redaction fixtures per vendor profile, Batfish network isolation test, emulation isolation probe (Phase 7), audit reconstruction test, and dependency/image scanning.
