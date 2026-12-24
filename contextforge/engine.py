from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from .interfaces import EmbeddingProvider, EnvironmentAdapter, LLMProvider, MemoryStore
from .memory import InMemoryStore, update_utility
from .models import EpisodeTrace, Recommendation, RetrievalRequest
from .privacy import redact_memory
from .providers import DeterministicEmbeddingProvider, DeterministicMockProvider
from .retrieval import HybridRetriever


class ReconstructiveEngine:
    def __init__(
        self,
        store: MemoryStore | None = None,
        provider: LLMProvider | None = None,
        embedding_provider: EmbeddingProvider | None = None,
    ) -> None:
        self.store = store or InMemoryStore()
        self.provider = provider or DeterministicMockProvider()
        self.retriever = HybridRetriever(self.store, embedding_provider or DeterministicEmbeddingProvider())

    def run(
        self,
        *,
        tenant_id: str,
        agent_id: str,
        task: str,
        environment: EnvironmentAdapter,
        run_id: str | None = None,
        requested_result_count: int = 5,
        write_back: bool = True,
        retrieval_weights: tuple[float, float, float, float] = (0.45, 0.25, 0.2, 0.1),
    ) -> EpisodeTrace:
        observation = environment.reset(task)
        trace = EpisodeTrace(
            run_id=run_id or str(uuid4()),
            tenant_id=tenant_id, agent_id=agent_id, task=task, observation=observation
        )
        request = RetrievalRequest(
            tenant_id=tenant_id,
            agent_id=agent_id,
            current_observation=observation,
            current_task=task,
            requested_result_count=requested_result_count,
            semantic_weight=retrieval_weights[0],
            contextual_weight=retrieval_weights[1],
            utility_weight=retrieval_weights[2],
            recency_weight=retrieval_weights[3],
        )
        trace.retrieval_query = request.generated_query or f"{task} {observation}"
        trace.events.append("observation")
        trace.retrieved_memories = self.retriever.retrieve(request)
        trace.events.append("retrieval")
        trace.critiques = [
            self.provider.critique(item.memory, observation) for item in trace.retrieved_memories
        ]
        trace.events.append("critique")
        trace.guidance = self.provider.reconstruct(observation, trace.critiques)
        trace.events.append("reconstruction")
        action = environment.build_action(trace.guidance)
        trace.action = action
        trace.events.append("action")
        _, outcome, _, success = environment.step(action)
        trace.outcome, trace.success = outcome, success
        trace.events.append("outcome")
        if write_back:
            for retrieved in trace.retrieved_memories:
                critique = next(c for c in trace.critiques if c.memory_id == retrieved.memory.id)
                update_utility(
                    retrieved.memory,
                    accepted=critique.recommendation != Recommendation.REJECT,
                    success=success,
                )
                self.store.update(retrieved.memory)
            new_record = self.provider.summarize(observation, action, outcome, success)
            new_record = redact_memory(new_record)
            new_record.tenant_id, new_record.agent_id = tenant_id, agent_id
            duplicate = next(
                (
                    r
                    for r in self.store.list_memories(tenant_id, agent_id, "default")
                    if r.generalized_experience == new_record.generalized_experience
                    and r.source_context == new_record.source_context
                ),
                None,
            )
            if duplicate is None:
                self.store.add(new_record)
                trace.memory_updates.append(new_record.id)
        trace.events.append("memory_write_back")
        trace.completed_at = datetime.now(UTC)
        return trace
