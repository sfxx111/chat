from typing import Literal, Optional

from pydantic import BaseModel, Field


class UserPreferences(BaseModel):
    language: Literal["zh-CN", "en"] = "zh-CN"
    programming_language: Literal[
        "auto", "java", "python", "javascript", "typescript", "go", "cpp"
    ] = "auto"
    detail_level: Literal["concise", "balanced", "detailed"] = "balanced"
    expertise: Literal["beginner", "intermediate", "expert"] = "intermediate"
    user_context: str = Field(default="", max_length=500)
    custom_instructions: str = Field(default="", max_length=500)


class ConversationProfile(BaseModel):
    programming_language: Optional[
        Literal["java", "python", "javascript", "typescript", "go", "cpp"]
    ] = None


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=4000,
        description="User message sent to the model.",
    )
    model: Optional[str] = Field(
        default=None,
        description="Model selected from the server allowlist.",
    )
    conversation_id: Optional[str] = Field(
        default=None,
        description="Existing conversation to append to, or null to create one.",
    )
    preferences: UserPreferences = Field(default_factory=UserPreferences)


class ChatResponse(BaseModel):
    answer: str


TaskStatus = Literal["pending", "running", "completed", "failed", "cancelled"]


class ChatTaskCreated(BaseModel):
    task_id: str
    conversation_id: str
    assistant_message_id: str
    status: TaskStatus


class ChatTaskSnapshot(BaseModel):
    task_id: str
    status: TaskStatus
    content: str
    last_event_id: int
    error: Optional[str] = None


class ConversationSummary(BaseModel):
    id: str
    title: str
    preview: Optional[str] = None
    created_at: str
    updated_at: str


class ConversationMessage(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    status: str
    created_at: str


class ConversationDetail(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str
    messages: list[ConversationMessage]


class ModelListResponse(BaseModel):
    models: list[str]
    default: Optional[str]
