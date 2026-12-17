"""Pydantic schemas for conversation history and messages."""

from typing import Literal
from pydantic import BaseModel, Field

AiMode = Literal[
    "builder",
    "coder",
    "debugger",
    "architect",
    "planner",
    "auditor",
    "optimizer",
    "chat",
]
MessageRole = Literal["user", "assistant", "system"]


class ConversationCreate(BaseModel):
    project_id: str | None = None
    mode: AiMode = "chat"
    title: str = Field(min_length=1, max_length=200)


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    mode: AiMode | None = None


class MessageCreate(BaseModel):
    role: MessageRole = "user"
    content: str = Field(min_length=1, max_length=100_000)
    model_name: str | None = Field(default=None, max_length=120)


class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    role: MessageRole
    content: str
    model_name: str | None
    created_at: str


class ConversationResponse(BaseModel):
    id: str
    project_id: str | None
    mode: AiMode
    title: str
    created_at: str
    updated_at: str


class ConversationDetailResponse(ConversationResponse):
    messages: list[MessageResponse]
