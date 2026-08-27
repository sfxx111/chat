from fastapi import APIRouter

from app.api.routes import auth, career, chat, conversations, health, models


api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(models.router)
api_router.include_router(chat.router)
api_router.include_router(conversations.router)
api_router.include_router(career.router)
