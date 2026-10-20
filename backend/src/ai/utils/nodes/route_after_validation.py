from typing import Literal

from src.ai.utils.state import PackingState

MAX_REPAIR_ATTEMPTS = 2


def route_after_validation(
    state: PackingState,
) -> Literal["finalize_draft", "repair_draft", "handle_unresolved"]:
    if state.validation is None:
        raise ValueError("Validation must run before routing.")

    if state.status == "failed":
        return "handle_unresolved"

    if state.validation.is_valid:
        return "finalize_draft"

    if state.repair_attempts < MAX_REPAIR_ATTEMPTS:
        return "repair_draft"

    return "handle_unresolved"
