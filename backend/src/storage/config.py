from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class StorageSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.local", extra="ignore")

    r2_bucket: str
    r2_token: str
    r2_access_key_id: str
    r2_secret_access_key: SecretStr
    r2_endpoint_url: str


@lru_cache
def get_storage_settings() -> StorageSettings:
    return StorageSettings()  # pyright: ignore[reportCallIssue]


storage_settings = get_storage_settings()
