from __future__ import annotations

import logging
import os

from contextforge.engine import ReconstructiveEngine
from contextforge.environments import ContextSwitchEnvironment
from contextforge.jobs import RedisJobQueue
from contextforge.persistence import SqlAlchemyMemoryStore
from contextforge.providers import build_embedding_provider_from_env, build_llm_provider_from_env


def main() -> None:
    logger = logging.getLogger("contextforge.worker")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    redis_url = os.getenv("REDIS_URL")
    if not redis_url:
        raise SystemExit("REDIS_URL is required for the worker")
    queue = RedisJobQueue(redis_url)
    provider = build_llm_provider_from_env()
    embedding_provider = build_embedding_provider_from_env()
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        store = SqlAlchemyMemoryStore(database_url, embedding_provider=embedding_provider)
        store.create_schema()
        engine = ReconstructiveEngine(store, provider=provider, embedding_provider=embedding_provider)
    else:
        engine = ReconstructiveEngine(provider=provider)
    logger.info("ContextForge worker listening on %s", queue.queue_key)
    while True:
        job = queue.receive()
        if job is None:
            continue
        try:
            provider_env = dict(os.environ)
            provider_env.update({"CONTEXTFORGE_PROVIDER": job.provider, "CONTEXTFORGE_MODEL": job.model})
            job_engine = ReconstructiveEngine(
                engine.store,
                provider=build_llm_provider_from_env(provider_env),
                embedding_provider=engine.retriever.embeddings,
            )
            trace = job_engine.run(
                tenant_id=job.tenant_id,
                agent_id=job.agent_id,
                task=job.task,
                environment=ContextSwitchEnvironment(job.room),
                run_id=job.run_id,
            )
            queue.store_trace(trace)
            logger.info("completed run_id=%s success=%s", trace.run_id, trace.success)
        except Exception:
            logger.exception("job failed run_id=%s", job.run_id)


if __name__ == "__main__":
    main()
