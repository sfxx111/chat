from fastapi import APIRouter, HTTPException, status

from app.core.database import database
from app.schemas.chat import ConversationDetail, ConversationSummary
from app.api.dependencies import CurrentUser


router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationSummary])
async def list_conversations(user: CurrentUser) -> list[ConversationSummary]:
    return [
        ConversationSummary(**item)
        for item in database.list_conversations(user["id"])
    ]


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: str, user: CurrentUser
) -> ConversationDetail:
    conversation = database.get_conversation(conversation_id, user["id"])
    if not conversation:
        raise HTTPException(status_code=404, detail="会话不存在")
    return ConversationDetail(**conversation)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(conversation_id: str, user: CurrentUser) -> None:
    if not database.delete_conversation(conversation_id, user["id"]):
        raise HTTPException(status_code=404, detail="会话不存在")
