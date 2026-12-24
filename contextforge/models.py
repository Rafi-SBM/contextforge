from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


def now() -> datetime:
    return datetime.now(UTC)


class MemoryStatus(str, Enum):
    ACTIVE = "active"
    ARCHIVED = "archived"
    PRUNED = "pruned"


class Recommendation(str, Enum):
    ACCEPT = "accept"
    ADAPT = "adapt"
    REJECT = "reject"


class MemoryRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(default_factory=lambda: str(uuid4()))
    tenant_id: str
    agent_id: str
    namespace: str = "default"
    task_type: str
    source_observation: str = Field(min_length=1, max_length=8000)
    source_context: dict[str, Any] = Field(default_factory=dict)
    source_action: str = Field(min_length=1, max_length=2000)
    source_outcome: str = Field(min_length=1, max_length=4000)
    generalized_experience: str = Field(min_length=1, max_length=4000)
    concise_lessons: list[str] = Field(default_factory=list, max_length=20)
    tags: list[str] = Field(default_factory=list, max_length=30)
    provenance: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=now)
    last_access_at: datetime | None = None
    access_count: int = 0
    accepted_count: int = 0
    rejected_count: int = 0
    success_count: int = 0
    failure_count: int = 0
    utility_score: float = Field(default=0.5, ge=0, le=1)
    confidence: float = Field(default=0.7, ge=0, le=1)
    version: int = 1
    status: MemoryStatus = MemoryStatus.ACTIVE


class RetrievalRequest(BaseModel):
    tenant_id: str
    agent_id: str
    namespace: str = "default"
    current_observation: str = Field(min_length=1, max_length=8000)
    current_task: str = Field(min_length=1, max_length=2000)
    generated_query: str | None = None
    filters: dict[str, str] = Field(default_factory=dict)
    requested_result_count: int = Field(default=5, ge=1, le=50)
    semantic_weight: float = Field(default=0.45, ge=0, le=1)
    contextual_weight: float = Field(default=0.25, ge=0, le=1)
    utility_weight: float = Field(default=0.2, ge=0, le=1)
    recency_weight: float = Field(default=0.1, ge=0, le=1)


class RetrievedMemory(BaseModel):
    memory: MemoryRecord
    semantic_score: float = Field(ge=0, le=1)
    contextual_score: float = Field(ge=0, le=1)
    utility_score: float = Field(ge=0, le=1)
    recency_score: float = Field(ge=0, le=1)
    diversity_contribution: float = Field(ge=0, le=1)
    final_score: float = Field(ge=0, le=1)


class MemoryCritique(BaseModel):
    memory_id: str
    relevance: float = Field(ge=0, le=1)
    context_similarity: float = Field(ge=0, le=1)
    important_similarities: list[str] = Field(default_factory=list)
    important_differences: list[str] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    unsafe_assumptions: list[str] = Field(default_factory=list)
    negative_transfer_risks: list[str] = Field(default_factory=list)
    reusable_principles: list[str] = Field(default_factory=list)
    recommendation: Recommendation
    confidence: float = Field(ge=0, le=1)
    audit_rationale: str = Field(min_length=1, max_length=1000)


class ReconstructedGuidance(BaseModel):
    current_task_guidance: str
    useful_principles: list[str] = Field(default_factory=list)
    current_constraints: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    forbidden_assumptions: list[str] = Field(default_factory=list)
    uncertainty: str
    source_memory_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)


class AgentAction(BaseModel):
    action_type: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    expected_result: str
    memory_sources_used: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    rationale: str = Field(min_length=1, max_length=1000)


class EpisodeTrace(BaseModel):
    run_id: str = Field(default_factory=lambda: str(uuid4()))
    tenant_id: str
    agent_id: str
    task: str
    observation: str
    retrieval_query: str | None = None
    retrieved_memories: list[RetrievedMemory] = Field(default_factory=list)
    critiques: list[MemoryCritique] = Field(default_factory=list)
    guidance: ReconstructedGuidance | None = None
    action: AgentAction | None = None
    outcome: str | None = None
    success: bool | None = None
    memory_updates: list[str] = Field(default_factory=list)
    events: list[str] = Field(default_factory=list)
    started_at: datetime = Field(default_factory=now)
    completed_at: datetime | None = None


class AgentRecord(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    tenant_id: str
    name: str = Field(min_length=1, max_length=128)
    description: str = Field(default="", max_length=1000)
    environment: str = "context-switch"
    created_at: datetime = Field(default_factory=now)
