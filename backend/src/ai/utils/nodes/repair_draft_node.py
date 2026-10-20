from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime

from src.ai.generation import generate
from src.ai.runtime import PackingContext
from src.ai.utils.state import PackingState


async def repair_draft_node(
    state: PackingState,
    *,
    runtime: Runtime[PackingContext],
    config: RunnableConfig | None = None,
):
    return await generate(
        state, runtime, config if config is not None else {}, repair=True
    )
