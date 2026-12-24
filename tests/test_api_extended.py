from fastapi.testclient import TestClient

from apps.api.main import app


def test_api_exposes_reconstruction_and_evaluation() -> None:
    client = TestClient(app)
    evaluation = client.get("/api/v1/evaluations/context-switch")
    assert evaluation.status_code == 200
    assert {row["mode"] for row in evaluation.json()} == {"no_memory", "raw_replay", "reconstructive_memory"}
    reconstruction = client.post(
        "/api/v1/memories/reconstruct",
        json={"tenant_id": "empty", "agent_id": "a", "current_observation": "Use shelf for storage", "current_task": "store package"},
    )
    assert reconstruction.status_code == 200
    assert "shelf" in reconstruction.json()["current_task_guidance"]


def test_evaluation_run_compare_and_export_lifecycle() -> None:
    client = TestClient(app)
    created = client.post("/api/v1/evaluations", json={"seed": 9}).json()
    run_id = created["run_id"]
    assert created["status"] == "completed"
    assert client.get(f"/api/v1/evaluations/{run_id}").status_code == 200
    assert client.post("/api/v1/evaluations/compare", json={"run_ids": [run_id]}).status_code == 200
    assert client.get(f"/api/v1/evaluations/{run_id}/export?format=json").headers["content-disposition"].endswith(".json\"")
    csv_response = client.get(f"/api/v1/evaluations/{run_id}/export?format=csv")
    assert csv_response.status_code == 200
    assert "mode" in csv_response.text
