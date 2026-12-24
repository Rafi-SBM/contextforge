import pytest

from contextforge.models import MemoryRecord
from contextforge.providers import (
    DeterministicMockProvider,
    OpenAICompatibleChatProvider,
    OpenAICompatibleEmbeddingProvider,
    build_embedding_provider_from_env,
    build_llm_provider_from_env,
)


def test_provider_factory_defaults_to_deterministic() -> None:
    assert isinstance(build_llm_provider_from_env({}), DeterministicMockProvider)
    assert build_embedding_provider_from_env({}).embed("local")


def test_deterministic_embedding_is_stable_within_the_provider() -> None:
    from contextforge.providers import DeterministicEmbeddingProvider

    provider = DeterministicEmbeddingProvider()
    assert provider.embed("stable token sequence") == provider.embed("stable token sequence")


def test_provider_factory_supports_local_openai_compatible_modes() -> None:
    provider = build_llm_provider_from_env(
        {
            "CONTEXTFORGE_PROVIDER": "vllm",
            "CONTEXTFORGE_BASE_URL": "http://vllm:8000/v1",
            "CONTEXTFORGE_MODEL": "memory-model",
            "CONTEXTFORGE_PROVIDER_TIMEOUT": "12",
        }
    )
    assert isinstance(provider, OpenAICompatibleChatProvider)
    assert provider.base_url == "http://vllm:8000/v1"
    assert provider.model == "memory-model"
    assert provider.timeout == 12


def test_provider_factory_rejects_unknown_mode() -> None:
    with pytest.raises(ValueError, match="CONTEXTFORGE_PROVIDER"):
        build_llm_provider_from_env({"CONTEXTFORGE_PROVIDER": "unknown"})


def test_embedding_factory_supports_openai_compatible_endpoint(monkeypatch) -> None:
    provider = build_embedding_provider_from_env(
        {
            "CONTEXTFORGE_EMBEDDING_PROVIDER": "vllm",
            "CONTEXTFORGE_EMBEDDING_BASE_URL": "http://vllm:8000/v1",
            "CONTEXTFORGE_EMBEDDING_MODEL": "embed-model",
        }
    )
    assert isinstance(provider, OpenAICompatibleEmbeddingProvider)
    monkeypatch.setattr("httpx.post", lambda *args, **kwargs: _FakeResponse({"data": [{"embedding": [0.1, 0.2]}]}))
    assert provider.embed("hello") == [0.1, 0.2]


def test_openai_compatible_json_response_is_validated(monkeypatch) -> None:
    record = MemoryRecord(
        tenant_id="t", agent_id="a", task_type="demo", source_observation="use shelf",
        source_action="store", source_outcome="ok", generalized_experience="verify current rule",
    )
    provider = OpenAICompatibleChatProvider("http://localhost:8001/v1", "model")
    monkeypatch.setattr(
        "httpx.post",
        lambda *args, **kwargs: _FakeResponse(
            {"choices": [{"message": {"content": record.model_dump_json()}}]}
        ),
    )
    assert provider.complete_json("system", "user")["tenant_id"] == "t"


class _FakeResponse:
    status_code = 200

    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self.payload
