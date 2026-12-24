from __future__ import annotations

from .interfaces import EmbeddingProvider, MemoryStore
from .models import RetrievalRequest, RetrievedMemory
from .providers import cosine


class HybridRetriever:
    def __init__(self, store: MemoryStore, embeddings: EmbeddingProvider) -> None:
        self.store, self.embeddings = store, embeddings

    def retrieve(self, request: RetrievalRequest) -> list[RetrievedMemory]:
        query = request.generated_query or f"{request.current_task} {request.current_observation}"
        query_tokens = set(query.lower().split())
        query_vector = self.embeddings.embed(query)
        candidates: list[RetrievedMemory] = []
        for memory in self.store.list_memories(request.tenant_id, request.agent_id, request.namespace):
            text = f"{memory.source_observation} {memory.generalized_experience}"
            tokens = set(text.lower().split())
            lexical = len(query_tokens & tokens) / max(1, len(query_tokens | tokens))
            semantic = cosine(query_vector, self.embeddings.embed(text))
            contextual = lexical
            recency = 1.0
            weights = (
                request.semantic_weight,
                request.contextual_weight,
                request.utility_weight,
                request.recency_weight,
            )
            total_weight = sum(weights) or 1.0
            final = (
                weights[0] * semantic
                + weights[1] * contextual
                + weights[2] * memory.utility_score
                + weights[3] * recency
            ) / total_weight
            candidates.append(
                RetrievedMemory(
                    memory=memory,
                    semantic_score=semantic,
                    contextual_score=contextual,
                    utility_score=memory.utility_score,
                    recency_score=recency,
                    diversity_contribution=1.0,
                    final_score=final,
                )
            )
        candidates.sort(key=lambda item: item.final_score, reverse=True)
        return candidates[: request.requested_result_count]
