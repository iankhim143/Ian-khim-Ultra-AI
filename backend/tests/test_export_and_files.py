"""Integration tests for Phase 8 file editing/renaming and Rojo ZIP exports."""

import hashlib
import io
import json
from pathlib import Path
import zipfile

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


def _seed_project(client: TestClient) -> tuple[str, dict[str, str]]:
    project = client.post(
        "/api/v1/projects",
        json={
            "name": "Sky Obby Ultra",
            "description": "Modular checkpoint course with DataStore saves.",
            "genre": "Obby",
        },
    ).json()
    pid = project["id"]

    f_server = client.put(
        f"/api/v1/projects/{pid}/files",
        json={
            "path": "ServerScriptService/Main.server.luau",
            "service": "ServerScriptService",
            "script_type": "Script",
            "content": "--!strict\nprint('server ready')\n",
        },
    ).json()
    f_shared = client.put(
        f"/api/v1/projects/{pid}/files",
        json={
            "path": "ReplicatedStorage/Shared/Config.luau",
            "service": "ReplicatedStorage",
            "script_type": "ModuleScript",
            "content": "--!strict\nreturn table.freeze({ MaxStage = 20 })\n",
        },
    ).json()
    f_client = client.put(
        f"/api/v1/projects/{pid}/files",
        json={
            "path": "StarterPlayer/StarterPlayerScripts/Main.client.luau",
            "service": "StarterPlayer",
            "script_type": "LocalScript",
            "content": "--!strict\nprint('client ready')\n",
        },
    ).json()
    f_doc = client.put(
        f"/api/v1/projects/{pid}/files",
        json={
            "path": "docs/GAME_DESIGN.md",
            "service": "docs",
            "script_type": "Markdown",
            "content": "# Sky Obby Ultra\n\nCore loop notes.\n",
        },
    ).json()
    client.post(
        f"/api/v1/projects/{pid}/memories",
        json={
            "category": "security",
            "title": "Server checkpoint checks",
            "content": "Never trust stage IDs sent from clients.",
        },
    )
    return pid, {
        "server": f_server["id"],
        "shared": f_shared["id"],
        "client": f_client["id"],
        "doc": f_doc["id"],
    }


def test_update_project_file_rename_and_conflict(client: TestClient) -> None:
    pid, ids = _seed_project(client)

    # Content & path rename succeeds
    renamed = client.patch(
        f"/api/v1/projects/{pid}/files/{ids['shared']}",
        json={
            "path": "ReplicatedStorage/Shared/GameConfig.luau",
            "content": "--!strict\nreturn table.freeze({ MaxStage = 30 })\n",
        },
    )
    assert renamed.status_code == 200
    body = renamed.json()
    assert body["id"] == ids["shared"]
    assert body["path"] == "ReplicatedStorage/Shared/GameConfig.luau"
    assert "MaxStage = 30" in body["content"]

    # Renaming onto an existing path returns 409 conflict
    conflict = client.patch(
        f"/api/v1/projects/{pid}/files/{ids['shared']}",
        json={"path": "ServerScriptService/Main.server.luau"},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "file_path_conflict"

    # Path traversal is rejected with 400
    bad = client.patch(
        f"/api/v1/projects/{pid}/files/{ids['shared']}",
        json={"path": "../evil.luau"},
    )
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "invalid_input"

    # Unknown file id returns 404
    missing = client.patch(
        f"/api/v1/projects/{pid}/files/nonexistent-id",
        json={"content": "x"},
    )
    assert missing.status_code == 404


def test_export_preview_and_rojo_zip_contents(client: TestClient) -> None:
    pid, _ = _seed_project(client)

    # Add a Script missing .server.luau suffix to verify naming hint
    client.put(
        f"/api/v1/projects/{pid}/files",
        json={
            "path": "ServerScriptService/LooseScript.luau",
            "service": "ServerScriptService",
            "script_type": "Script",
            "content": "--!strict\nprint('hint')\n",
        },
    )

    preview_res = client.get(f"/api/v1/projects/{pid}/export/preview")
    assert preview_res.status_code == 200
    preview = preview_res.json()
    assert preview["file_count"] == 5
    assert preview["luau_file_count"] == 4
    assert preview["memory_count"] == 1
    assert preview["verification_status"] == "unverified_in_studio"
    assert any("LooseScript.luau" in note for note in preview["naming_notes"])
    assert preview["rojo_project"]["tree"]["ServerScriptService"] == {
        "$path": "src/ServerScriptService"
    }
    assert preview["rojo_project"]["tree"]["StarterPlayer"] == {
        "$className": "StarterPlayer",
        "StarterPlayerScripts": {"$path": "src/StarterPlayer/StarterPlayerScripts"},
    }

    zip_res = client.get(f"/api/v1/projects/{pid}/export")
    assert zip_res.status_code == 200
    assert zip_res.headers["content-type"] == "application/zip"
    assert zip_res.headers["x-verification-status"] == "unverified_in_studio"
    assert "attachment;" in zip_res.headers["content-disposition"]

    with zipfile.ZipFile(io.BytesIO(zip_res.content), "r") as zf:
        names = set(zf.namelist())
        assert "default.project.json" in names
        assert "README.md" in names
        assert "project-manifest.json" in names
        assert "MEMORY.md" in names
        assert "src/ServerScriptService/Main.server.luau" in names
        assert "src/ReplicatedStorage/Shared/Config.luau" in names
        assert "src/StarterPlayer/StarterPlayerScripts/Main.client.luau" in names
        assert "docs/GAME_DESIGN.md" in names

        rojo = json.loads(zf.read("default.project.json").decode("utf-8"))
        assert rojo["name"] == "sky-obby-ultra"
        assert rojo["tree"]["$className"] == "DataModel"

        manifest = json.loads(zf.read("project-manifest.json").decode("utf-8"))
        server_entry = next(
            e for e in manifest["files"] if e["virtual_path"] == "ServerScriptService/Main.server.luau"
        )
        server_bytes = zf.read("src/ServerScriptService/Main.server.luau")
        assert server_entry["sha256"] == hashlib.sha256(server_bytes).hexdigest()

        readme = zf.read("README.md").decode("utf-8")
        assert "unverified_in_studio" in readme
        assert "rojo serve default.project.json" in readme

        mem_md = zf.read("MEMORY.md").decode("utf-8")
        assert "Server checkpoint checks" in mem_md


def test_export_filters_docs_and_memories(client: TestClient) -> None:
    pid, _ = _seed_project(client)

    zip_res = client.get(
        f"/api/v1/projects/{pid}/export?include_memories=false&include_docs=false"
    )
    assert zip_res.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_res.content), "r") as zf:
        names = set(zf.namelist())
        assert "MEMORY.md" not in names
        assert "docs/GAME_DESIGN.md" not in names
        assert "src/ServerScriptService/Main.server.luau" in names
        manifest = json.loads(zf.read("project-manifest.json").decode("utf-8"))
        assert manifest["memories"] == []


