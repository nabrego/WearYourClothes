from pydantic import ValidationError

from src.ai.utils.schemas import PackingDraft, ValidationIssue, ValidationReport
from src.ai.utils.state import PackingState
from src.ai.validation import check_packing_draft


def validate_draft_node(state: PackingState):
    if state.draft is None:
        return {
            "validation": ValidationReport(
                issues=[
                    ValidationIssue(
                        code="missing_draft",
                        message="The model did not return a usable structured packing draft.",
                        severity="error",
                    )
                ]
            )
        }
    try:
        draft = PackingDraft.model_validate(state.draft.model_dump())
    except ValidationError:
        return {
            "draft": None,
            "validation": ValidationReport(
                issues=[
                    ValidationIssue(
                        code="invalid_draft_schema",
                        message="The draft does not conform to the required schema.",
                        severity="error",
                    )
                ]
            ),
        }
    return {"validation": check_packing_draft(state, draft)}
