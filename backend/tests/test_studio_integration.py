"""Integration and security tests for Phase 10 Roblox Studio Integration."""

from fastapi.testclient import TestClient

from app.api.v1.studio import _require_localhost
from app.studio.bridge import sha256_text


def _seed_studio_project(client: TestClient) -> str:
    project = client.post(
        "/api/v1/projects",
        json={
            "name": "Bridge Arena",
            "description": "Studio sync test project.",
            "genre": "Arena",
        },
    ).json()
    pid = project["id"]
    client.put(
        f"/api/v1/projects/{pid}/files",
        json={
            "path": "ServerScriptService/Main.server.luau",
            "service": "ServerScriptService",
            "script_type": "Script",
            "content": "--!strict\nlocal ok = true\nprint(ok)\n",
        },
    )
    client.put(
        f"/api/v1/projects/{pid}/files",
        json={
            "path": "ReplicatedStorage/Remotes/RemoteRegistry.luau",
            "service": "ReplicatedStorage",
            "script_type": "ModuleScript",
            "content": '--!strict\nreturn { Action = "PerformAction" }\n',
        },
    )
    return pid


def test_studio_bridge_lifecycle_auth_disconnect_and_reconnect(client: TestClient) -> None:
    # Starts honestly disabled / disconnected
    st0 = client.get("/api/v1/studio/status").json()
    assert st0["state"] == "disabled"
    assert st0["connected"] is False
    assert st0["studio_runtime_verified"] is False
    assert "pairing_token" not in st0

    # Plugin cannot connect before bridge is enabled
    bad_before = client.post("/api/v1/studio/plugin/connect", json={"client_name": "Studio"})
    assert bad_before.status_code == 401

    # Enable bridge and receive one-time pairing token
    en = client.post("/api/v1/studio/session/enable")
    assert en.status_code == 200
    token = en.json()["pairing_token"]
    assert len(token) >= 20

    # Status never leaks raw token
    st_wait = client.get("/api/v1/studio/status").json()
    assert st_wait["state"] == "waiting_for_studio"
    assert token not in str(st_wait)

    # Wrong token rejected
    wrong = client.post(
        "/api/v1/studio/plugin/connect",
        headers={"X-Studio-Token": "wrong-token"},
        json={"client_name": "Roblox Studio"},
    )
    assert wrong.status_code == 401

    # Authorized connect succeeds
    conn = client.post(
        "/api/v1/studio/plugin/connect",
        headers={"X-Studio-Token": token},
        json={
            "client_name": "Roblox Studio",
            "studio_version": "0.650",
            "plugin_version": "0.10.0",
        },
    )
    assert conn.status_code == 200
    assert conn.json()["state"] == "connected"
    assert conn.json()["connected"] is True

    # Heartbeat updates session
    pid = _seed_studio_project(client)
    hb = client.post(
        "/api/v1/studio/plugin/heartbeat",
        headers={"X-Studio-Token": token},
        json={"selected_project_id": pid},
    )
    assert hb.status_code == 200
    assert hb.json()["session"]["selected_project_id"] == pid

    # Plugin can list active projects
    projs = client.get("/api/v1/studio/plugin/projects", headers={"X-Studio-Token": token})
    assert projs.status_code == 200
    assert any(p["id"] == pid for p in projs.json())

    # Plugin script download
    lua = client.get("/api/v1/studio/plugin/script")
    assert lua.status_code == 200
    assert "--!strict" in lua.text
    assert "ChangeHistoryService" in lua.text
    assert lua.headers["x-verification-status"] == "unverified_in_studio"

    # Explicit disconnect revokes token immediately
    disc = client.post("/api/v1/studio/session/disconnect")
    assert disc.status_code == 200
    assert disc.json()["state"] == "disconnected"
    assert disc.json()["connected"] is False

    after_disc = client.get("/api/v1/studio/plugin/projects", headers={"X-Studio-Token": token})
    assert after_disc.status_code == 401

    # Reconnect cleanly with a brand new token
    en2 = client.post("/api/v1/studio/session/enable").json()
    reconn = client.post(
        "/api/v1/studio/plugin/connect",
        headers={"X-Studio-Token": en2["pairing_token"]},
        json={"client_name": "Roblox Studio"},
    )
    assert reconn.status_code == 200
    assert reconn.json()["connected"] is True


