from fastapi.testclient import TestClient

from apps.api.main import app


def test_search_merge_and_prune_operations() -> None:
    client = TestClient(app)
    client.post("/api/v1/agents/a/episodes", json={"tenant_id": "ops", "agent_id": "a", "task": "store", "room": "amber"})
    second = client.post("/api/v1/agents/a/episodes", json={"tenant_id": "ops", "agent_id": "a", "task": "store", "room": "indigo"}).json()
    memories = client.get("/api/v1/memories", params={"tenant_id": "ops", "agent_id": "a"}).json()
    assert len(memories) == 2
    assert client.get("/api/v1/memories/search", params={"tenant_id": "ops", "agent_id": "a", "query": "use shelf"}).status_code == 200
    merged = client.post("/api/v1/memories/merge", json={"tenant_id": "ops", "memory_ids": [memories[0]["id"], memories[1]["id"]]})
    assert merged.status_code == 200
    assert merged.json()["version"] == 2
    assert client.post("/api/v1/memories/prune", json={"tenant_id": "ops", "threshold": 0.1, "dry_run": True}).json()["dry_run"] is True
    assert client.get(f"/api/v1/runs/{second['run_id']}/events").status_code == 200


def test_episode_policy_can_disable_write_back_and_configure_retrieval() -> None:
    client = TestClient(app)
    response = client.post(
        "/api/v1/agents/policy/episodes",
        json={
            "tenant_id": "policy",
            "agent_id": "policy",
            "task": "store",
            "room": "amber",
            "retrieval_top_k": 2,
            "write_back": False,
            "semantic_weight": 0.8,
            "contextual_weight": 0.1,
            "utility_weight": 0.05,
            "recency_weight": 0.05,
        },
    )
    assert response.status_code == 201
    assert response.json()["memory_updates"] == []
    assert client.get("/api/v1/memories", params={"tenant_id": "policy", "agent_id": "policy"}).json() == []
