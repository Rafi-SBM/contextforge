# Security

Please report suspected vulnerabilities privately to the project maintainers rather than opening a public issue. Do not include secrets or personal data in reports.

The core treats observations and memories as untrusted evidence, applies bounded Pydantic schemas, isolates tenant lookups, and records concise rationales. The API supports either a local bearer key or optional OIDC/JWKS validation using `OIDC_ISSUER`, `OIDC_AUDIENCE`, `OIDC_JWKS_URL`, `OIDC_ALGORITHMS`, and `OIDC_TENANT_CLAIM`. With OIDC enabled, tenant-bearing query/body requests are bound to the verified tenant claim. Production deployments must still configure secret management, network egress controls, database roles, and an audited identity policy.

The API supports an optional `CONTEXTFORGE_API_KEY` bearer key and `ALLOWED_HOSTS` configuration for local-to-deployment hardening. Do not use the empty-key development default on an exposed deployment.
