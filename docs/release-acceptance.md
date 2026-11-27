# CyberForge 1.0 release acceptance

Status: 1.0.0-rc.1. Do not tag or publish 1.0.0 solely because a CI run passes.

## Automated gates
- All test, dependency-audit, protocol-lab and Kubernetes jobs successful on the exact candidate commit.
- Production migration from prior schema, transactional audit, pool behavior, backup/restore, regression identity checks.
- Browser workflows and disposable Keycloak PKCE/refresh/revocation.
- Concurrent range isolation, controller restart, restore and cleanup.
- Container SBOM and high/critical scan. No blanket vulnerability exceptions.
- Routine read latency smoke. This is not a production load benchmark.

## Independent acceptance required
Record environment, version/digest, test date, owner, evidence location and approval for each:
1. Actual IdP/TLS and ingress abuse protection; independent application and cluster security review, including tenant isolation.
2. Representative PostgreSQL HA, backup retention/PITR, recovery exercises, pool sizing and failure tests.
3. Target CNI isolation, controller failure/cleanup and capacity with realistic concurrent lab mix.
4. Production monitoring, alert routing, operational ownership, incident runbooks and measured performance.
5. UI accessibility and every scenario's instructional validity. Eight priority labs now have evidence-led alternative containment and scenario-specific debriefs; the remaining labs use the shared fixed decision model. Real customer workflows and privacy/retention review.
6. Confirm feature scope: current fixed two-tier range and separate protocol suite; no arbitrary infrastructure deployment. SCIM interoperability, external webhook receiver validation, full SIEM/ticketing integration and complete compliance mapping are not certified or implemented by this candidate unless explicitly added and tested.
7. Validate 100 concurrent users, 20 simultaneous labs, p95 <500 ms routine operations, and RPO/RTO targets on documented hardware before claiming those figures. Current modeled inventory remains bounded to 1000 assets in supported analysis, not 10,000.
8. Acceptance and residual-risk sign-off by the deployment owner and independent security reviewer.

## Publication
After acceptance, change version markers to 1.0.0, merge approved changes, rerun CI, and create the v1.0.0 tag on the approved main commit. Configure GitHub environment production-release with required reviewers and tag restrictions before dispatching Stable release publication on that tag; supply the approved acceptance record reference. The workflow re-scans the built image and signs/attests the pushed digest using GitHub OIDC. Verify the signature and SBOM before deploying. It does not create an approval record or enforce external acceptance by itself. Do not use a mutable tag for deployment.

No reproducible-bit-for-bit build claim: base tags and dependency ranges remain mutable. Lock dependencies and base image digests for a reproducibility guarantee. Do not publish until scan results and acceptance are satisfactory.

SCIM and signed webhook subsets are implemented, not general vendor-certified integrations. Webhook delivery is at-least-once; test the actual receiver and retry policy. Eight labs have authored evidence-led alternative decisions; all other labs need instructional review. The browser test uses a disposable real Keycloak TLS endpoint, not the production customer's provider. Any failing gate blocks promotion.

The release candidate is not the final tag. Required reviewers must be configured by a repository administrator. CI validates a constrained reference environment; independent security testing, target hardware, production IdP, operational procedures and final release acceptance cannot be performed from repository access alone.
