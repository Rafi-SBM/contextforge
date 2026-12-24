# Database migrations

Run `alembic upgrade head` with `DATABASE_URL` or an overridden `sqlalchemy.url`. PostgreSQL deployments should enable `pgvector` and add a vector index in the deployment migration once the embedding dimension is chosen. The portable schema keeps the Phase 1 repository usable on SQLite for tests.
