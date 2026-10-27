def correct_status(
    outputs: dict,
    reference_outputs: dict,
) -> dict:
    actual = outputs.get("status")
    expected = reference_outputs.get("expected_status")

    return {
        "key": "correct_status",
        "score": actual == expected,
        "comment": f"Expected: {expected}; received: {actual}."
    }

def valid_item_references(
    inputs: dict,
    outputs: dict,
    reference_outputs: dict,
) -> dict:
    expected_status = reference_outputs["expected_status"]

    if expected_status in {"needs_input", "failed"}:
        return {
            "key": "valid_item_references",
            "score": False,
            "comment": "Not applicable: this case expects no recommendation.",
        }

    result = outputs.get("result")

    if result is None:
        return {
            "key": "valid_item_references",
            "score": False,
            "comment": "A recommendation is required but none was returned.",
        }

    available_ids = {item["id"] for item in inputs["wardrobe"]}
    selected_ids = [item["item_id"] for item in outputs["result"]["items"]]

    valid = (
        all(item_id in available_ids for item_id in selected_ids)
        and len(selected_ids) == len(set(selected_ids))
    )

    return {
        "key": "valid_item_references",
        "score": valid,
        "comment": "Checked wardrobe membership and duplicate clothing item IDs."
    }

def correct_shortages(
    outputs: dict,
    reference_outputs: dict,
) -> dict:
    result = outputs.get("result")

    if result is None:
        return {
            "key": "correct_shortages",
            "score": False,
            "comment": "A recommendation is required but none was returned."
        }

    actual = {requirement["requirement_id"] for requirement in outputs["result"]["unmet_requirements"]}
    expected = {requirement for requirement in reference_outputs["expected_unmet_requirement_ids"]}

    return {
        "key": "correct_shortages",
        "score": actual == expected,
        "comment": f"Expected: {actual}; received: {actual}."
    }

def clothing_coverage(

):
    raise NotImplementedError

def essential_quantites(

):
    raise NotImplementedError

def weather_disclosure(

):
    raise NotImplementedError

def bag_references(

):
    raise NotImplementedError

def repair_count(

):
    raise NotADirectoryError
