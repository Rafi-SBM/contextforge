# Deployment

The current API can be run locally with:

```bash
.venv/bin/uvicorn apps.api.main:app --reload
```

For the local production-shaped stack use `docker compose up --build`. It includes PostgreSQL with pgvector, Redis, the non-root API image, the non-root worker image, the non-root Next.js image, health checks, and persistent database volume. Set chat and, independently, embedding provider credentials in `.env`; the deterministic providers remain the safe fallback. A dedicated migration command is `make migrate`.

Synchronous episodes use `POST /api/v1/agents/{agent_id}/episodes`. For hosted execution, use `POST /api/v1/agents/{agent_id}/episodes/async`; the API enqueues a Redis job and returns a run ID, while the worker executes it and stores the trace for `GET /api/v1/runs/{run_id}`. Configure `REDIS_URL` for both services.

Provider configuration is shared by API and worker through `CONTEXTFORGE_PROVIDER`, `CONTEXTFORGE_BASE_URL`, `CONTEXTFORGE_MODEL`, `CONTEXTFORGE_API_KEY`, `CONTEXTFORGE_PROVIDER_TIMEOUT`, and `CONTEXTFORGE_PROVIDER_RETRIES`. Compose resource limits and graceful stop windows are included as local safety defaults; tune them for production.

Set `CONTEXTFORGE_CORS_ORIGINS` to a comma-separated list of trusted frontend origins in hosted environments. The local defaults are limited to localhost dashboard URLs.

For OIDC authentication, set `OIDC_ISSUER`, `OIDC_AUDIENCE`, and `OIDC_JWKS_URL` together; optionally restrict `OIDC_ALGORITHMS` and set `OIDC_TENANT_CLAIM` (default `tenant_id`). The API then rejects missing or invalid bearer tokens on versioned routes and rejects tenant-bearing requests whose tenant does not match the verified claim. Keep the static `CONTEXTFORGE_API_KEY` path for local development only.

Milvus is an optional vector-store adapter: install `.[milvus]`, set `MILVUS_URI`, `MILVUS_TOKEN`, `MILVUS_COLLECTION`, and `MILVUS_DIMENSION`, then construct `MilvusMemoryStoreAdapter.from_env()`. Every production search requires tenant, agent, and namespace filters; PostgreSQL/pgvector remains the default production store.

For a single Linux server, run the Compose stack behind a TLS reverse proxy and restrict the published database/Redis ports. For Kubernetes or a managed container platform, deploy API, worker, and web as separate workloads, use managed PostgreSQL/pgvector and Redis, mount secrets through the platform secret store, and replace the process-local limiter with a shared gateway limiter.

The web image is a standalone Next.js build. Its browser-facing `NEXT_PUBLIC_API_URL` must be the public HTTPS URL of the API when deployed outside the local Compose network; do not leave it set to `localhost` in a hosted environment. The Compose web service includes a health check so a reverse proxy or platform can wait for the dashboard before routing traffic.