def test_studio_sync_preview_conflicts_approval_and_security(client: TestClient) -> None:
    pid = _seed_studio_project(client)
    main_content = "--!strict\nlocal ok = true\nprint(ok)\n"
    main_hash = sha256_text(main_content)

    # Preview against a Studio snapshot with:
    # - Main.server.luau matching (unchanged)
    # - RemoteRegistry.luau modified locally in Studio (conflict)
    # - StudioOnlyHelper.luau existing only in Studio (studio_only)
    preview_res = client.post(
        f"/api/v1/studio/projects/{pid}/preview",
        json={
            "studio_files": [
                {
                    "path": "ServerScriptService/Main.server.luau",
                    "script_type": "Script",
                    "content_hash": main_hash,
                },
                {
                    "path": "ReplicatedStorage/Remotes/RemoteRegistry.luau",
                    "script_type": "ModuleScript",
                    "content_hash": "deadbeefdeadbeef",
                    "has_local_edits": True,
                },
                {
                    "path": "ServerScriptService/StudioOnlyHelper.luau",
                    "script_type": "ModuleScript",
                    "content_hash": "1111222233334444",
                },
            ]
        },
    )
    assert preview_res.status_code == 200
    pv = preview_res.json()
    by_path = {i["path"]: i for i in pv["items"]}
    assert by_path["ServerScriptService/Main.server.luau"]["action"] == "unchanged"
    assert by_path["ReplicatedStorage/Remotes/RemoteRegistry.luau"]["action"] == "conflict"
    assert by_path["ServerScriptService/StudioOnlyHelper.luau"]["action"] == "studio_only"

    # Reject path traversal inside Studio snapshot
    trav = client.post(
        f"/api/v1/studio/projects/{pid}/preview",
        json={"studio_files": [{"path": "../secret.luau", "content_hash": "12345678"}]},
    )
    assert trav.status_code == 400

    # Enforce explicit user approval before returning file contents
    unapproved = client.post(
        f"/api/v1/studio/projects/{pid}/apply",
        json={"user_approved": False, "approved_paths": []},
    )
    assert unapproved.status_code == 400
    assert unapproved.json()["error"]["code"] == "approval_required"

    # Apply with conflict skipped -> zero writes, Studio-only preserved
    skipped_res = client.post(
        f"/api/v1/studio/projects/{pid}/apply",
        json={
            "user_approved": True,
            "approved_paths": ["ReplicatedStorage/Remotes/RemoteRegistry.luau"],
            "conflict_resolutions": {"ReplicatedStorage/Remotes/RemoteRegistry.luau": "skip"},
            "studio_files": [
                {
                    "path": "ReplicatedStorage/Remotes/RemoteRegistry.luau",
                    "script_type": "ModuleScript",
                    "content_hash": "deadbeefdeadbeef",
                    "has_local_edits": True,
                },
                {
                    "path": "ServerScriptService/StudioOnlyHelper.luau",
                    "script_type": "ModuleScript",
                    "content_hash": "1111222233334444",
                },
            ],
        },
    )
    assert skipped_res.status_code == 200
    body = skipped_res.json()
    assert body["files_to_write"] == []
    assert "ReplicatedStorage/Remotes/RemoteRegistry.luau" in body["skipped_paths"]
    assert "ServerScriptService/StudioOnlyHelper.luau" in body["preserved_studio_only_paths"]
    assert body["auto_executed"] is False

    # Apply with explicit overwrite_studio -> writes file & records baseline
    overwrite_res = client.post(
        f"/api/v1/studio/projects/{pid}/apply",
        json={
            "user_approved": True,
            "approved_paths": ["ReplicatedStorage/Remotes/RemoteRegistry.luau"],
            "conflict_resolutions": {
                "ReplicatedStorage/Remotes/RemoteRegistry.luau": "overwrite_studio"
            },
            "studio_files": [
                {
                    "path": "ReplicatedStorage/Remotes/RemoteRegistry.luau",
                    "script_type": "ModuleScript",
                    "content_hash": "deadbeefdeadbeef",
                }
            ],
        },
    )
    assert overwrite_res.status_code == 200
    assert len(overwrite_res.json()["files_to_write"]) == 1
    assert overwrite_res.json()["files_to_write"][0]["action"] == "overwrite_studio"


