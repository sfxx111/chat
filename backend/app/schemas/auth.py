from typing import Literal, Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: str
    username: str
    display_name: str
    programming_language: Optional[
        Literal["java", "python", "javascript", "typescript", "go", "cpp"]
    ] = None
    response_language: Literal["zh-CN", "en"] = "zh-CN"


class UpdatePreferencesRequest(BaseModel):
    response_language: Literal["zh-CN", "en"]


class UserSkillResponse(BaseModel):
    skill: str
    proficiency: Literal["beginner", "intermediate", "advanced"]
    source: Literal["explicit", "settings", "inferred", "imported"]
    confidence: float
    evidence: str
    is_primary: bool
    updated_at: str
