import hashlib
import secrets
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.exceptions import (
    AccountConflictError,
    InvalidGoogleIdentity,
    LogoutError,
)
from src.auth.models import LoginSession
from src.users.models import User


class AuthService:
    def __init__(self, session: AsyncSession, *, session_ttl_seconds: int):
        if session_ttl_seconds <= 0:
            raise ValueError("Session lifetime must be positive")
        self.session = session
        self.session_ttl_seconds = session_ttl_seconds

    async def login_with_google(self, google_user: Mapping[str, object]) -> str:
        sub = google_user.get("sub")
        email = google_user.get("email")
        if not isinstance(sub, str) or not sub.strip() or len(sub) > 255:
            raise InvalidGoogleIdentity("Missing or invalid Google subject")
        if not isinstance(email, str) or not email.strip() or len(email) > 255:
            raise InvalidGoogleIdentity("Missing or invalid Google email")
        if google_user.get("email_verified") is not True:
            raise InvalidGoogleIdentity("Google email must be verified")

        for attempt in range(2):
            try:
                user = await self.session.scalar(
                    select(User).where(User.google_sub == sub)
                )
                if user is None:
                    email_owner = await self.session.scalar(
                        select(User).where(User.email == email)
                    )
                    if email_owner is not None:
                        raise AccountConflictError(
                            "Email already belongs to an account"
                        )

                    name = google_user.get("name")
                    display_name = (
                        name.strip()
                        if isinstance(name, str) and name.strip()
                        else email.split("@", 1)[0]
                    )
                    user = User(
                        google_sub=sub, email=email, display_name=display_name[:255]
                    )
                    self.session.add(user)
                    await self.session.flush()

                raw_token = secrets.token_urlsafe(32)
                login_session = LoginSession(
                    user_id=user.id,
                    token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
                    expires_at=datetime.now(UTC)
                    + timedelta(seconds=self.session_ttl_seconds),
                    csrf_token=secrets.token_urlsafe(32),
                )
                self.session.add(login_session)
                await self.session.commit()
                return raw_token
            except IntegrityError:
                await self.session.rollback()
                if attempt == 1:
                    raise
            except Exception:
                await self.session.rollback()
                raise

        raise RuntimeError("Login retry exhausted")

    async def logout(self, login_session: LoginSession) -> None:
        try:
            await self.session.delete(login_session)
            await self.session.commit()
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise LogoutError() from exc
