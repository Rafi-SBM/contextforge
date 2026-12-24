from __future__ import annotations

import json
import os
import time
from dataclasses import asdict
from io import StringIO
from typing import Any, Literal, cast
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from contextforge import __version__
from contextforge.engine import ReconstructiveEngine
from contextforge.environments import ContextSwitchEnvironment
from contextforge.evaluation import EvaluationMode, run_mode
from contextforge.jobs import EpisodeJob, RedisJobQueue
from contextforge.models import (
    AgentRecord,
    EpisodeTrace,
    MemoryCritique,
    MemoryRecord,
    ReconstructedGuidance,
    RetrievalRequest,
)
from contextforge.observability import configure_logging, metrics, request_id
from contextforge.persistence import SqlAlchemyMemoryStore
from contextforge.privacy import redact_memory
from contextforge.providers import build_embedding_provider_from_env, build_llm_provider_from_env
from contextforge.security import AuthenticationError, OIDCAuthenticator, OIDCSettings
from contextforge.tracing import configure_tracing, traced_span


class EpisodeRequest(BaseModel):
    tenant_id: str = Field(min_length=1, max_length=128)
    agent_id: str = Field(min_length=1, max_length=128)
    task: str = Field(min_length=1, max_length=2000)
    room: str = "amber"
    provider: Literal["deterministic", "openai", "vllm", "ollama"] = "deterministic"
    model: str = Field(default="local-model", min_length=1, max_length=256)
    retrieval_top_k: int = Field(default=5, ge=1, le=20)
    write_back: bool = True
    semantic_weight: float = Field(default=0.45, ge=0, le=1)
    contextual_weight: float = Field(default=0.25, ge=0, le=1)
    utility_weight: float = Field(default=0.2, ge=0, le=1)
    recency_weight: float = Field(default=0.1, ge=0, le=1)


class ErrorResponse(BaseModel):
    detail: str
    request_id: str | None = None


class AgentPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=1000)
    environment: str | None = Field(default=None, min_length=1, max_length=128)


class MemoryPatch(BaseModel):
    namespace: str | None = Field(default=None, min_length=1, max_length=128)
    tags: list[str] | None = Field(default=None, max_length=30)
    utility_score: float | None = Field(default=None, ge=0, le=1)
    confidence: float | None = Field(default=None, ge=0, le=1)


class DeduplicateRequest(BaseModel):
    tenant_id: str = Field(min_length=1, max_length=128)
    agent_id: str = Field(min_length=1, max_length=128)
    namespace: str = "default"


app = FastAPI(
    title="ContextForge API",
    version=__version__,
    openapi_url="/api/v1/openapi.json",
    responses={code: {"model": ErrorResponse} for code in (400, 401, 403, 404, 409, 422, 429, 500)},
)


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": str(exc.detail), "request_id": getattr(request.state, "request_id", request.headers.get("x-request-id"))},
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"detail": json.dumps(exc.errors(), default=str), "request_id": getattr(request.state, "request_id", request.headers.get("x-request-id"))},
    )
