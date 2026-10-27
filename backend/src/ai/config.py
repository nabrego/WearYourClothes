from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class AgentSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.local", extra="ignore")

    openai_api_key: SecretStr
    langsmith_tracing: str
    langsmith_endpoint: str
    langsmith_api_key: SecretStr
    langsmith_agent_id:str
    langsmith_agent_environment:str


@lru_cache
def get_agent_settings() -> AgentSettings:
    return AgentSettings()  # pyright: ignore[reportCallIssue]


agent_settings = get_agent_settings()
