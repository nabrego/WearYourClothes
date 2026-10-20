import httpx
from langgraph.runtime import Runtime

from src.ai.runtime import PackingContext
from src.ai.utils.state import PackingState
from src.ai.weather import get_weather


async def fetch_weather_node(state: PackingState, runtime: Runtime[PackingContext]):
    if state.trip is None:
        raise ValueError("Trip must be loaded before fetching weather")
    context = runtime.context
    now = context.now()
    if context.weather_client is not None:
        weather = await get_weather(state.trip, now, context.weather_client)
    else:
        async with httpx.AsyncClient() as client:
            weather = await get_weather(state.trip, now, client)
    return {"weather": weather, "warnings": [*state.warnings, *weather.warnings]}