def test_export_save_copy_writes_to_exports_dir(tmp_path: Path) -> None:
    exports_dir = tmp_path / "custom_exports"
    custom = Settings(
        environment="test",
        deployment_mode="local",
        data_dir=tmp_path / "data",
        database_path=tmp_path / "data" / "test.db",
        knowledge_dir=tmp_path / "knowledge",
        exports_dir=exports_dir,
        models_dir=tmp_path / "models",
        logs_dir=tmp_path / "logs",
    )
    app = create_app(custom_settings=custom)
    with TestClient(app) as tc:
        pid, _ = _seed_project(tc)
        res = tc.get(f"/api/v1/projects/{pid}/export?save_copy=true")
        assert res.status_code == 200
        archive_name = res.headers["x-export-archive-name"]
        saved_path = exports_dir / archive_name
        assert saved_path.is_file()
        assert zipfile.is_zipfile(saved_path)
    app.dependency_overrides.clear()
    _ = get_settings


def test_builder_to_export_round_trip(client: TestClient) -> None:
    gen_res = client.post(
        "/api/v1/builder/generate",
        json={
            "title": "Meteor Arena",
            "genre": "arena",
            "core_concept": "Round-based arena with server-verified hit rewards.",
            "include_datastore": True,
            "include_ui": True,
        },
    )
    assert gen_res.status_code == 200
    bundle = gen_res.json()
    pid = bundle["saved_summary"]["project_id"]

    zip_res = client.get(f"/api/v1/projects/{pid}/export")
    assert zip_res.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_res.content), "r") as zf:
        names = set(zf.namelist())
        assert "default.project.json" in names
        assert "src/ServerScriptService/Main.server.luau" in names
        assert "src/ReplicatedStorage/Remotes/RemoteRegistry.luau" in names
        assert "src/StarterGui/Controllers/HUDController.client.luau" in names
        assert "docs/STUDIO_TEST_CHECKLIST.md" in names
        rojo = json.loads(zf.read("default.project.json").decode("utf-8"))
        assert "ReplicatedStorage" in rojo["tree"]
        assert "ServerScriptService" in rojo["tree"]
        assert "StarterGui" in rojo["tree"]
        assert "StarterPlayer" in rojo["tree"]
