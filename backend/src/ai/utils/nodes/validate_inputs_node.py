from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import ValidationError

from src.ai.utils.snapshots import TripSnapshot
from src.ai.utils.state import PackingState

MISSING_INPUT_MESSAGE = "Required trip inputs are missing or invalid. Complete the trip form and submit again."


def validate_inputs_node(state: PackingState):
    if state.status == "needs_input":
        return {}
    missing: list[str] = []
    trip = state.trip
    if trip is None:
        missing.append("trip")
    else:
        # Explicit validation: do not rely on LangGraph validating every node update.
        try:
            TripSnapshot.model_validate(trip.model_dump())
        except ValidationError as exc:
            missing.extend(".".join(map(str, e["loc"])) or "trip" for e in exc.errors())
        if trip.id != state.trip_id:
            missing.append("trip_id")
        for name in ("name", "destination_name", "timezone"):
            if not getattr(trip, name).strip():
                missing.append(name)
        try:
            ZoneInfo(trip.timezone)
        except (ZoneInfoNotFoundError, ValueError):
            missing.append("timezone")
        if not trip.bags:
            missing.append("bags")
        if len({bag.id for bag in trip.bags}) != len(trip.bags):
            missing.append("bags")
        if len({event.id for event in trip.events}) != len(trip.events):
            missing.append("events")
        for event in trip.events:
            if not event.name.strip():
                missing.append(f"events.{event.id}.name")
    if state.wardrobe is None:
        missing.append("wardrobe")
    if missing:
        return {
            "status": "needs_input",
            "missing_inputs": sorted(set(missing)),
            "warnings": [*state.warnings, MISSING_INPUT_MESSAGE],
            "result": None,
        }
    return {"status": "running", "missing_inputs": []}


def route_after_inputs(state: PackingState):
    return "fetch_weather" if state.status == "running" else "end"
