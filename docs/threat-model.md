# Threat model

Memories, observations, and model outputs are untrusted data. The initial core enforces typed model boundaries, tenant/agent filtering, bounded text sizes, explicit accept/adapt/reject decisions, and a delimiter rule that prevents memory text from becoming system instructions. It stores concise rationales rather than hidden chain-of-thought.

The API validates bounded Pydantic inputs, uses tenant-scoped lookups, limits CORS to the local dashboard, adds request IDs and metrics, avoids unsafe deserialization, and keeps model output behind typed boundaries. It supports static local bearer keys or OIDC/JWKS signature, issuer, audience, and expiry validation, with optional binding of request tenants to a configured OIDC claim. Redis-backed rate limits, secret redaction, and OTLP tracing are available; SSRF policy for provider endpoints and a hosted audit-log sink remain deployment responsibilities before production exposure.
