from langgraph.runtime import Runtime
from pydantic import ValidationError

from src.ai.runtime import PackingContext
from src.ai.utils.snapshots import TripSnapshot, WardrobeItemSnapshot
from src.ai.utils.state import PackingState
from src.clothing_items.constants import ClothingStatus
from src.clothing_items.service import ClothingItemService
from src.trips.service import TripsService


async def load_context_node(state: PackingState, runtime: Runtime[PackingContext]):
    context = runtime.context
    # Always reload from authorized services; never trust caller-provided snapshots.
    trip = await TripsService(context.session).get_trip(
        trip_id=state.trip_id,
        user_id=context.user_id,
    )
    try:
        snapshot = TripSnapshot.model_validate(trip)
    except ValidationError as exc:
        fields = sorted(
            {".".join(map(str, error["loc"])) or "trip" for error in exc.errors()}
        )
        return {
            "status": "needs_input",
            "trip": None,
            "wardrobe": None,
            "missing_inputs": fields,
            "result": None,
            "warnings": [
                "Required trip inputs are missing or invalid. Complete the trip form and submit again."
            ],
        }

    clothes = await ClothingItemService(context.session).get_items(
        user_id=context.user_id
    )
    wardrobe = [
        WardrobeItemSnapshot(
            id=item.id,
            name=item.name,
            category=item.category,
            clothing_type=item.clothing_type,
            warmth_level=item.warmth_level,
            formality=item.formality,
            colors=[entry.color.name for entry in item.colors],
        )
        for item in clothes
        if item.status == ClothingStatus.ACTIVE
    ]
    return {"trip": snapshot, "wardrobe": wardrobe}
