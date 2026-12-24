# API surface

The FastAPI application is available from `apps.api.main:app`. OpenAPI is served at `/api/v1/openapi.json`.

- Health: `/health`, `/ready`, `/build-info`, `/metrics`.
- Agents: create/list/get under `/api/v1/agents`; run episodes synchronously under `/api/v1/agents/{agent_id}/episodes` or asynchronously via the Redis worker under `/api/v1/agents/{agent_id}/episodes/async`.
- Runs: `/api/v1/runs/{run_id}`, `/api/v1/runs/{run_id}/events`, and agent history.
- Memories: create/list/get/search, critique, reconstruct, update metadata, merge, deduplicate, archive/delete, utility inspection, and prune.
- Evaluation: `/api/v1/evaluations/context-switch`; persisted runs via `POST /api/v1/evaluations`, comparison via `POST /api/v1/evaluations/compare`, and JSON/CSV export via `/api/v1/evaluations/{run_id}/export`.

Memory listing accepts `offset`, `limit`, and `min_utility` filters. FastAPI's interactive documentation is available at `/docs`.

The current default store is in-memory for local development. Set `DATABASE_URL` to use the SQLAlchemy/PostgreSQL repository; run `make migrate` before deployment.
