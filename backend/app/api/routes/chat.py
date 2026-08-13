from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Header, HTTPException, Query, status
from fastapi.responses import StreamingResponse

from app.core.config import settings
from app.core.exceptions import (
    ConfigurationError,
    LLMServiceError,
    ModelNotAllowedError,
)
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ChatTaskCreated,
    ChatTaskSnapshot,
)
from app.services import llm
from app.services.prompting import extract_profile
from app.core.database import database
from app.schemas.chat import ConversationProfile
from app.api.dependencies import CurrentUser
from app.services.chat_tasks import ChatTask, chat_task_store
from app.utils.sse import encode_heartbeat, encode_sse


router = APIRouter(prefix="/api/chat", tags=["chat"])


def resolve_model(requested_model: Optional[str]) -> str:
    try:
        return settings.resolve_model(requested_model)
    except ConfigurationError as error:
        raise HTTPException(status_code=500, detail=str(error)) from error
    except ModelNotAllowedError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


def require_task(task_id: str, user_id: str) -> ChatTask:
    task = chat_task_store.get(task_id, user_id)
    if not task:
        raise HTTPException(status_code=404, detail="生成任务不存在或已过期")
    return task


@router.post("", response_model=ChatResponse)
async def chat(request: ChatRequest, user: CurrentUser) -> ChatResponse:
    model = resolve_model(request.model)
    context_messages: list[dict[str, str]] = []
    profile = ConversationProfile.model_validate(
        database.get_user_profile(user["id"])
    )
    if request.conversation_id:
        context_messages = database.get_context_messages(
            request.conversation_id, user["id"]
        )
        conversation_profile = ConversationProfile.model_validate(
            database.get_conversation_profile(request.conversation_id, user["id"])
        )
        if conversation_profile.programming_language:
            profile = conversation_profile
    profile = extract_profile(request.message, profile)

    try:
        answer = await llm.complete(
            request.message,
            model,
            request.preferences,
            profile,
            context_messages,
        )
    except LLMServiceError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    return ChatResponse(answer=answer)


@router.post(
    "/tasks",
    response_model=ChatTaskCreated,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_chat_task(
    request: ChatRequest, user: CurrentUser
) -> ChatTaskCreated:
    model = resolve_model(request.model)
    try:
        task = chat_task_store.create(
            user["id"],
            request.message,
            model,
            request.conversation_id,
            request.preferences,
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return ChatTaskCreated(
        task_id=task.id,
        conversation_id=task.conversation_id,
        assistant_message_id=task.assistant_message_id,
        status=task.status,
    )


@router.get("/tasks/{task_id}", response_model=ChatTaskSnapshot)
async def get_chat_task(task_id: str, user: CurrentUser) -> ChatTaskSnapshot:
    task = require_task(task_id, user["id"])
    return ChatTaskSnapshot(
        task_id=task.id,
        status=task.status,
        content=task.content,
        last_event_id=task.last_event_id,
        error=task.error,
    )


@router.get("/tasks/{task_id}/stream")
async def stream_chat_task(
    task_id: str,
    user: CurrentUser,
    after: int = Query(default=0, ge=0),
    last_event_id: Optional[str] = Header(default=None, alias="Last-Event-ID"),
) -> StreamingResponse:
    task = require_task(task_id, user["id"])
    cursor = after
    if last_event_id and last_event_id.isdigit():
        cursor = max(cursor, int(last_event_id))

    async def stream_events():
        async for event in chat_task_store.subscribe(task, cursor, 15.0):
            if event is None:
                yield encode_heartbeat()
            else:
                yield encode_sse(event.event, event.data, event.id)

    return StreamingResponse(
        stream_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_chat_task(task_id: str, user: CurrentUser) -> None:
    await chat_task_store.cancel(require_task(task_id, user["id"]))
