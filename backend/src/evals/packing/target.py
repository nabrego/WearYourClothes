from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.ai.agent import build_packing_agent
from src.ai.preferences import summarize_wear_history
from src.ai.runtime import PackingContext
from src.ai.utils.state import PackingInput, PackingState
from src.evals.packing.schemas import PackingEvalInput, PackingEvalOutput


def make_fixture_nodes(eval_example: PackingEvalInput):
    async def load_fixture_context(state: PackingState):
        wardrobe, preferred_outfits = summarize_wear_history(
            eval_example.outfit_history, eval_example.wardrobe, eval_example.trip
        )
        return {
            "trip": eval_example.trip,
            "wardrobe": wardrobe,
            "preferred_outfits": preferred_outfits,
        }

    async def load_fixture_weather(state: PackingState):
        return {
            "weather": eval_example.weather,
        }

    return load_fixture_context, load_fixture_weather

async def packing_target(inputs: dict) -> dict:
    example = PackingEvalInput.model_validate(inputs)

    load_context, fetch_weather = make_fixture_nodes(example)

    packing_agent = build_packing_agent(
        load_context=load_context,
        fetch_weather=fetch_weather,
    )

    async with AsyncSession() as session:
        context = PackingContext(
            user_id=UUID("00000000-0000-0000-0000-000000000001"),
            session=session,
            draft_model=None,
        )

        raw_output = await packing_agent.ainvoke(
            PackingInput(trip_id=example.trip.id),
            context=context,
        )

    state = PackingState.model_validate(raw_output)

    output = PackingEvalOutput(
        status=state.status,
        missing_inputs=state.missing_inputs,
        result=state.result,
        repair_attempts=state.repair_attempts,
    )

    return output.model_dump(mode="json")
