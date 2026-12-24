from contextforge.engine import ReconstructiveEngine
from contextforge.environments import ContextSwitchEnvironment, DocumentOrganizationEnvironment
from contextforge.memory import InMemoryStore
from contextforge.models import MemoryRecord, Recommendation, RetrievalRequest
from contextforge.providers import DeterministicEmbeddingProvider
from contextforge.retrieval import HybridRetriever


def test_two_episodes_reconstruct_current_rule() -> None:
    engine = ReconstructiveEngine()
    first = engine.run(
        tenant_id="t1",
        agent_id="a1",
        task="store package",
        environment=ContextSwitchEnvironment("amber"),
    )
    second = engine.run(
        tenant_id="t1",
        agent_id="a1",
        task="store package",
        environment=ContextSwitchEnvironment("indigo"),
    )
    assert first.success is True
    assert second.success is True
    assert second.retrieved_memories
    assert second.guidance is not None
    assert second.critiques[0].recommendation == Recommendation.ADAPT
    assert second.action is not None and second.action.parameters["location"] == "shelf"


def test_practical_tool_environment_uses_distinct_action_schema() -> None:
    engine = ReconstructiveEngine()
    first = engine.run(
        tenant_id="tools", agent_id="organizer", task="organize contract",
        environment=DocumentOrganizationEnvironment("inbox"),
    )
    second = engine.run(
        tenant_id="tools", agent_id="organizer", task="organize contract",
        environment=DocumentOrganizationEnvironment("legal"),
    )
    assert first.success is True
    assert second.success is True
    assert second.action is not None
    assert second.action.action_type == "move_document"
    assert second.action.parameters["destination"] == "review"


def test_tenant_isolation() -> None:
    store = InMemoryStore()
    record = MemoryRecord(
        tenant_id="private",
        agent_id="a",
        task_type="x",
        source_observation="use shelf",
        source_action="store",
        source_outcome="ok",
        generalized_experience="lesson",
    )
    store.add(record)
    assert store.list_memories("other", "a", "default") == []
    assert store.get(record.id, "other") is None


def test_retrieval_returns_score_breakdown() -> None:
    store = InMemoryStore()
    store.add(
        MemoryRecord(
            tenant_id="t",
            agent_id="a",
            task_type="x",
            source_observation="use shelf",
            source_action="store",
            source_outcome="ok",
            generalized_experience="verify shelf",
        )
    )
    result = HybridRetriever(store, DeterministicEmbeddingProvider()).retrieve(
        RetrievalRequest(
            tenant_id="t",
            agent_id="a",
            current_observation="use shelf",
            current_task="store package",
        )
    )
    assert len(result) == 1
    assert 0 <= result[0].final_score <= 1
    assert result[0].semantic_score > 0


def test_no_memory_fallback_is_safe() -> None:
    trace = ReconstructiveEngine().run(
        tenant_id="t",
        agent_id="a",
        task="store package",
        environment=ContextSwitchEnvironment("indigo"),
    )
    assert trace.retrieved_memories == []
    assert trace.guidance is not None and trace.guidance.source_memory_ids == []
    assert trace.success is True
