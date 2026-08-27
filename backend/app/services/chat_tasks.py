from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Literal
from app.core.database import database
from app.core.exceptions import LLMServiceError
from app.services import agent
from app.services.prompting import extract_explicit_skills, extract_profile
from app.schemas.chat import ConversationProfile, UserPreferences


TaskStatus = Literal["pending", "running", "completed", "failed", "cancelled"]
TerminalStatus = Literal["completed", "failed", "cancelled"]


@dataclass(frozen=True)
class TaskEvent:
    id: int
    event: str
    data: dict[str, str]


@dataclass
class ChatTask:
    id: str
    user_id: str
    conversation_id: str
    assistant_message_id: str
    message: str
    model: str
    preferences: UserPreferences = field(default_factory=UserPreferences)
    profile: ConversationProfile = field(default_factory=ConversationProfile)
    context_messages: list[dict[str, str]] = field(default_factory=list)
    status: TaskStatus = "pending"
    content: str = ""
    error: str | None = None
    events: list[TaskEvent] = field(default_factory=list)
    condition: asyncio.Condition = field(default_factory=asyncio.Condition)
    worker: asyncio.Task[None] | None = None

    @property
    def last_event_id(self) -> int:
        return self.events[-1].id if self.events else 0


class ChatTaskStore:
    def __init__(self) -> None:
        self._tasks: dict[str, ChatTask] = {}

    def create(
        self,
        user_id: str,
        message: str,
        model: str,
        conversation_id: str | None = None,
        preferences: UserPreferences | None = None,
    ) -> ChatTask:
        identifiers = database.create_generation(
            user_id, message, model, conversation_id
        )
        account_profile = ConversationProfile.model_validate(
            database.get_user_profile(user_id)
        )
        conversation_profile = ConversationProfile.model_validate(
            database.get_conversation_profile(identifiers["conversation_id"], user_id)
        )
        profile = (
            conversation_profile
            if conversation_profile.programming_language
            else account_profile
        )
        conversation = database.get_conversation(
            identifiers["conversation_id"], user_id
        )
        if conversation:
            for stored_message in conversation["messages"]:
                if stored_message["role"] == "user":
                    for skill in extract_explicit_skills(stored_message["content"]):
                        database.upsert_user_skill(
                            user_id=user_id,
                            skill=skill.skill,
                            proficiency=skill.proficiency,
                            evidence=skill.evidence,
                            is_primary=skill.is_primary,
                        )
                    profile = extract_profile(stored_message["content"], profile)
        if profile != conversation_profile:
            database.update_conversation_profile(
                identifiers["conversation_id"], profile.model_dump()
            )
        task = ChatTask(
            id=identifiers["task_id"],
            user_id=user_id,
            conversation_id=identifiers["conversation_id"],
            assistant_message_id=identifiers["assistant_message_id"],
            message=message,
            model=model,
            preferences=preferences or UserPreferences(),
            profile=profile,
            context_messages=database.get_context_messages(
                identifiers["conversation_id"], user_id
            ),
        )
        self._tasks[task.id] = task
        task.worker = asyncio.create_task(self._run(task))
        return task

    def get(self, task_id: str, user_id: str) -> ChatTask | None:
        live_task = self._tasks.get(task_id)
        if live_task and live_task.user_id == user_id:
            return live_task
        stored = database.get_task(task_id, user_id)
        if not stored:
            return None
        task = ChatTask(
            id=stored["id"],
            user_id=user_id,
            conversation_id=stored["conversation_id"],
            assistant_message_id=stored["assistant_message_id"],
            message=stored["message"],
            model=stored["model"],
            status=stored["status"],
            content=stored["content"],
            error=stored["error"],
            events=[TaskEvent(**event) for event in stored["events"]],
        )
        self._tasks[task.id] = task
        return task

    async def cancel(self, task: ChatTask) -> None:
        if task.status in {"completed", "failed", "cancelled"}:
            return
        if task.worker:
            task.worker.cancel()
        await self._finish(task, "cancelled", "生成已停止")

    async def subscribe(
        self,
        task: ChatTask,
        after_event_id: int,
        heartbeat_seconds: float,
    ) -> AsyncIterator[TaskEvent | None]:
        cursor = max(0, after_event_id)

        while True:
            heartbeat_due = False
            async with task.condition:
                pending = [event for event in task.events if event.id > cursor]
                terminal = task.status in {"completed", "failed", "cancelled"}

                if not pending and not terminal:
                    try:
                        await asyncio.wait_for(
                            task.condition.wait(), timeout=heartbeat_seconds
                        )
                    except asyncio.TimeoutError:
                        heartbeat_due = True

            if heartbeat_due:
                yield None
                continue
            if not pending and not terminal:
                continue

            for event in pending:
                cursor = event.id
                yield event

            if terminal and cursor >= task.last_event_id:
                return

    async def _append(self, task: ChatTask, event: str, data: dict[str, str]) -> None:
        async with task.condition:
            task.events.append(
                TaskEvent(id=task.last_event_id + 1, event=event, data=data)
            )
            current_event = task.events[-1]
            database.append_event(
                task.id,
                task.assistant_message_id,
                current_event.id,
                event,
                data,
                task.content,
                task.status,
                task.error,
            )
            task.condition.notify_all()

    async def _finish(
        self,
        task: ChatTask,
        status: TerminalStatus,
        error: str | None = None,
    ) -> None:
        if task.status in {"completed", "failed", "cancelled"}:
            return
        task.status = status
        task.error = error
        event = "done" if status == "completed" else "error"
        data = {} if status == "completed" else {"message": error or "生成失败"}
        await self._append(task, event, data)

    async def _run(self, task: ChatTask) -> None:
        task.status = "running"
        database.update_task_status(task.id, "running")
        try:
            async for content in agent.stream_response(
                task.message,
                task.model,
                task.preferences,
                task.profile,
                task.context_messages,
            ):
                task.content += content
                await self._append(task, "message", {"content": content})
            await self._finish(task, "completed")
        except asyncio.CancelledError:
            await self._finish(task, "cancelled", "生成已停止")
        except LLMServiceError as error:
            await self._finish(task, "failed", str(error))
        except Exception:
            await self._finish(task, "failed", "生成过程中发生未知错误")


chat_task_store = ChatTaskStore()
