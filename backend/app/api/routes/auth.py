from __future__ import annotations

from typing import Annotated, Optional

from fastapi import APIRouter, Cookie, HTTPException, Response, status

from app.api.dependencies import SESSION_COOKIE, CurrentUser
from app.core.database import database
from app.core.security import new_session_token, verify_password
from app.schemas.auth import (
    LoginRequest,
    UpdatePreferencesRequest,
    UserResponse,
    UserSkillResponse,
)


router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=UserResponse)
async def login(request: LoginRequest, response: Response) -> UserResponse:
    user = database.get_user_by_username(request.username.strip().lower())
    if not user or not verify_password(request.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )

    token = new_session_token()
    database.create_auth_session(user["id"], token)
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=7 * 24 * 60 * 60,
        httponly=True,
        samesite="lax",
        secure=False,
        path="/",
    )
    return UserResponse(**user)


@router.get("/me", response_model=UserResponse)
async def me(user: CurrentUser) -> UserResponse:
    return UserResponse(**user)


@router.patch("/preferences", response_model=UserResponse)
async def update_preferences(
    request: UpdatePreferencesRequest, user: CurrentUser
) -> UserResponse:
    database.update_user_profile(
        user["id"], response_language=request.response_language
    )
    updated = {**user, **database.get_user_profile(user["id"])}
    return UserResponse(**updated)


@router.get("/skills", response_model=list[UserSkillResponse])
async def list_skills(user: CurrentUser) -> list[UserSkillResponse]:
    return [
        UserSkillResponse(**item)
        for item in database.list_user_skills(user["id"])
    ]


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    session_token: Annotated[Optional[str], Cookie(alias=SESSION_COOKIE)] = None,
) -> None:
    if session_token:
        database.delete_auth_session(session_token)
    response.delete_cookie(SESSION_COOKIE, path="/")