cors_origins = [origin.strip() for origin in os.getenv("CONTEXTFORGE_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if origin.strip()]
allowed_hosts = [host.strip() for host in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",") if host.strip()]
# Trust the platform-assigned host automatically when deployed on Vercel so the
# TrustedHost/CORS guards do not reject the serverless deployment out of the box.
_vercel_url = os.getenv("VERCEL_URL")
if _vercel_url:
    allowed_hosts.append(_vercel_url)
    cors_origins.append(f"https://{_vercel_url}")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["*"],
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Any) -> Any:
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > 1_000_000:
            return PlainTextResponse("request body too large", status_code=413)
        started = time.perf_counter()
        request_id_value = request.headers.get("x-request-id", request_id())
        request.state.request_id = request_id_value
        with traced_span("http.request", {"http.method": request.method, "http.route": request.url.path}):
            response = await call_next(request)
        response.headers["x-request-id"] = request_id_value
        metrics.increment("http_requests_total")
        metrics.observe_latency(time.perf_counter() - started)
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self.requests: dict[str, list[float]] = {}
        self.redis_client: Any | None = None

    def _shared_count(self, client: str) -> int | None:
        redis_url = os.getenv("REDIS_URL")
        if not redis_url:
            return None
        import redis

        try:
            if self.redis_client is None:
                self.redis_client = redis.Redis.from_url(redis_url, decode_responses=True)
            bucket = int(time.time() // 60)
            key = f"contextforge:ratelimit:{client}:{bucket}"
            count = int(self.redis_client.incr(key))
            if count == 1:
                self.redis_client.expire(key, 61)
            return count
        except (OSError, TimeoutError, redis.RedisError):
            return None

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        configured = int(os.getenv("RATE_LIMIT_PER_MINUTE", "0"))
        if configured <= 0:
            return cast(Response, await call_next(request))
        now = time.monotonic()
        client = request.client.host if request.client else "unknown"
        shared_count = self._shared_count(client)
        if shared_count is not None:
            if shared_count > configured:
                return PlainTextResponse("rate limit exceeded", status_code=429, headers={"retry-after": "60"})
            return cast(Response, await call_next(request))
        recent = [timestamp for timestamp in self.requests.get(client, []) if now - timestamp < 60]
        if len(recent) >= configured:
            return PlainTextResponse("rate limit exceeded", status_code=429, headers={"retry-after": "60"})
        recent.append(now)
        self.requests[client] = recent
        return cast(Response, await call_next(request))


class ApiKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Any) -> Any:
        configured_key = os.getenv("CONTEXTFORGE_API_KEY")
        protected = request.url.path.startswith("/api/v1/")
        supplied = request.headers.get("authorization", "")
        if protected:
            try:
                oidc_settings = OIDCSettings.from_env()
            except AuthenticationError:
                return PlainTextResponse("OIDC configuration invalid", status_code=503)
            if oidc_settings is not None:
                try:
                    identity = OIDCAuthenticator(oidc_settings).authenticate(supplied)
                    request.state.identity = identity
                    requested_tenant = request.query_params.get("tenant_id")
                    if requested_tenant is None and request.method in {"POST", "PATCH", "PUT"}:
                        content_type = request.headers.get("content-type", "")
                        if content_type.startswith("application/json"):
                            try:
                                payload = json.loads((await request.body()).decode("utf-8"))
                            except (UnicodeDecodeError, json.JSONDecodeError):
                                payload = None
                            if isinstance(payload, dict) and isinstance(payload.get("tenant_id"), str):
                                requested_tenant = payload["tenant_id"]
                    if requested_tenant is not None:
                        identity_tenant = identity.get(oidc_settings.tenant_claim)
                        if not isinstance(identity_tenant, str) or identity_tenant != requested_tenant:
                            return PlainTextResponse("tenant authorization failed", status_code=403)
                except AuthenticationError:
                    return PlainTextResponse("authentication required", status_code=401)
            elif configured_key and supplied != f"Bearer {configured_key}":
                return PlainTextResponse("authentication required", status_code=401)
        return await call_next(request)


configure_logging()
configure_tracing()
app.add_middleware(RequestContextMiddleware)
app.add_middleware(ApiKeyMiddleware)
app.add_middleware(RateLimitMiddleware)


def build_engine() -> ReconstructiveEngine:
    database_url = os.getenv("DATABASE_URL")
    provider = build_llm_provider_from_env()
    embedding_provider = build_embedding_provider_from_env()
    if not database_url:
        return ReconstructiveEngine(provider=provider, embedding_provider=embedding_provider)
    store = SqlAlchemyMemoryStore(database_url, embedding_provider=embedding_provider)
    store.create_schema()
    return ReconstructiveEngine(store, provider=provider, embedding_provider=embedding_provider)


engine = build_engine()
traces: dict[str, EpisodeTrace] = {}
agents: dict[str, AgentRecord] = {}
evaluation_runs: dict[str, dict[str, Any]] = {}
redis_queue: RedisJobQueue | None = RedisJobQueue(os.environ["REDIS_URL"]) if os.getenv("REDIS_URL") else None


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.get("/ready")
def ready() -> dict[str, Any]:
    return {
        "ready": True,
        "providers": {
            "embedding": type(engine.retriever.embeddings).__name__,
            "llm": getattr(engine.provider, "name", type(engine.provider).__name__),
        },
    }


@app.get("/build-info")
def build_info() -> dict[str, str]:
    return {"name": "ContextForge", "version": __version__, "memory_store": type(engine.store).__name__}


@app.get("/metrics", response_class=PlainTextResponse)
def metrics_endpoint() -> str:
    return metrics.prometheus()


@app.post("/api/v1/agents", response_model=AgentRecord, status_code=201)
def create_agent(agent: AgentRecord) -> AgentRecord:
    agents[agent.id] = agent
    return agent


@app.get("/api/v1/agents", response_model=list[AgentRecord])
def list_agents(tenant_id: str = Query(min_length=1)) -> list[AgentRecord]:
    return [agent for agent in agents.values() if agent.tenant_id == tenant_id]


