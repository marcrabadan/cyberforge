# CyberForge threat model — release candidate

Scope: browser, ingress, authenticated API, PostgreSQL, controller, scheduler, isolated fixed lab workloads, configured identity provider and optional AI/telemetry providers. Trust boundaries: browser/IdP, ingress/API, API/database, controller/Kubernetes control plane, lab namespace/network, operator-managed external providers. Lab users are untrusted; cluster administrators and approved configuration operators are trusted. Imported IaC/evidence and AI content are untrusted data.

| STRIDE class | Representative threat | Current mitigation | Remaining verification |
|---|---|---|---|
| Spoofing | Forged or replayed access tokens | RS256 issuer/audience/expiry validation, PKCE, refresh rotation support | Real customer IdP, revocation and JWT lifetime policy |
| Tampering | Stale or concurrent simulation edits | Transaction locks, revisions, snapshot digests | Concurrent production workload and restore drills |
| Repudiation | Unauthorized or disputed changes | Separate transactional audit table and actor attribution | External immutable audit retention and log integrity |
| Information disclosure | Cross-tenant records or cross-range packets | Tenant/project ACL, role checks, run-scoped NetworkPolicy | Independent penetration test, target CNI and ingress |
| Denial of service | Large bodies, token abuse, DB saturation | Body limit/deadline, authenticated rate limits, bounded pool and lab quotas | Anonymous ingress limits, representative load and capacity |
| Elevation of privilege | Lab workload obtains platform credentials | Restricted admission, no mounted service tokens, fixed images/commands, controller namespace RBAC | Admission policy and operator credential review |

Additional risks: supply-chain compromise, external model prompt injection, misconfigured identity claims, sensitive imported evidence, unsafe retention expectations, backup exposure, scheduler/controller failure and insufficient capacity. Controls include digest-pinned production images, planned signing/scan gates, schema-limited text, explicit consent, no real attack execution, backup/restore verification and bounded workload scope. No certification is claimed. Independent review must validate the assumptions and residual risk.

## Training data boundaries

Browser-only imports use local parsing and page memory. Redaction cannot guarantee anonymity. Never import sensitive material into the demo. Saved patch rehearsals contain project-derived asset IDs and advisory evidence in the project database and backups. Only the participant can access their attempt via the authenticated project API. A changed inventory revision or candidate invalidates further assessment. A rehearsal cannot edit real inventory or close an exposure finding.

An incident team shares action rationales, actor IDs and roles with all current participants. Removing a member revokes further access. Previously downloaded reports remain with their recipients. Keep inputs synthetic. Project write access and exercise roles are checked separately.

The [optional reflection selector](roadmap/operaciones/P5-instructor.md) is off by default. It requires per-request consent and an allowlisted provider. An enabled provider learns the selected competency and request metadata. Untrusted responses can select only predefined questions. No upstream text is displayed and no assessment write occurs. Review gateway logging, egress, access and retention before enabling it.
