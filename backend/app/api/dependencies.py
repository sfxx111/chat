from __future__ import annotations

from typing import Annotated, Optional

from fastapi import Cookie, Depends, HTTPException, status

from app.core.database import database


SESSION_COOKIE = "ai_demo_session"


def require_user(
    session_token: Annotated[Optional[str], Cookie(alias=SESSION_COOKIE)] = None,
) -> dict[str, str]:
    user = database.get_user_by_session(session_token) if session_token else None
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="请先登录",
        )
    return user


CurrentUser = Annotated[dict[str, str], Depends(require_user)]
