# Identity and AI providers

## Identity: OAuth/OIDC via Keycloak identity brokering

CyberForge trusts only the configured application OIDC issuer, audience and RS256 access tokens with verified subject, cf_tenant, cf_role and token_use=access. Browser authorization code + S256 PKCE remains unchanged. Additional sign-in buttons send only an allowlisted kc_idp_hint to the same configured Keycloak authorization endpoint. This is broker integration, not direct acceptance of provider tokens. No cloud OAuth credentials reside in CyberForge or its browser.

Configure each upstream connection in the Keycloak realm under Identity Providers:
- Google: Google provider.
- Microsoft Entra ID: tenant-specific OIDC provider (avoid unrestricted multi-tenant access).
- GitHub and GitLab: corresponding social provider.
- Okta, Auth0 and other OIDC providers: generic OpenID Connect provider.
- Additional enterprise SAML providers: SAML broker connection if required.

Register the exact broker callback shown by Keycloak in each upstream app. Keep upstream client secrets in Keycloak. Set allowed organizations/tenants, verified account linking, explicit onboarding and MFA as appropriate. Do not assign roles or tenant from self-asserted email, domain, social profile or first-login attributes. Do not hardcode admin for all broker users. Map tenant and role from administrator-managed attributes/groups, include claims only in CyberForge access tokens. Use stable broker subject for project ACL/SCIM; account linking must be reviewed, not automatic by unverified email. Existing API token validation remains the trust boundary.

Enable browserSSO and set browserSSO.providers to alias/label entries (see examples/broker-providers.yaml). Aliases must match actual configured providers. The generic SSO button remains available. The list is an operator-controlled display list, not authorization. Real upstream login requires your provider accounts and credentials; only the broker selection and local token flow can be validated without them.

## AI provider configuration

Multiple provider/model entries are supported. Each entry has a unique ID, display label, model and explicit tenant allowlist. OpenAI and Anthropic require API keys and use fixed official API endpoints. Ollama and OpenAI-compatible servers (e.g. vLLM or LM Studio) use a configured HTTPS endpoint, authenticated gateway in production, and may use loopback HTTP in development. No redirects, proxies, tools, function calls, automatic context or silent provider fallback. Use private inference behind trusted TLS and network policies; deploy the model separately. Use compatible text/JSON-capable models and configure their actual model IDs rather than relying on hardcoded defaults.

Copy examples/ai-providers.json outside version control, fill only approved entries and protect the file. Do not commit credentials. For local configuration set CYBERFORGE_AI_PROVIDERS_JSON from the file in the server process environment. For Helm create a Kubernetes Secret with key providers.json, then set aiProviders.configSecret to that Secret name. Example (run in your approved namespace):

    kubectl -n cyberforge create secret generic cyberforge-ai-providers --from-file=providers.json=/secure/path/providers.json
    helm upgrade cyberforge helm/cyberforge -n cyberforge -f your-values.yaml --set aiProviders.configSecret=cyberforge-ai-providers

Open **Exercises → Write a scenario**. Choose an approved provider, enter a fictional topic and sector, give consent and select **Draft with AI**. Changing the provider clears consent. For manual authoring, select **Start blank draft**. The standalone mentor is a deprecated API. The [optional post-practice selector](roadmap/operaciones/P5-instructor.md#optional-post-practice-review) has separate consent and configuration. Do not send customer records, secrets, production inventory or identifiable evidence. Cloud API usage may incur charges and follows the provider's data terms. Private provider URLs and API keys are never returned by the catalog. Generated scenarios remain text-only, schema-validated and require human review before publishing. Four concurrent calls per API process, 45-second socket timeout and bounded output; provider-side budgets and ingress controls remain necessary.

When the provider list is empty, the legacy authoring gateway accepts `CYBERFORGE_AUTHORING_URL` (an approved HTTPS endpoint ending in `/api/chat`), `CYBERFORGE_AUTHORING_MODEL` and `CYBERFORGE_AUTHORING_TOKEN`. In Helm, set `authoring.enabled`, `authoring.url`, `authoring.model` and `authoring.secret` (an existing Secret with key `token`). Configure egress and certificate trust for the gateway. Development can also use loopback Ollama with `CYBERFORGE_OLLAMA_MODEL`. A configured provider list disables implicit legacy fallback. AI features are off by default.

API references: https://developers.openai.com/api/reference/chat-completions/overview/ ; https://platform.claude.com/docs/en/api/messages/create ; https://docs.ollama.com/api/chat ; https://www.keycloak.org/docs/latest/server_admin/
