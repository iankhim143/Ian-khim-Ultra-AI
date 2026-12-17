"""Integration tests for projects, virtual files, memories, and path safety."""

from fastapi.testclient import TestClient
import pytest


def test_project_crud_lifecycle(client: TestClient) -> None:
    # Create
    create_res = client.post(
        "/api/v1/projects",
        json={
            "name": "Obby Engine",
            "description": "Checkpoint-based obstacle course",
            "genre": "Obby",
        },
    )
    assert create_res.status_code == 201
    project = create_res.json()
    project_id = project["id"]
    assert project["name"] == "Obby Engine"
    assert project["status"] == "active"

    # List & Get
    list_res = client.get("/api/v1/projects")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    get_res = client.get(f"/api/v1/projects/{project_id}")
    assert get_res.status_code == 200
    assert get_res.json()["genre"] == "Obby"

    # Update
    patch_res = client.patch(
        f"/api/v1/projects/{project_id}",
        json={"name": "Obby Engine v2", "status": "archived"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["name"] == "Obby Engine v2"
    assert patch_res.json()["status"] == "archived"

    # Delete
    del_res = client.delete(f"/api/v1/projects/{project_id}")
    assert del_res.status_code == 204
    assert client.get(f"/api/v1/projects/{project_id}").status_code == 404


def test_project_files_upsert_and_delete(client: TestClient) -> None:
    project_id = client.post("/api/v1/projects", json={"name": "Tycoon Base"}).json()["id"]

    # Insert file
    up1 = client.put(
        f"/api/v1/projects/{project_id}/files",
        json={
            "path": "ServerScriptService/EconomyService.server.luau",
            "service": "ServerScriptService",
            "script_type": "Script",
            "content": "--!strict\nprint('v1')",
        },
    )
    assert up1.status_code == 200
    file_id = up1.json()["id"]

    # Upsert same path updates content rather than duplicating row
    up2 = client.put(
        f"/api/v1/projects/{project_id}/files",
        json={
            "path": "ServerScriptService/EconomyService.server.luau",
            "service": "ServerScriptService",
            "script_type": "Script",
            "content": "--!strict\nprint('v2')",
        },
    )
    assert up2.status_code == 200
    assert up2.json()["id"] == file_id
    assert "v2" in up2.json()["content"]

    files = client.get(f"/api/v1/projects/{project_id}/files").json()
    assert len(files) == 1

    assert client.delete(f"/api/v1/projects/{project_id}/files/{file_id}").status_code == 204
    assert client.get(f"/api/v1/projects/{project_id}/files").json() == []


@pytest.mark.parametrize(
    "bad_path",
    [
        "../secrets.luau",
        "ServerScriptService/../../outside.luau",
        "/etc/passwd",
        "C:\\Windows\\System32\\evil.lua",
        "ServerScriptService\\Main.luau",
        "ServerScriptService//DoubleSlash.luau",
    ],
)
def test_project_file_rejects_path_traversal(client: TestClient, bad_path: str) -> None:
    project_id = client.post("/api/v1/projects", json={"name": "Security Test"}).json()["id"]

    res = client.put(
        f"/api/v1/projects/{project_id}/files",
        json={
            "path": bad_path,
            "service": "ServerScriptService",
            "script_type": "Script",
            "content": "print('nope')",
        },
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "invalid_input"


def test_project_memories_and_cascade_delete(client: TestClient) -> None:
    project_id = client.post("/api/v1/projects", json={"name": "RPG Core"}).json()["id"]

    mem_res = client.post(
        f"/api/v1/projects/{project_id}/memories",
        json={
            "category": "security",
            "title": "Server-authoritative combat",
            "content": "All damage checks happen on ServerScriptService.",
        },
    )
    assert mem_res.status_code == 201
    memory_id = mem_res.json()["id"]

    patch_res = client.patch(
        f"/api/v1/projects/{project_id}/memories/{memory_id}",
        json={"title": "Server-authoritative combat v2"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["title"] == "Server-authoritative combat v2"

    # Deleting project cleans up memories
    assert client.delete(f"/api/v1/projects/{project_id}").status_code == 204
    assert client.get(f"/api/v1/projects/{project_id}/memories").status_code == 404
