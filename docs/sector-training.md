# P4–P5: scenario authoring, collaboration and sector training

## Scenario Studio
Within Labs choose a fictional topic and sector, create a manual draft or request local Ollama drafting. Development can use CYBERFORGE_OLLAMA_MODEL plus loopback Ollama. Production generation is off by default and may be enabled only with the operator-configured HTTPS Ollama-compatible gateway: CYBERFORGE_AUTHORING_URL (exact /api/chat endpoint), CYBERFORGE_AUTHORING_MODEL and CYBERFORGE_AUTHORING_TOKEN. Helm exposes authoring.enabled, url, model and secret (existing Secret with key token). Configure egress and certificate trust; redirects and proxy environment variables are disabled. The user must explicitly consent to the configured gateway and enter fictional topics only. Only typed topic/sector and fixed instructions are sent. Output must match a strict bounded text-only JSON schema; unknown keys and malformed responses are rejected. The model cannot define actions, code, workloads, scoring, or external destinations. Human review is required before publication. Review every field; text is untrusted. Published templates are private to the author and can run against an existing project snapshot and asset. No automatic inventory export.

## Collaborative exercises
Check Collaborative exercise when starting. The owner is facilitator and can assign/remove members by exact authenticated subject (or development user ID). Members must already have project access and belong to the same tenant as the facilitator; assignment does not create an account or grant project access. Incorrect/unregistered subject IDs cannot authenticate. Roles: commander handles communication and sector approval, analyst preserves evidence, containment handles isolation and controls, recovery handles restoration, observer is read-only within the exercise. Facilitator can perform any action. Platform-level viewer permissions still prohibit writes. A facilitator can assign at most 12 additional participants. The UI can refresh the session list and active incident on demand; there is no websocket, chat or external invitation delivery. Concurrent decisions use the existing transactional project lock and revision checks. Attribution is recorded on the timeline. Completed team scores are excluded from individual competency reports. Do not equate exercise roles with real operational authority.

## Specialized labs
- Critical Grid: fictional electric utility monitoring and dispatch continuity.
- Iron Line: manufacturing quality and safety clearance.
- Broken Settlement: financial ledger integrity and reconciliation.
- False Authority: financial transaction approval review.
- Care Continuity: healthcare record integrity and continuity of care.
- Clear Water: utility monitoring and public safety clearance.

Each has a distinct dependency topology, evidence, business goals and an extra required sector authorization action. Authorization requires containment, evidence and verified recovery prerequisites. All effects are logical training outcomes; no physical process, actual patient data, real financial transactions, or live industrial system is accessed. No compliance or operational safety certification.

## Verification
Tests cover all six sector gates, premature restoration, malformed generated content, human review, snapshot requirements, member permissions, revocation, cross-tenant restrictions, stale revision, and exclusion of team results from individual scores. Real Ollama integration, concurrent browser experience, staging and production security gates remain to be verified.
