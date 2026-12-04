from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class ClassificationSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.local", extra="ignore")

    openai_api_key: SecretStr
    classification_model: str = "gpt-6-luna"


@lru_cache
def get_classification_settings() -> ClassificationSettings:
    return ClassificationSettings()  # pyright: ignore[reportCallIssue]
