"""SQLite CRUD operations for conversations and messages."""

import sqlite3

from app.core.exceptions import NotFoundError
from app.db.connection import DatabaseManager
from app.schemas.conversations import (
    ConversationCreate,
    ConversationDetailResponse,
    ConversationResponse,
    ConversationUpdate,
    MessageCreate,
    MessageResponse,
)
from app.services.common import ensure_project_exists, new_id, utc_now_iso


def _row_to_conversation(row: sqlite3.Row) -> ConversationResponse:
    return ConversationResponse(**dict(row))


def _row_to_message(row: sqlite3.Row) -> MessageResponse:
    return MessageResponse(**dict(row))


class ConversationService:
    """Service layer for conversation threads and messages."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def list_conversations(self, project_id: str | None = None) -> list[ConversationResponse]:
        with self.db.session() as conn:
            if project_id:
                rows = conn.execute(
                    """
                    SELECT * FROM conversations
                    WHERE project_id = ?
                    ORDER BY updated_at DESC, created_at DESC
                    """,
                    (project_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM conversations ORDER BY updated_at DESC, created_at DESC"
                ).fetchall()
            return [_row_to_conversation(row) for row in rows]

    def create_conversation(self, payload: ConversationCreate) -> ConversationResponse:
        conv_id = new_id()
        now = utc_now_iso()
        with self.db.session() as conn:
            if payload.project_id is not None:
                ensure_project_exists(conn, payload.project_id)
            conn.execute(
                """
                INSERT INTO conversations (id, project_id, mode, title, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (conv_id, payload.project_id, payload.mode, payload.title.strip(), now, now),
            )
            row = conn.execute("SELECT * FROM conversations WHERE id = ?", (conv_id,)).fetchone()
            assert row is not None
            return _row_to_conversation(row)

    def get_conversation(self, conversation_id: str) -> ConversationDetailResponse:
        with self.db.session() as conn:
            conv = conn.execute(
                "SELECT * FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            if conv is None:
                raise NotFoundError(
                    f"Conversation '{conversation_id}' was not found.",
                    code="conversation_not_found",
                )
            msg_rows = conn.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
                (conversation_id,),
            ).fetchall()
            return ConversationDetailResponse(
                **dict(conv),
                messages=[_row_to_message(row) for row in msg_rows],
            )

    def update_conversation(
        self, conversation_id: str, payload: ConversationUpdate
    ) -> ConversationResponse:
        with self.db.session() as conn:
            existing = conn.execute(
                "SELECT * FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            if existing is None:
                raise NotFoundError(
                    f"Conversation '{conversation_id}' was not found.",
                    code="conversation_not_found",
                )
            title = payload.title.strip() if payload.title is not None else existing["title"]
            mode = payload.mode if payload.mode is not None else existing["mode"]
            now = utc_now_iso()

            conn.execute(
                "UPDATE conversations SET title = ?, mode = ?, updated_at = ? WHERE id = ?",
                (title, mode, now, conversation_id),
            )
            row = conn.execute(
                "SELECT * FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            assert row is not None
            return _row_to_conversation(row)

    def delete_conversation(self, conversation_id: str) -> None:
        with self.db.session() as conn:
            cur = conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            if cur.rowcount == 0:
                raise NotFoundError(
                    f"Conversation '{conversation_id}' was not found.",
                    code="conversation_not_found",
                )

    def add_message(self, conversation_id: str, payload: MessageCreate) -> MessageResponse:
        msg_id = new_id()
        now = utc_now_iso()
        with self.db.session() as conn:
            conv = conn.execute(
                "SELECT id FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            if conv is None:
                raise NotFoundError(
                    f"Conversation '{conversation_id}' was not found.",
                    code="conversation_not_found",
                )
            conn.execute(
                """
                INSERT INTO messages (id, conversation_id, role, content, model_name, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (msg_id, conversation_id, payload.role, payload.content, payload.model_name, now),
            )
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conversation_id)
            )
            row = conn.execute("SELECT * FROM messages WHERE id = ?", (msg_id,)).fetchone()
            assert row is not None
            return _row_to_message(row)
