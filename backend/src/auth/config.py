from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.local", extra="ignore")

    google_client_id: str
    google_client_secret: SecretStr
    google_redirect_uri: str
    oauth_session_secret: SecretStr
    session_ttl_seconds: int = 86400
    cookie_secure: bool = False


@lru_cache
def get_auth_settings() -> AuthSettings:
    return AuthSettings()  # pyright: ignore[reportCallIssue]


auth_settings = get_auth_settings()
