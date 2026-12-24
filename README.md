# ContextForge

ContextForge is an open-source platform for context-aware reconstructive memory in autonomous LLM agents. It retrieves previous experiences as evidence, compares their original context with the current situation, accepts/adapts/rejects them, reconstructs concise guidance, acts, evaluates the outcome, and writes back a reusable experience.

The first vertical slice is runnable without a database, GPU, or paid model credentials:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
make test
make demo
```

The demo runs two semantically similar rooms with incompatible storage rules. The second episode retrieves the first experience, identifies the location mismatch, adapts the reusable procedure, and succeeds using the current room’s rule. The JSON output is an inspectable episode trace; no hidden chain-of-thought is stored.

To run the API and dashboard locally:

```bash
.venv/bin/pip install -e '.[dev,api]'
.venv/bin/uvicorn apps.api.main:app --reload
cd apps/web && npm install && npm run dev
```

Open [http://localhost:3000](http://localhost:3000). The API publishes OpenAPI at [http://localhost:8000/api/v1/openapi.json](http://localhost:8000/api/v1/openapi.json), Prometheus-compatible metrics at `/metrics`, and SSE trace events at `/api/v1/runs/{run_id}/events`. The dashboard includes a benchmark chart and configurable retrieval/write-back/pruning controls.

Run the second sandboxed tool-use environment with:

```bash
.venv/bin/python scripts/run_tool_demo.py
```

For a local OpenAI-compatible model, copy `.env.example`, set `CONTEXTFORGE_PROVIDER=vllm` (or `openai`/`ollama`), and configure the base URL, model, API key, and timeout. The API and worker read the same settings at startup.

![ContextForge reconstruction dashboard](artifacts/dashboard-trace.png)

## Architecture

```mermaid
flowchart LR
  O[Observation] --> R[Hybrid retrieval]
  R --> C[Structured critique]
  C --> X[Reconstruction]
  X --> A[Validated action]
  A --> E[Environment]
  E --> U[Utility update]
  U --> W[Deduplicated write-back]
```

The default mode uses an in-memory store and deterministic hashed embeddings. Set `DATABASE_URL` for PostgreSQL/pgvector, `REDIS_URL` for worker jobs, and `CONTEXTFORGE_PROVIDER=openai|vllm|ollama` with `CONTEXTFORGE_BASE_URL`, `CONTEXTFORGE_MODEL`, and `CONTEXTFORGE_API_KEY` for an OpenAI-compatible chat endpoint. Configure embeddings independently with `CONTEXTFORGE_EMBEDDING_PROVIDER`, `CONTEXTFORGE_EMBEDDING_BASE_URL`, and `CONTEXTFORGE_EMBEDDING_MODEL`. Deterministic providers remain the no-credential fallback.

## Repository status

Reference analysis, attribution, decisions, threat model, and phased acceptance criteria are documented. The current implementation intentionally makes no benchmark or research-reproduction claim. See `docs/reference-analysis.md` for the distinction from MemHarness.

## Development commands

`make install`, `make dev`, `make api`, `make web`, `make worker`, `make migrate`, `make seed`, `make test`, `make test-unit`, `make test-integration`, `make test-e2e`, `make lint`, `make typecheck`, `make format`, `make benchmark`, `make security`, `make docker-up`, and `make docker-down` are available. `make security` runs Python dependency checks and the web dependency audit.

## License

ContextForge is original software released under the Apache License 2.0. MemHarness is an independent Apache-2.0 research reference; see `THIRD_PARTY_NOTICES.md` and `docs/references.md`.
