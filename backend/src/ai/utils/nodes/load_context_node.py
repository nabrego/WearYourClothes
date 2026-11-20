from langgraph.runtime import Runtime
from pydantic import ValidationError

from src.ai.preferences import summarize_wear_history
from src.ai.runtime import PackingContext
from src.ai.utils.snapshots import (
    OutfitHistorySnapshot,
    TripSnapshot,
    WardrobeItemSnapshot,
)
from src.ai.utils.state import PackingState
from src.clothing_items.constants import ClothingStatus
from src.clothing_items.service import ClothingItemService
from src.outfits.service import OutfitsService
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
        await context.session.commit()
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
        )
        for item in clothes
        if item.status == ClothingStatus.ACTIVE
    ]
    outfits = await OutfitsService(context.session).get_outfits(user_id=context.user_id)
    history = [
        OutfitHistorySnapshot(
            id=outfit.id,
            item_ids=[item.id for item in outfit.clothing_items],
            is_favorite=outfit.is_favorite,
            worn_dates=[entry.calendar_date for entry in outfit.calendar_entries],
        )
        for outfit in outfits
        if outfit.clothing_items
    ]
    # End the read transaction so the pooled connection is returned before the
    # slow weather and LLM calls; the save step opens a new one.
    await context.session.commit()
    wardrobe, preferred_outfits = summarize_wear_history(history, wardrobe, snapshot)
    return {
        "trip": snapshot,
        "wardrobe": wardrobe,
        "preferred_outfits": preferred_outfits,
    }
