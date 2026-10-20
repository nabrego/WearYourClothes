"""Lazy model configuration: importing the graph does not require API credentials."""

from functools import lru_cache

from langchain_openai import ChatOpenAI

from src.ai.utils.schemas import PackingDraft


@lru_cache
def get_draft_model():
    from src.ai.config import agent_settings

    model = ChatOpenAI(
        model="gpt-6-luna",
        api_key=agent_settings.openai_api_key,
        use_responses_api=True,
        reasoning={"effort": "low"},
        max_completion_tokens=4096,
        timeout=60,
        max_retries=2,
    )
    return model.with_structured_output(PackingDraft, method="json_schema")
