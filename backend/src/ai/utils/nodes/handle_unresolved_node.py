from src.ai.utils.state import PackingState


def handle_unresolved_node(state: PackingState):
    if state.validation is None:
        raise ValueError("Validation must run before handling an unresolved draft")
    errors = [
        issue.message for issue in state.validation.issues if issue.severity == "error"
    ]
    return {
        "status": "failed",
        "result": None,
        "warnings": list(
            dict.fromkeys(
                [
                    *state.warnings,
                    "A valid packing recommendation could not be generated.",
                    *errors,
                ]
            )
        ),
    }
