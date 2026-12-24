import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.api.main import app


def test_api_episode_and_trace() -> None:
    client = TestClient(app)
    response = client.post("/api/v1/agents/a/episodes", json={"tenant_id": "t", "agent_id": "a", "task": "store package", "room": "amber"})
    assert response.status_code == 201
    payload = response.json()
    trace = client.get(f"/api/v1/runs/{payload['run_id']}")
    assert trace.status_code == 200
    assert trace.json()["success"] is True


def test_api_tenant_boundary() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/memories", params={"tenant_id": "not-t", "agent_id": "a"})
    assert response.status_code == 200
    assert response.json() == []


def test_api_errors_use_structured_request_id_schema() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/memories/missing", params={"tenant_id": "t"}, headers={"x-request-id": "req-123"})
    assert response.status_code == 404
    assert response.json() == {"detail": "memory not found", "request_id": "req-123"}
