from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class EvalSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.local", extra="ignore")

    langsmith_tracing: bool
    langsmith_endpoint: str
    langsmith_api_key: SecretStr
    langsmith_agent_id: str
    langsmith_agent_environment: str


@lru_cache
def get_eval_settings() -> EvalSettings:
    return EvalSettings()  # pyright: ignore[reportCallIssue]


eval_settings = get_eval_settings()
