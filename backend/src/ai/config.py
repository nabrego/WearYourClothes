from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class AgentSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.local", extra="ignore")

    openai_api_key: SecretStr


@lru_cache
def get_agent_settings() -> AgentSettings:
    return AgentSettings()  # pyright: ignore[reportCallIssue]


agent_settings = get_agent_settings()
