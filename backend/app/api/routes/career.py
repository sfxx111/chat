from fastapi import APIRouter, HTTPException, status

from app.api.dependencies import CurrentUser
from app.core.database import database
from app.schemas.career import InterviewCreate, InterviewItem, InterviewUpdate


router = APIRouter(prefix="/api/career", tags=["career"])


@router.get("/interviews", response_model=list[InterviewItem])
async def list_interviews(user: CurrentUser) -> list[InterviewItem]:
    return [InterviewItem.model_validate(item) for item in database.list_interviews(user["id"])]


@router.post(
    "/interviews",
    response_model=InterviewItem,
    status_code=status.HTTP_201_CREATED,
)
async def create_interview(
    request: InterviewCreate, user: CurrentUser
) -> InterviewItem:
    item = database.create_interview(
        user["id"],
        request.company.strip(),
        request.role.strip(),
        request.interview_at,
        request.interview_type,
        request.notes.strip(),
    )
    return InterviewItem.model_validate(item)


@router.patch("/interviews/{interview_id}", response_model=InterviewItem)
async def update_interview(
    interview_id: str, request: InterviewUpdate, user: CurrentUser
) -> InterviewItem:
    item = database.update_interview_status(
        user["id"], interview_id, request.status, request.notes
    )
    if not item:
        raise HTTPException(status_code=404, detail="面试安排不存在")
    return InterviewItem.model_validate(item)


@router.delete("/interviews/{interview_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_interview(interview_id: str, user: CurrentUser) -> None:
    if not database.delete_interview(user["id"], interview_id):
        raise HTTPException(status_code=404, detail="面试安排不存在")
