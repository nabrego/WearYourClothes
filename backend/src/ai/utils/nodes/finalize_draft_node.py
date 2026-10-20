from src.ai.utils.schemas import PackingRecommendation, UnmetRequirement
from src.ai.utils.state import PackingState
from src.ai.validation import check_packing_draft


def finalize_draft_node(state: PackingState):
    if state.draft is None or state.weather is None or state.validation is None:
        raise ValueError("A validated draft and weather context are required")
    report = check_packing_draft(state, state.draft)
    if not report.is_valid:
        raise ValueError("Cannot finalize a draft with blocking errors")
    # Missing needs are derived from verified coverage, not the model's declaration.
    shortages = [issue for issue in report.issues if issue.code == "wardrobe_shortage"]
    unmet: list[UnmetRequirement] = []
    for issue in shortages:
        if issue.requirement_id is None:
            raise ValueError("A wardrobe shortage must identify its requirement")
        unmet.append(
            UnmetRequirement(
                requirement_id=issue.requirement_id, explanation=issue.message
            )
        )
    warnings = list(
        dict.fromkeys(
            [
                *state.warnings,
                *state.weather.warnings,
                *(issue.message for issue in report.issues),
                "Luggage fit and weight limits cannot be verified from bag types alone.",
            ]
        )
    )
    assumptions = list(dict.fromkeys([*state.assumptions, *state.draft.assumptions]))
    if state.draft.essentials:
        warnings.append(
            "Ownership of untracked essentials must be confirmed before packing."
        )
    result = PackingRecommendation(
        trip_id=state.trip_id,
        items=state.draft.items,
        essentials=state.draft.essentials,
        unmet_requirements=unmet,
        assumptions=assumptions,
        warnings=warnings,
        capacity_assessment="unknown",
        weather_missing_dates=state.weather.missing_dates,
    )
    partial = bool(unmet or state.weather.missing_dates or state.weather.warnings)
    return {
        "result": result,
        "status": "partial" if partial else "complete",
        "warnings": warnings,
        "assumptions": assumptions,
        "validation": report,
    }
