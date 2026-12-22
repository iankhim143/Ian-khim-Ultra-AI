"""SQLite CRUD operations for Roblox projects, virtual files, and memories."""

import sqlite3

from app.core.exceptions import ConflictError, NotFoundError
from app.core.validators import normalize_virtual_file_path
from app.db.connection import DatabaseManager
from app.schemas.projects import (
    ProjectCreate,
    ProjectFileResponse,
    ProjectFileUpdate,
    ProjectFileUpsert,
    ProjectMemoryCreate,
    ProjectMemoryResponse,
    ProjectMemoryUpdate,
    ProjectResponse,
    ProjectUpdate,
)
from app.services.common import ensure_project_exists, new_id, utc_now_iso


def _row_to_project(row: sqlite3.Row) -> ProjectResponse:
    return ProjectResponse(**dict(row))


def _row_to_file(row: sqlite3.Row) -> ProjectFileResponse:
    return ProjectFileResponse(**dict(row))


def _row_to_memory(row: sqlite3.Row) -> ProjectMemoryResponse:
    return ProjectMemoryResponse(**dict(row))


class ProjectService:
    """Service layer for projects, files, and project memory."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def list_projects(self) -> list[ProjectResponse]:
        with self.db.session() as conn:
            rows = conn.execute(
                "SELECT * FROM projects ORDER BY updated_at DESC, created_at DESC"
            ).fetchall()
            return [_row_to_project(row) for row in rows]

    def create_project(self, payload: ProjectCreate) -> ProjectResponse:
        project_id = new_id()
        now = utc_now_iso()
        with self.db.session() as conn:
            conn.execute(
                """
                INSERT INTO projects (id, name, description, genre, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'active', ?, ?)
                """,
                (project_id, payload.name.strip(), payload.description.strip(), payload.genre.strip(), now, now),
            )
            row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            assert row is not None
            return _row_to_project(row)

    def get_project(self, project_id: str) -> ProjectResponse:
        with self.db.session() as conn:
            return _row_to_project(ensure_project_exists(conn, project_id))

    def update_project(self, project_id: str, payload: ProjectUpdate) -> ProjectResponse:
        with self.db.session() as conn:
            existing = ensure_project_exists(conn, project_id)
            name = payload.name.strip() if payload.name is not None else existing["name"]
            description = (
                payload.description.strip()
                if payload.description is not None
                else existing["description"]
            )
            genre = payload.genre.strip() if payload.genre is not None else existing["genre"]
            status = payload.status if payload.status is not None else existing["status"]
            now = utc_now_iso()

            conn.execute(
                """
                UPDATE projects
                SET name = ?, description = ?, genre = ?, status = ?, updated_at = ?
                WHERE id = ?
                """,
                (name, description, genre, status, now, project_id),
            )
            row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            assert row is not None
            return _row_to_project(row)

    def delete_project(self, project_id: str) -> None:
        with self.db.session() as conn:
            ensure_project_exists(conn, project_id)
            conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))

    # --- Project Files ---

    def list_files(self, project_id: str) -> list[ProjectFileResponse]:
        with self.db.session() as conn:
            ensure_project_exists(conn, project_id)
            rows = conn.execute(
                "SELECT * FROM project_files WHERE project_id = ? ORDER BY path ASC",
                (project_id,),
            ).fetchall()
            return [_row_to_file(row) for row in rows]

    def upsert_file(self, project_id: str, payload: ProjectFileUpsert) -> ProjectFileResponse:
        safe_path = normalize_virtual_file_path(payload.path)
        now = utc_now_iso()
        with self.db.session() as conn:
            ensure_project_exists(conn, project_id)
            existing = conn.execute(
                "SELECT * FROM project_files WHERE project_id = ? AND path = ?",
                (project_id, safe_path),
            ).fetchone()

            if existing is None:
                file_id = new_id()
                conn.execute(
                    """
                    INSERT INTO project_files
                        (id, project_id, path, service, script_type, content, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        file_id,
                        project_id,
                        safe_path,
                        payload.service.strip(),
                        payload.script_type,
                        payload.content,
                        now,
                        now,
                    ),
                )
            else:
                file_id = existing["id"]
                conn.execute(
                    """
                    UPDATE project_files
                    SET service = ?, script_type = ?, content = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        payload.service.strip(),
                        payload.script_type,
                        payload.content,
                        now,
                        file_id,
                    ),
                )

            conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))
            row = conn.execute("SELECT * FROM project_files WHERE id = ?", (file_id,)).fetchone()
            assert row is not None
            return _row_to_file(row)

    def update_file(
        self, project_id: str, file_id: str, payload: ProjectFileUpdate
    ) -> ProjectFileResponse:
        with self.db.session() as conn:
            ensure_project_exists(conn, project_id)
            existing = conn.execute(
                "SELECT * FROM project_files WHERE id = ? AND project_id = ?",
                (file_id, project_id),
            ).fetchone()
            if existing is None:
                raise NotFoundError(f"File '{file_id}' was not found.", code="file_not_found")

            next_path = (
                normalize_virtual_file_path(payload.path)
                if payload.path is not None
                else existing["path"]
            )
            if next_path != existing["path"]:
                clash = conn.execute(
                    "SELECT id FROM project_files WHERE project_id = ? AND path = ? AND id != ?",
                    (project_id, next_path, file_id),
                ).fetchone()
                if clash is not None:
                    raise ConflictError(
                        f"A file already exists at '{next_path}'.", code="file_path_conflict"
                    )

            next_service = (
                payload.service.strip() if payload.service is not None else existing["service"]
            )
            next_script_type = (
                payload.script_type if payload.script_type is not None else existing["script_type"]
            )
            next_content = payload.content if payload.content is not None else existing["content"]
            now = utc_now_iso()

            conn.execute(
                """
                UPDATE project_files
                SET path = ?, service = ?, script_type = ?, content = ?, updated_at = ?
                WHERE id = ?
                """,
                (next_path, next_service, next_script_type, next_content, now, file_id),
            )
            conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))
            row = conn.execute("SELECT * FROM project_files WHERE id = ?", (file_id,)).fetchone()
            assert row is not None
            return _row_to_file(row)

    def delete_file(self, project_id: str, file_id: str) -> None:
        with self.db.session() as conn:
            ensure_project_exists(conn, project_id)
            cur = conn.execute(
                "DELETE FROM project_files WHERE id = ? AND project_id = ?",
                (file_id, project_id),
            )
            if cur.rowcount == 0:
                raise NotFoundError(f"File '{file_id}' was not found.", code="file_not_found")

    # --- Project Memories ---

    def list_memories(self, project_id: str) -> list[ProjectMemoryResponse]:
        with self.db.session() as conn:
            ensure_project_exists(conn, project_id)
            rows = conn.execute(
                "SELECT * FROM project_memories WHERE project_id = ? ORDER BY updated_at DESC",
                (project_id,),
            ).fetchall()
            return [_row_to_memory(row) for row in rows]

    def create_memory(
        self, project_id: str, payload: ProjectMemoryCreate
    ) -> ProjectMemoryResponse:
        memory_id = new_id()
        now = utc_now_iso()
        with self.db.session() as conn:
            ensure_project_exists(conn, project_id)
            conn.execute(
                """
                INSERT INTO project_memories
                    (id, project_id, category, title, content, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    memory_id,
                    project_id,
                    payload.category,
                    payload.title.strip(),
                    payload.content.strip(),
                    now,
                    now,
                ),
            )
            conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))
            row = conn.execute(
                "SELECT * FROM project_memories WHERE id = ?", (memory_id,)
            ).fetchone()
            assert row is not None
            return _row_to_memory(row)

    def update_memory(
        self, project_id: str, memory_id: str, payload: ProjectMemoryUpdate
    ) -> ProjectMemoryResponse:
        with self.db.session() as conn:
            ensure_project_exists(conn, project_id)
            existing = conn.execute(
                "SELECT * FROM project_memories WHERE id = ? AND project_id = ?",
                (memory_id, project_id),
            ).fetchone()
            if existing is None:
                raise NotFoundError(f"Memory '{memory_id}' was not found.", code="memory_not_found")

            category = payload.category if payload.category is not None else existing["category"]
            title = payload.title.strip() if payload.title is not None else existing["title"]
            content = payload.content.strip() if payload.content is not None else existing["content"]
            now = utc_now_iso()

            conn.execute(
                """
                UPDATE project_memories
                SET category = ?, title = ?, content = ?, updated_at = ?
                WHERE id = ?
                """,
                (category, title, content, now, memory_id),
            )
            row = conn.execute(
                "SELECT * FROM project_memories WHERE id = ?", (memory_id,)
            ).fetchone()
            assert row is not None
            return _row_to_memory(row)

    def delete_memory(self, project_id: str, memory_id: str) -> None:
        with self.db.session() as conn:
            ensure_project_exists(conn, project_id)
            cur = conn.execute(
                "DELETE FROM project_memories WHERE id = ? AND project_id = ?",
                (memory_id, project_id),
            )
            if cur.rowcount == 0:
                raise NotFoundError(f"Memory '{memory_id}' was not found.", code="memory_not_found")
