"""Service tests with a real in-memory database and an async session facade."""

import hashlib
import os
import unittest
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock, patch

from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

# Import models without requiring a developer's database configuration.
with patch.dict(
    os.environ, {"DATABASE_URL": "postgresql+asyncpg://test:test@localhost/test"}
):
    from src.auth.models import LoginSession
    from src.auth.service import (
        AccountConflictError,
        AuthService,
        InvalidGoogleIdentity,
    )
    from src.calendar_entries import models as calendar_models  # noqa: F401
    from src.clothing_items import models as clothing_models  # noqa: F401
    from src.database import Base
    from src.outfits import models as outfit_models  # noqa: F401
    from src.users.models import User


class AuthServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine, expire_on_commit=False)
        self.session = Mock()
        self.session.scalar = AsyncMock(side_effect=self.db.scalar)
        self.session.add = self.db.add
        self.session.flush = AsyncMock(side_effect=self.db.flush)
        self.session.commit = AsyncMock(side_effect=self.db.commit)
        self.session.rollback = AsyncMock(side_effect=self.db.rollback)
        self.service = AuthService(self.session, session_ttl_seconds=3600)
        self.claims = {
            "sub": "google-123",
            "email": "alice@example.com",
            "email_verified": True,
            "name": "Alice",
        }

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    async def test_new_user_and_hashed_session_are_saved(self):
        before = datetime.now(UTC).timestamp()
        raw_token = await self.service.login_with_google(self.claims)
        user = self.db.scalar(select(User))
        session = self.db.scalar(select(LoginSession))
        self.assertEqual(user.google_sub, self.claims["sub"])
        self.assertEqual(session.user_id, user.id)
        self.assertEqual(
            session.token_hash, hashlib.sha256(raw_token.encode()).hexdigest()
        )
        self.assertNotEqual(session.token_hash, raw_token)
        self.assertNotEqual(session.csrf_token, raw_token)
        self.assertEqual(len(session.csrf_token), 43)
        # SQLite drops timezone information; production PostgreSQL preserves it.
        expiry = session.expires_at.replace(tzinfo=UTC).timestamp()
        self.assertGreaterEqual(expiry, before + 3600)
        self.assertLessEqual(expiry, datetime.now(UTC).timestamp() + 3600)

    async def test_returning_user_uses_subject_and_preserves_profile(self):
        first = await self.service.login_with_google(self.claims)
        changed_claims = dict(self.claims, email="new@example.com", name="Changed")
        second = await self.service.login_with_google(changed_claims)
        self.assertNotEqual(first, second)
        self.assertEqual(self.db.scalar(select(func.count()).select_from(User)), 1)
        self.assertEqual(
            self.db.scalar(select(func.count()).select_from(LoginSession)), 2
        )
        user = self.db.scalar(select(User))
        self.assertEqual(user.display_name, "Alice")
        self.assertEqual(user.email, self.claims["email"])

    async def test_matching_email_does_not_link_different_google_account(self):
        await self.service.login_with_google(self.claims)
        with self.assertRaises(AccountConflictError):
            await self.service.login_with_google(dict(self.claims, sub="someone-else"))
        self.assertEqual(
            self.db.scalar(select(func.count()).select_from(LoginSession)), 1
        )

    async def test_invalid_claims_do_not_touch_database(self):
        for changes in (
            {"sub": ""},
            {"email": None},
            {"email_verified": False},
            {"email_verified": "true"},
        ):
            with (
                self.subTest(changes=changes),
                self.assertRaises(InvalidGoogleIdentity),
            ):
                await self.service.login_with_google(dict(self.claims, **changes))
        self.session.scalar.assert_not_awaited()

    async def test_failed_commit_rolls_back_user_and_session(self):
        self.session.commit.side_effect = RuntimeError("Database unavailable")
        with self.assertRaises(RuntimeError):
            await self.service.login_with_google(self.claims)
        self.session.rollback.assert_awaited_once()
        self.assertEqual(self.db.scalar(select(func.count()).select_from(User)), 0)
        self.assertEqual(
            self.db.scalar(select(func.count()).select_from(LoginSession)), 0
        )

    async def test_integrity_failure_retries_with_fresh_transaction(self):
        original_flush = self.db.flush
        calls = 0

        def flush_once_failing():
            nonlocal calls
            calls += 1
            if calls == 1:
                raise IntegrityError("insert", {}, Exception("concurrent insert"))
            original_flush()

        self.session.flush.side_effect = flush_once_failing
        await self.service.login_with_google(self.claims)
        self.session.rollback.assert_awaited_once()
        self.assertEqual(self.db.scalar(select(func.count()).select_from(User)), 1)

    def test_nonpositive_ttl_is_rejected(self):
        with self.assertRaises(ValueError):
            AuthService(self.session, session_ttl_seconds=0)


if __name__ == "__main__":
    unittest.main()
