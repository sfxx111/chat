from typing import Literal, Optional

from pydantic import BaseModel, Field


InterviewType = Literal["online", "onsite", "phone", "other"]
InterviewStatus = Literal["scheduled", "completed", "cancelled"]


class InterviewCreate(BaseModel):
    company: str = Field(min_length=1, max_length=80)
    role: str = Field(min_length=1, max_length=80)
    interview_at: str = Field(min_length=1, max_length=40)
    interview_type: InterviewType = "online"
    notes: str = Field(default="", max_length=1000)


class InterviewUpdate(BaseModel):
    status: InterviewStatus
    notes: Optional[str] = Field(default=None, max_length=1000)


class InterviewItem(BaseModel):
    id: str
    company: str
    role: str
    interview_at: str
    interview_type: InterviewType
    status: InterviewStatus
    notes: str
    created_at: str
    updated_at: str
