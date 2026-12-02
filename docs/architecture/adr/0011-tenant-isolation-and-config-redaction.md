# ADR-0011: Database-enforced tenancy and keyed configuration redaction

**Status:** Proposed (revised in the corrective review) · **Date:** 2026-12-02

## Context
Tenancy is enforced only in application code (audit A23). F2 analysis requires device configurations, which contain secrets (SNMP communities, PSKs, AAA keys, password hashes) and sensitive topology.

The first draft redacted secrets to `<<redacted:kind:sha256-prefix>>`. The Codex review showed this permits **offline dictionary attacks**: anyone who can read a redacted config can hash candidate secrets (common SNMP communities, human-chosen PSKs) and compare prefixes. That recovers exactly the credentials redaction was meant to remove.

## Decision
1. **RLS** on every tenant table; separate migrator, runtime and worker roles; tenant set per transaction; a cross-tenant test matrix as a release gate.
2. **Keyed redaction tokens:**
   `token = "<<redacted:" kind ":k" epoch ":" base32(HMAC-SHA256(K_redact[workspace, epoch], "cf-redact-v1" ‖ 0x00 ‖ kind ‖ 0x00 ‖ normalize(kind, secret)))[0:26] ">>"` (128-bit tag). Each vendor profile renders it into a syntactically valid form for its secret position.
3. **Key custody:** `K_redact` is 256-bit random, per workspace and per epoch. It is stored only **wrapped by a dedicated redaction KEK** that is separate from the blob data-encryption KEK and never stored in PostgreSQL in plaintext. The KEK lives in a KMS/HSM, or for air-gapped installs in a file-based KEK on a separate volume mounted only into the ingest-worker role. The key is unwrapped only in ingest-worker memory for redaction jobs. It is never available to the API role, Batfish, the lab runner or blob readers, and never logged.
4. **Rotation** creates a new epoch. Existing tokens keep their epoch. Secret-equality checks across epochs return `UNKNOWN`, because original secrets are not stored and cannot be re-tokenized.
5. **Workspace deletion** destroys its redaction keys (crypto-shredding of token linkability).
6. Reversible or crackable stored forms are redacted too: Cisco type 7 (reversible), type 5/8/9 hashes, Junos `$9$`, and similar.
7. Original secrets are never stored. Per-workspace envelope encryption of blobs, with a KEK separate from the redaction KEK.
8. Batfish is reachable only from workers. A per-tenant Batfish instance is a deployment option.

## Alternatives
- *Plain hash prefix (first draft):* rejected (dictionary attack).
- *Random tokens without equality:* safe, but loses "same PSK on both tunnel ends" and "same community everywhere" checks.
- *Store secrets in a vault:* larger blast radius; unnecessary for the required checks.
- *A single global HMAC key:* enables cross-tenant correlation, and one key compromise exposes all tenants.

## Residual risk
An attacker who compromises the ingest worker *while it holds an unwrapped key*, or who obtains both the wrapped key and the redaction KEK, can mount dictionary attacks for that workspace and epoch. Mitigations: role isolation, KEK in KMS where available, short key residency in memory, and audit of KEK unwrap operations.

## Consequences
+ Redacted configs and database dumps alone do not allow dictionary recovery. + No cross-workspace linkability.
− Key-management operations (KMS integration, air-gapped KEK handling, rotation runbook). − Equality is only within a workspace and epoch.

## Verification
AC-2.7, AC-2.11 – AC-2.15, AC-O.1, AC-O.2.
