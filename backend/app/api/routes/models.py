from fastapi import APIRouter

from app.core.config import settings
from app.schemas.chat import ModelListResponse
from app.api.dependencies import CurrentUser


router = APIRouter(prefix="/api", tags=["models"])


@router.get("/models", response_model=ModelListResponse)
async def list_models(user: CurrentUser) -> ModelListResponse:
    return ModelListResponse(
        models=settings.allowed_models,
        default=settings.default_model,
    )
