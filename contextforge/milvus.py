from __future__ import annotations

import os
from collections.abc import Iterable
from typing import Any

from .models import MemoryRecord, RetrievedMemory
from .providers import DeterministicEmbeddingProvider


class MilvusMemoryStoreAdapter:
    """Optional Milvus vector adapter with explicit tenant/agent filtering.

    The core package does not import pymilvus at module load time. Use ``from_env`` in a
    deployment with the ``milvus`` extra, or inject a compatible client in contract tests.
    """

    def __init__(
        self,
        client: object | None = None,
        collection_name: str | None = None,
        embedding_provider: Any | None = None,
        dimension: int = 64,
    ) -> None:
        self.client: Any = client
        self.collection_name = collection_name
        self.embedding_provider = embedding_provider or DeterministicEmbeddingProvider(dimension)
        self.dimension = dimension

    @classmethod
    def from_env(cls) -> MilvusMemoryStoreAdapter:
        uri = os.getenv("MILVUS_URI", "").strip()
        if not uri:
            raise RuntimeError("MILVUS_URI is required for the Milvus adapter")
        try:
            from pymilvus import MilvusClient  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError("install the milvus extra to use the Milvus adapter") from exc
        token = os.getenv("MILVUS_TOKEN", "").strip() or None
        client = MilvusClient(uri=uri, token=token)
        return cls(
            client=client,
            collection_name=os.getenv("MILVUS_COLLECTION", "contextforge_memories"),
            dimension=int(os.getenv("MILVUS_DIMENSION", "64")),
        )

    @staticmethod
    def tenant_filter(tenant_id: str, agent_id: str, namespace: str = "default") -> str:
        """Build a constrained Milvus expression from validated application identifiers."""
        values = (tenant_id, agent_id, namespace)
        if any('"' in value or "'" in value for value in values):
            raise ValueError("Milvus filter identifiers cannot contain quotes")
        return f'tenant_id == "{tenant_id}" and agent_id == "{agent_id}" and namespace == "{namespace}"'

    def ensure_collection(self) -> None:
        if self.client is None or self.collection_name is None:
            raise RuntimeError("Milvus adapter requires a configured client and collection")
        has_collection = getattr(self.client, "has_collection", None)
        create_collection = getattr(self.client, "create_collection", None)
        if has_collection is None or create_collection is None:
            raise TypeError("Milvus client must expose has_collection and create_collection")
        if has_collection(collection_name=self.collection_name):
            return
        from pymilvus import DataType

        schema = self.client.create_schema(auto_id=False, enable_dynamic_field=False)
        schema.add_field("id", DataType.VARCHAR, max_length=64, is_primary=True)
        schema.add_field("tenant_id", DataType.VARCHAR, max_length=128)
        schema.add_field("agent_id", DataType.VARCHAR, max_length=128)
        schema.add_field("namespace", DataType.VARCHAR, max_length=128)
        schema.add_field("embedding", DataType.FLOAT_VECTOR, dim=self.dimension)
        schema.add_field("payload", DataType.JSON)
        index_params = self.client.prepare_index_params()
        index_params.add_index("embedding", index_type="AUTOINDEX", metric_type="COSINE")
        create_collection(collection_name=self.collection_name, schema=schema, index_params=index_params)

    def add(self, records: Iterable[MemoryRecord]) -> None:
        if self.client is None:
            raise RuntimeError("Milvus adapter requires a configured pymilvus client")
        rows = list(records)
        payload = [
            {
                "id": record.id,
                "tenant_id": record.tenant_id,
                "agent_id": record.agent_id,
                "namespace": record.namespace,
                "embedding": self.embedding_provider.embed(
                    f"{record.source_observation} {record.generalized_experience}"
                ),
                "payload": record.model_dump(mode="json"),
            }
            for record in rows
        ]
        insert = getattr(self.client, "insert", None)
        if insert is None:
            raise TypeError("Milvus client must expose insert")
        if self.collection_name is None:
            insert([record.model_dump(mode="json") for record in rows])
            return
        self.ensure_collection()
        insert(collection_name=self.collection_name, data=payload)

    def search(
        self,
        query: list[float],
        limit: int = 5,
        *,
        tenant_id: str | None = None,
        agent_id: str | None = None,
        namespace: str = "default",
    ) -> list[RetrievedMemory]:
        if self.client is None:
            raise RuntimeError("Milvus adapter requires a configured pymilvus client")
        search = getattr(self.client, "search", None)
        if search is None:
            raise TypeError("Milvus client must expose search")
        if self.collection_name is None:
            result = search(query, limit=limit)
            if not isinstance(result, list):
                raise TypeError("Milvus client search must return a list")
            return result
        if tenant_id is None or agent_id is None:
            raise ValueError("tenant_id and agent_id are required for tenant-scoped Milvus search")
        self.ensure_collection()
        result = search(
            collection_name=self.collection_name,
            data=[query],
            limit=limit,
            filter=self.tenant_filter(tenant_id, agent_id, namespace),
            output_fields=["payload"],
        )
        return self._parse_hits(result)

    @staticmethod
    def _parse_hits(result: Any) -> list[RetrievedMemory]:
        if not isinstance(result, list) or not result:
            return []
        hits = result[0] if isinstance(result[0], list) else result
        parsed: list[RetrievedMemory] = []
        for hit in hits:
            if not isinstance(hit, dict):
                continue
            entity = hit.get("entity", hit)
            payload = entity.get("payload") if isinstance(entity, dict) else None
            if not isinstance(payload, dict):
                continue
            memory = MemoryRecord.model_validate(payload)
            score = float(hit.get("distance", hit.get("score", 0.0)) or 0.0)
            score = max(0.0, min(1.0, score))
            parsed.append(
                RetrievedMemory(
                    memory=memory,
                    semantic_score=score,
                    contextual_score=score,
                    utility_score=memory.utility_score,
                    recency_score=1.0,
                    diversity_contribution=1.0,
                    final_score=score,
                )
            )
        return parsed
