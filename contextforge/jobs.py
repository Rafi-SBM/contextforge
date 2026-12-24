from __future__ import annotations

from pydantic import BaseModel, Field

from .models import EpisodeTrace


class EpisodeJob(BaseModel):
    run_id: str
    tenant_id: str = Field(min_length=1, max_length=128)
    agent_id: str = Field(min_length=1, max_length=128)
    task: str = Field(min_length=1, max_length=2000)
    room: str = "amber"
    provider: str = "deterministic"
    model: str = "local-model"


class RedisJobQueue:
    queue_key = "contextforge:jobs"
    trace_prefix = "contextforge:trace:"

    def __init__(self, url: str, trace_ttl_seconds: int = 86_400) -> None:
        import redis

        self.redis_module = redis
        self.client = redis.Redis.from_url(url, decode_responses=True)
        self.trace_ttl_seconds = trace_ttl_seconds

    def enqueue(self, job: EpisodeJob) -> None:
        self.client.rpush(self.queue_key, job.model_dump_json())

    def receive(self, timeout: int = 5) -> EpisodeJob | None:
        try:
            item = self.client.blpop(self.queue_key, timeout=timeout)
        except (TimeoutError, self.redis_module.exceptions.TimeoutError):
            return None
        if item is None:
            return None
        _, payload = item
        return EpisodeJob.model_validate_json(payload)

    def store_trace(self, trace: EpisodeTrace) -> None:
        self.client.setex(f"{self.trace_prefix}{trace.run_id}", self.trace_ttl_seconds, trace.model_dump_json())

    def get_trace(self, run_id: str) -> EpisodeTrace | None:
        payload = self.client.get(f"{self.trace_prefix}{run_id}")
        return EpisodeTrace.model_validate_json(payload) if payload else None
