from langchain_core.exceptions import OutputParserException
from langchain_core.runnables import RunnableConfig
from langchain_openai.chat_models.base import OpenAIRefusalError
from langgraph.runtime import Runtime
from openai import APIError, ContentFilterFinishReasonError, LengthFinishReasonError

from src.ai.model import get_draft_model
from src.ai.prompts import draft_messages
from src.ai.runtime import PackingContext
from src.ai.utils.schemas import PackingDraft
from src.ai.utils.state import PackingState


async def generate(
    state: PackingState,
    runtime: Runtime[PackingContext],
    config: RunnableConfig,
    *,
    repair=False,
):
    model = runtime.context.draft_model
    if model is None:
        model = get_draft_model()
    attempts = state.repair_attempts + int(repair)
    messages = draft_messages(state, repair=repair)
    try:
        raw = await model.ainvoke(messages, config=config)
        draft = PackingDraft.model_validate(raw)
    except (OpenAIRefusalError, ContentFilterFinishReasonError, APIError):
        # Transport retries are handled by the model client. A repair prompt cannot
        # resolve credentials, an outage or refusal; do not repeatedly invoke it.
        return {
            "draft": None,
            "status": "failed",
            "repair_attempts": attempts,
            "warnings": [
                *state.warnings,
                "The model could not generate a recommendation. Try again later.",
            ],
        }
    except (OutputParserException, ValueError, LengthFinishReasonError):
        # A malformed draft enters the same bounded validation/repair loop.
        return {"draft": None, "repair_attempts": attempts}
    return {"draft": draft, "repair_attempts": attempts}
