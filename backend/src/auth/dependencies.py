import hashlib
import secrets
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Cookie, Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.config import auth_settings
from src.auth.exceptions import (
    InvalidCSRFToken,
    NotAuthenticated,
    UntrustedRequestOrigin,
)
from src.auth.models import LoginSession
from src.auth.service import AuthService
from src.config import settings
from src.database import get_db
from src.users.models import User


def get_auth_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AuthService:
    return AuthService(
        session,
        session_ttl_seconds=auth_settings.session_ttl_seconds,
    )


async def get_current_session(
    session: Annotated[AsyncSession, Depends(get_db)],
    session_token: Annotated[
        str | None,
        Cookie(alias="wyc_session"),
    ] = None,
) -> LoginSession:
    if not session_token:
        raise NotAuthenticated()

    token_hash = hashlib.sha256(session_token.encode()).hexdigest()

    statement = select(LoginSession).where(
        LoginSession.token_hash == token_hash,
        LoginSession.expires_at > datetime.now(UTC),
    )

    login_session = await session.scalar(statement)

    if login_session is None:
        raise NotAuthenticated()

    return login_session


CurrentSession = Annotated[LoginSession, Depends(get_current_session)]


async def get_current_user(
    request: Request,
    login_session: CurrentSession, session: Annotated[AsyncSession, Depends(get_db)]
) -> User:
    user = await session.get(User, login_session.user_id)

    if user is None:
        raise NotAuthenticated()

    request.state.user_id = user.id

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def require_csrf_for_unsafe_methods(
    request: Request,
    login_session: CurrentSession,
    csrf_token: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> None:
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return

    if request.headers.get("origin") != settings.frontend_origin:
        raise UntrustedRequestOrigin()

    if (
        not csrf_token
        or not csrf_token.isascii()
        or not secrets.compare_digest(
            csrf_token,
            login_session.csrf_token,
        )
    ):
        raise InvalidCSRFToken()