def test_localhost_guard_rejects_remote_ip() -> None:
    from types import SimpleNamespace
    from fastapi import HTTPException
    import pytest

    fake_req = SimpleNamespace(client=SimpleNamespace(host="203.0.113.50"))
    with pytest.raises(HTTPException) as exc_info:
        _require_localhost(fake_req)  # type: ignore[arg-type]
    assert exc_info.value.status_code == 403


def test_studio_static_luau_validator_catches_errors_and_passes_clean_builder(
    client: TestClient,
) -> None:
    # 1. Create a flawed project with syntax, boundary, missing module, and remote issues
    bad_pid = client.post("/api/v1/projects", json={"name": "Flawed"}).json()["id"]
    client.put(
        f"/api/v1/projects/{bad_pid}/files",
        json={
            "path": "StarterPlayer/StarterPlayerScripts/BadClient.client.luau",
            "service": "StarterPlayer",
            "script_type": "LocalScript",
            "content": (
                'local DS = game:GetService("DataStoreService")\n'
                'local Missing = require(script.Parent.DoesNotExist)\n'
                'local ev = game.ReplicatedStorage.Remotes:WaitForChild("GhostRemote")\n'
                'ev:FireAllClients({})\n'
                'local x = (1 + 2\n'
            ),
        },
    )
    client.put(
        f"/api/v1/projects/{bad_pid}/files",
        json={
            "path": "ReplicatedStorage/Remotes/RemoteRegistry.luau",
            "service": "ReplicatedStorage",
            "script_type": "ModuleScript",
            "content": '--!strict\nreturn { Known = "RealRemote" }\n',
        },
    )
    client.put(
        f"/api/v1/projects/{bad_pid}/files",
        json={
            "path": "ServerScriptService/BadServer.server.luau",
            "service": "ServerScriptService",
            "script_type": "Script",
            "content": '--!strict\nlocal UIS = game:GetService("UserInputService")\n',
        },
    )

    rep_res = client.post(f"/api/v1/studio/projects/{bad_pid}/validate")
    assert rep_res.status_code == 200
    rep = rep_res.json()
    assert rep["check_kind"] == "automated_static_check"
    assert rep["studio_execution_verified"] is False
    assert rep["valid"] is False
    codes = {i["code"] for i in rep["issues"]}
    assert "unbalanced_delimiter" in codes
    assert "client_datastore_access" in codes
    assert "server_remote_method_on_client" in codes
    assert "client_only_service_on_server" in codes
    assert "missing_required_module" in codes
    assert "undeclared_remote_reference" in codes

    # 2. A fresh Phase 7 Game Builder project passes automated static validation cleanly
    gen = client.post(
        "/api/v1/builder/generate",
        json={
            "title": "Clean Studio Obby",
            "genre": "obby",
            "core_concept": "Clean checkpoint obby for Studio validation check.",
            "include_datastore": True,
            "include_ui": True,
        },
    ).json()
    good_pid = gen["saved_summary"]["project_id"]
    good_rep = client.post(f"/api/v1/studio/projects/{good_pid}/validate").json()
    assert good_rep["valid"] is True
    assert good_rep["error_count"] == 0
    assert good_rep["studio_execution_verified"] is False