@app.get("/api/v1/agents/{agent_id}", response_model=AgentRecord)
def get_agent(agent_id: str, tenant_id: str) -> AgentRecord:
    agent = agents.get(agent_id)
    if agent is None or agent.tenant_id != tenant_id:
        raise HTTPException(status_code=404, detail="agent not found")
    return agent


@app.patch("/api/v1/agents/{agent_id}", response_model=AgentRecord)
def update_agent(agent_id: str, tenant_id: str, patch: AgentPatch) -> AgentRecord:
    agent = agents.get(agent_id)
    if agent is None or agent.tenant_id != tenant_id:
        raise HTTPException(status_code=404, detail="agent not found")
    for field, value in patch.model_dump(exclude_unset=True).items():
        setattr(agent, field, value)
    return agent


@app.post("/api/v1/agents/{agent_id}/episodes", response_model=EpisodeTrace, status_code=201)
def run_episode(agent_id: str, request: EpisodeRequest) -> EpisodeTrace:
    if agent_id != request.agent_id:
        raise HTTPException(status_code=400, detail="agent path and body do not match")
    try:
        provider_env = dict(os.environ)
        provider_env.update({"CONTEXTFORGE_PROVIDER": request.provider, "CONTEXTFORGE_MODEL": request.model})
        active_engine = ReconstructiveEngine(
            engine.store,
            provider=build_llm_provider_from_env(provider_env),
            embedding_provider=engine.retriever.embeddings,
        )
        trace = active_engine.run(
            tenant_id=request.tenant_id,
            agent_id=agent_id,
            task=request.task,
            environment=ContextSwitchEnvironment(request.room),
            requested_result_count=request.retrieval_top_k,
            write_back=request.write_back,
            retrieval_weights=(request.semantic_weight, request.contextual_weight, request.utility_weight, request.recency_weight),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    traces[trace.run_id] = trace
    return trace


class AcceptedJob(BaseModel):
    run_id: str
    status: str = "queued"


@app.post("/api/v1/agents/{agent_id}/episodes/async", response_model=AcceptedJob, status_code=202)
def enqueue_episode(agent_id: str, request: EpisodeRequest) -> AcceptedJob:
    if agent_id != request.agent_id:
        raise HTTPException(status_code=400, detail="agent path and body do not match")
    if redis_queue is None:
        raise HTTPException(status_code=503, detail="REDIS_URL is not configured")
    from uuid import uuid4

    job = EpisodeJob(
        run_id=str(uuid4()),
        tenant_id=request.tenant_id,
        agent_id=agent_id,
        task=request.task,
        room=request.room,
        provider=request.provider,
        model=request.model,
    )
    redis_queue.enqueue(job)
    return AcceptedJob(run_id=job.run_id)


@app.get("/api/v1/runs/{run_id}", response_model=EpisodeTrace)
def get_run(run_id: str) -> EpisodeTrace:
    trace = traces.get(run_id)
    if trace is None and redis_queue is not None:
        trace = redis_queue.get_trace(run_id)
    if trace is None:
        raise HTTPException(status_code=404, detail="run not found")
    return trace


@app.get("/api/v1/memories", response_model=list[MemoryRecord])
def list_memories(
    tenant_id: str = Query(min_length=1),
    agent_id: str = Query(min_length=1),
    namespace: str = "default",
    offset: int = Query(default=0, ge=0, le=1_000_000),
    limit: int = Query(default=100, ge=1, le=500),
    min_utility: float | None = Query(default=None, ge=0, le=1),
) -> list[MemoryRecord]:
    records = engine.store.list_memories(tenant_id, agent_id, namespace)
    if min_utility is not None:
        records = [record for record in records if record.utility_score >= min_utility]
    return records[offset : offset + limit]


@app.post("/api/v1/memories", response_model=MemoryRecord, status_code=201)
def create_memory(record: MemoryRecord) -> MemoryRecord:
    return engine.store.add(redact_memory(record))


class ContextRequest(BaseModel):
    tenant_id: str = Field(min_length=1, max_length=128)
    agent_id: str = Field(min_length=1, max_length=128)
    current_observation: str = Field(min_length=1, max_length=8000)
    current_task: str = Field(min_length=1, max_length=2000)


class MergeRequest(BaseModel):
    tenant_id: str = Field(min_length=1, max_length=128)
    memory_ids: list[str] = Field(min_length=2, max_length=20)


class PruneRequest(BaseModel):
    tenant_id: str = Field(min_length=1, max_length=128)
    threshold: float = Field(default=0.25, ge=0, le=1)
    dry_run: bool = True


def default_evaluation_modes() -> list[EvaluationMode]:
    return ["no_memory", "raw_replay", "reconstructive_memory"]


class EvaluationRunRequest(BaseModel):
    seed: int = Field(default=7, ge=0, le=100000)
    modes: list[EvaluationMode] = Field(
        default_factory=default_evaluation_modes, min_length=1, max_length=3
    )


class EvaluationCompareRequest(BaseModel):
    run_ids: list[str] = Field(min_length=1, max_length=20)


@app.post("/api/v1/memories/critique", response_model=list[MemoryCritique])
def critique_memories(request: ContextRequest) -> list[MemoryCritique]:
    retrieval = engine.retriever.retrieve(
        RetrievalRequest(
            tenant_id=request.tenant_id,
            agent_id=request.agent_id,
            current_observation=request.current_observation,
            current_task=request.current_task,
        )
    )
    return [engine.provider.critique(item.memory, request.current_observation) for item in retrieval]


@app.post("/api/v1/memories/reconstruct", response_model=ReconstructedGuidance)
def reconstruct_guidance(request: ContextRequest) -> ReconstructedGuidance:
    critiques = critique_memories(request)
    return engine.provider.reconstruct(request.current_observation, critiques)


@app.get("/api/v1/memories/search", response_model=list[dict[str, object]])
def search_memories(
    tenant_id: str = Query(min_length=1),
    agent_id: str = Query(min_length=1),
    query: str = Query(min_length=1, max_length=8000),
    top_k: int = Query(default=5, ge=1, le=50),
) -> list[dict[str, object]]:
    request = RetrievalRequest(
        tenant_id=tenant_id,
        agent_id=agent_id,
        current_observation=query,
        current_task=query,
        requested_result_count=top_k,
    )
    return [item.model_dump(mode="json") for item in engine.retriever.retrieve(request)]


@app.get("/api/v1/memories/{memory_id}", response_model=MemoryRecord)
def get_memory(memory_id: str, tenant_id: str) -> MemoryRecord:
    record = engine.store.get(memory_id, tenant_id)
    if record is None:
        raise HTTPException(status_code=404, detail="memory not found")
    return record


@app.patch("/api/v1/memories/{memory_id}", response_model=MemoryRecord)
def update_memory(memory_id: str, tenant_id: str, patch: MemoryPatch) -> MemoryRecord:
    record = engine.store.get(memory_id, tenant_id)
    if record is None:
        raise HTTPException(status_code=404, detail="memory not found")
    for field, value in patch.model_dump(exclude_unset=True).items():
        setattr(record, field, value)
    engine.store.update(record)
    return record


@app.delete("/api/v1/memories/{memory_id}", status_code=204)
def delete_memory(memory_id: str, tenant_id: str) -> None:
    if engine.store.get(memory_id, tenant_id) is None:
        raise HTTPException(status_code=404, detail="memory not found")
    engine.store.delete(memory_id, tenant_id)


@app.post("/api/v1/memories/merge", response_model=MemoryRecord)
def merge_memories(request: MergeRequest) -> MemoryRecord:
    records: list[MemoryRecord] = []
    for memory_id in request.memory_ids:
        record = engine.store.get(memory_id, request.tenant_id)
        if record is None:
            raise HTTPException(status_code=404, detail="one or more memories not found")
        records.append(record)
    primary = records[0]
    primary.concise_lessons = list(dict.fromkeys(lesson for record in records for lesson in record.concise_lessons))[:20]
    primary.generalized_experience = " ".join(dict.fromkeys(record.generalized_experience for record in records))[:4000]
    primary.version += 1
    engine.store.update(primary)
    for record in records[1:]:
        engine.store.delete(record.id, request.tenant_id)
    return primary


@app.post("/api/v1/memories/deduplicate")
def deduplicate_memories(request: DeduplicateRequest) -> dict[str, int]:
    records = engine.store.list_memories(request.tenant_id, request.agent_id, request.namespace)
    groups: dict[tuple[str, str], list[MemoryRecord]] = {}
    for record in records:
        groups.setdefault((record.generalized_experience, json.dumps(record.source_context, sort_keys=True)), []).append(record)
    merged = 0
    for duplicate_group in groups.values():
        if len(duplicate_group) < 2:
            continue
        merge_memories(MergeRequest(tenant_id=request.tenant_id, memory_ids=[r.id for r in duplicate_group]))
        merged += len(duplicate_group) - 1
    return {"groups": sum(len(group) > 1 for group in groups.values()), "merged": merged}


@app.post("/api/v1/memories/prune")
def prune_memories(request: PruneRequest) -> dict[str, object]:
    prune = getattr(engine.store, "prune", None)
    if prune is None:
        raise HTTPException(status_code=501, detail="configured memory store does not support pruning")
    ids = prune(request.tenant_id, request.threshold, request.dry_run)
    return {"dry_run": request.dry_run, "candidate_ids": ids, "count": len(ids)}


@app.post("/api/v1/memories/{memory_id}/archive", response_model=MemoryRecord)
def archive_memory(memory_id: str, tenant_id: str) -> MemoryRecord:
    record = engine.store.get(memory_id, tenant_id)
    if record is None:
        raise HTTPException(status_code=404, detail="memory not found")
    engine.store.delete(memory_id, tenant_id)
    return engine.store.get(memory_id, tenant_id) or record


@app.get("/api/v1/memories/{memory_id}/utility")
def memory_utility_history(memory_id: str, tenant_id: str) -> dict[str, object]:
    record = engine.store.get(memory_id, tenant_id)
    if record is None:
        raise HTTPException(status_code=404, detail="memory not found")
    return {
        "memory_id": memory_id,
        "utility_score": record.utility_score,
        "access_count": record.access_count,
        "accepted_count": record.accepted_count,
        "rejected_count": record.rejected_count,
        "success_count": record.success_count,
        "failure_count": record.failure_count,
    }


@app.get("/api/v1/evaluations/context-switch")
def context_switch_evaluation(seed: int = Query(default=7, ge=0, le=100000)) -> list[dict[str, object]]:
    return [run_mode(mode, seed).__dict__ for mode in ("no_memory", "raw_replay", "reconstructive_memory")]


@app.post("/api/v1/evaluations", status_code=202)
def create_evaluation(request: EvaluationRunRequest) -> dict[str, Any]:
    run_id = str(uuid4())
    results = [asdict(run_mode(mode, request.seed)) for mode in request.modes]
    record: dict[str, Any] = {
        "run_id": run_id,
        "status": "completed",
        "seed": request.seed,
        "modes": request.modes,
        "results": results,
    }
    evaluation_runs[run_id] = record
    return record


@app.get("/api/v1/evaluations")
def list_evaluations(limit: int = Query(default=50, ge=1, le=200), offset: int = Query(default=0, ge=0)) -> list[dict[str, Any]]:
    return list(evaluation_runs.values())[offset : offset + limit]


@app.post("/api/v1/evaluations/compare")
def compare_evaluations(request: EvaluationCompareRequest) -> dict[str, Any]:
    selected = [evaluation_runs[run_id] for run_id in request.run_ids if run_id in evaluation_runs]
    if len(selected) != len(request.run_ids):
        raise HTTPException(status_code=404, detail="one or more evaluation runs not found")
    return {"runs": selected, "comparison": [{"run_id": run["run_id"], "results": run["results"]} for run in selected]}


@app.get("/api/v1/evaluations/{run_id}/export")
def export_evaluation(run_id: str, format: Literal["json", "csv"] = "json") -> Response:
    record = evaluation_runs.get(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="evaluation run not found")
    if format == "json":
        return JSONResponse(record, headers={"content-disposition": f'attachment; filename="{run_id}.json"'})
    output = StringIO()
    rows = record["results"]
    if rows:
        import csv

        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"content-disposition": f'attachment; filename="{run_id}.csv"'},
    )


@app.get("/api/v1/evaluations/{run_id}")
def get_evaluation(run_id: str) -> dict[str, Any]:
    record = evaluation_runs.get(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="evaluation run not found")
    return record


@app.get("/api/v1/agents/{agent_id}/runs", response_model=list[EpisodeTrace])
def agent_runs(agent_id: str, tenant_id: str = Query(min_length=1)) -> list[EpisodeTrace]:
    return [trace for trace in traces.values() if trace.agent_id == agent_id and trace.tenant_id == tenant_id]


@app.get("/api/v1/runs/{run_id}/events")
def stream_run_events(run_id: str) -> StreamingResponse:
    trace = traces.get(run_id)
    if trace is None:
        raise HTTPException(status_code=404, detail="run not found")

    def events() -> Any:
        for event in trace.events:
            yield f"data: {json.dumps({'run_id': run_id, 'event': event})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")
