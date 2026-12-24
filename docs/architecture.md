# Architecture

The domain layer is provider-agnostic. `ReconstructiveEngine` coordinates typed models, an in-memory store, hybrid retrieval, structured critique, reconstruction, environment action, utility updates, and write-back. `apps/api/main.py` is a thin HTTP adapter over that engine; it does not contain domain rules.

The production-shaped adapter layer includes SQLAlchemy/PostgreSQL with pgvector, Redis jobs, independently configurable OpenAI-compatible chat and embedding providers, optional local vLLM/Ollama endpoints, and an optional Milvus adapter with collection creation, embeddings, payload reconstruction, and tenant-scoped filtering. The deterministic provider remains the default for tests and the local demonstration. Live Milvus capacity remains deployment-specific; OIDC tenant-claim binding is available when configured.
