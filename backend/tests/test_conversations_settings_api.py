"""Integration tests for conversations, messages, and settings endpoints."""

from fastapi.testclient import TestClient


def test_conversation_and_messages_flow(client: TestClient) -> None:
    project_id = client.post("/api/v1/projects", json={"name": "Simulator"}).json()["id"]

    conv_res = client.post(
        "/api/v1/conversations",
        json={
            "project_id": project_id,
            "mode": "architect",
            "title": "Pet inventory architecture",
        },
    )
    assert conv_res.status_code == 201
    conv_id = conv_res.json()["id"]

    msg_res = client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={"role": "user", "content": "How should I structure pet DataStores?"},
    )
    assert msg_res.status_code == 201
    assert msg_res.json()["conversation_id"] == conv_id

    detail_res = client.get(f"/api/v1/conversations/{conv_id}")
    assert detail_res.status_code == 200
    assert len(detail_res.json()["messages"]) == 1

    filtered = client.get(f"/api/v1/conversations?project_id={project_id}")
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1

    assert client.delete(f"/api/v1/conversations/{conv_id}").status_code == 204
    assert client.get(f"/api/v1/conversations/{conv_id}").status_code == 404


def test_settings_persistence_and_secret_key_guard(client: TestClient) -> None:
    put_res = client.put(
        "/api/v1/settings",
        json={
            "settings": {
                "default_model": "qwen2.5-coder:1.5b",
                "inference_threads": "4",
            }
        },
    )
    assert put_res.status_code == 200
    assert put_res.json()["settings"]["default_model"] == "qwen2.5-coder:1.5b"

    get_res = client.get("/api/v1/settings")
    assert get_res.status_code == 200
    assert get_res.json()["settings"]["inference_threads"] == "4"

    # Reject secret-like setting keys
    bad_res = client.put(
        "/api/v1/settings",
        json={"settings": {"openai_api_key": "should-never-store"}},
    )
    assert bad_res.status_code == 400
    assert bad_res.json()["error"]["code"] == "invalid_input"

    assert client.delete("/api/v1/settings/default_model").status_code == 204
    assert "default_model" not in client.get("/api/v1/settings").json()["settings"]
