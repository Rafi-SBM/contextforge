# ContextForge delivery plan

## Phase 0 — reference and specification

- [x] Inspect MemHarness README, license, package metadata, memory modules, environment loop, and tests.
- [x] Record reference architecture and reuse boundaries in `docs/reference-analysis.md`.
- [x] Record major ContextForge decisions in `DECISIONS.md`.

## Phase 1 — verified core vertical slice

- [x] Typed domain entities and provider/store interfaces.
- [x] In-memory tenant-scoped memory store.
- [x] Deterministic embeddings and mock structured model provider.
- [x] Retrieval, critique, reconstruction, action, write-back, deduplication, utility, and pruning.
- [x] Deterministic context-switch environment and CLI demo.
- [x] Focused unit and end-to-end tests.

## Phase 2 — persistence and API

- [x] SQLAlchemy repository with SQLite test path and PostgreSQL/pgvector embedding column.
- [x] Alembic initial migration, FastAPI v1 routes, trace store, SSE events, metrics, and Redis worker boundary.
- [x] Persistence, API, tenant-boundary, operation, and Milvus contract tests.
- [x] Local bearer-key enforcement, host allow-list, bounded request body, and Redis worker boundary.
- [x] Optional OIDC/JWKS bearer validation with required claims and configuration tests.
- [x] Redis-backed hosted job execution with worker trace retrieval.

## Phase 3 — dashboard

- [x] Next.js operational dashboard with playground, trace, memory/evaluation panels, and settings navigation.
- [x] Typed TypeScript build and API integration.
- [x] Browser-level Playwright principal flow.
- [x] Automated critical accessibility checks with axe-core.

## Phase 4 — evaluation

- [x] No-memory, raw-replay, and reconstructive benchmark modes.
- [x] Reproducible JSON/CSV/Markdown artifacts and API metrics.
- [x] Seeded train/development/test benchmark corpus manifest (smoke-scale; larger research corpus remains future work).

## Phase 5 — hardening

- [x] Structured logs, request IDs, Prometheus-compatible metrics, bounded schemas, CORS/host middleware, CI, Compose, security checks, and deployment docs.
- [x] Live Compose health verification, API/web image builds, pgvector extension, and Postgres-backed episode smoke test.
- [x] OpenTelemetry exporter wiring, Redis-backed shared rate limiting, and optional OIDC tenant-claim binding.
- [x] Baseline secret/PII redaction hook with regression tests.

## Phase 6 — optional training

- [x] Trace-derived dataset schemas/builders and modular reward components.
- [x] GPU-backed SFT/LoRA and GRPO entry points with CUDA preflight (execution requires external GPU/model infrastructure).

## Phase 7 — final verification

- [x] Execute feasible local, integration, container, browser, benchmark, security, migration, and documentation checks; remaining external infrastructure limits are documented.

The project is not complete until unchecked items are either implemented and verified or explicitly identified as a genuine external blocker in the final report.
