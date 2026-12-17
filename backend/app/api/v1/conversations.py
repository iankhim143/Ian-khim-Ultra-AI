"""REST endpoints for conversation history and messages."""

from fastapi import APIRouter, Depends, Query, Response, status

from app.db.connection import DatabaseManager
from app.db.dependencies import get_db
from app.schemas.conversations import (
    ConversationCreate,
    ConversationDetailResponse,
    ConversationResponse,
    ConversationUpdate,
    MessageCreate,
    MessageResponse,
)
from app.services.conversation_service import ConversationService

router = APIRouter(prefix="/conversations", tags=["conversations"])


def _service(db: DatabaseManager = Depends(get_db)) -> ConversationService:
    return ConversationService(db)


@router.get("", response_model=list[ConversationResponse])
def list_conversations(
    project_id: str | None = Query(default=None),
    svc: ConversationService = Depends(_service),
) -> list[ConversationResponse]:
    return svc.list_conversations(project_id=project_id)


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreate, svc: ConversationService = Depends(_service)
) -> ConversationResponse:
    return svc.create_conversation(payload)


@router.get("/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation(
    conversation_id: str, svc: ConversationService = Depends(_service)
) -> ConversationDetailResponse:
    return svc.get_conversation(conversation_id)


@router.patch("/{conversation_id}", response_model=ConversationResponse)
def update_conversation(
    conversation_id: str,
    payload: ConversationUpdate,
    svc: ConversationService = Depends(_service),
) -> ConversationResponse:
    return svc.update_conversation(conversation_id, payload)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: str, svc: ConversationService = Depends(_service)
) -> Response:
    svc.delete_conversation(conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{conversation_id}/messages",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_message(
    conversation_id: str,
    payload: MessageCreate,
    svc: ConversationService = Depends(_service),
) -> MessageResponse:
    return svc.add_message(conversation_id, payload)
