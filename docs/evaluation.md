# Evaluation

`make benchmark` runs the deterministic four-episode context-switch benchmark and writes `benchmarks/context-switch-results.json`, `.csv`, `.md`, and `.html`. For isolated artifacts, use `python scripts/run_benchmark.py --output-dir /tmp/contextforge-benchmark --seed 7`. It also writes a seeded, disjoint smoke-scale corpus manifest with 12 train, 6 development, and 6 test examples. The benchmark compares `no_memory`, `raw_replay`, and `reconstructive_memory`, records success, partial reward, retrieval/acceptance/contradiction metrics, model-call/token counters, memory growth, duplicates, and pruning impact, and is a smoke artifact—not a research result. Embeddings use stable SHA-256 token buckets so repeated processes produce the same local results.

The API also supports `POST /api/v1/evaluations` for a persisted local evaluation run, `GET /api/v1/evaluations/{run_id}`, `POST /api/v1/evaluations/compare`, and JSON/CSV export at `/api/v1/evaluations/{run_id}/export`.

The coverage gate targets the core domain modules directly and is enforced at 85% in CI; optional integration adapters have their own focused contract tests.
