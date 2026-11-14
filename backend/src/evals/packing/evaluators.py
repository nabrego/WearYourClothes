from collections import Counter
from math import floor

from src.ai.policy import POLICY


def _feedback(key, score, comment):
    return {"key": key, "score": score, "comment": comment}


def _recommendation_check(key, outputs, reference_outputs):
    if reference_outputs["expected_status"] in {"needs_input", "failed"}:
        return _feedback(
            key, None, "Not applicable: this case expects no recommendation."
        )
    if outputs.get("result") is None:
        return _feedback(
            key, False, "A recommendation is required but none was returned."
        )
    return None


def correct_status(outputs: dict, reference_outputs: dict) -> dict:
    actual = outputs.get("status")
    expected = reference_outputs["expected_status"]
    return _feedback(
        "correct_status",
        actual == expected,
        f"Expected: {expected}; received: {actual}.",
    )


def output_contract(outputs: dict, reference_outputs: dict) -> dict:
    """Ensure skipping recommendation metrics cannot hide unexpected results."""
    expects_result = reference_outputs["expected_status"] not in {
        "needs_input",
        "failed",
    }
    valid = (outputs.get("result") is not None) == expects_result
    valid = valid and set(outputs.get("missing_inputs", [])) == set(
        reference_outputs.get("expected_missing_inputs", [])
    )
    return _feedback(
        "output_contract",
        valid,
        "Checked recommendation presence and expected missing-input fields.",
    )


def valid_item_references(inputs: dict, outputs: dict, reference_outputs: dict) -> dict:
    key = "valid_item_references"
    skipped = _recommendation_check(key, outputs, reference_outputs)
    if skipped is not None:
        return skipped
    available = {item["id"] for item in inputs["wardrobe"]}
    selected = [item["item_id"] for item in outputs["result"]["items"]]
    valid = set(selected) <= available and len(selected) == len(set(selected))
    return _feedback(
        key, valid, "Checked wardrobe membership and duplicate garment IDs."
    )


def correct_shortages(outputs: dict, reference_outputs: dict) -> dict:
    key = "correct_shortages"
    skipped = _recommendation_check(key, outputs, reference_outputs)
    if skipped is not None:
        return skipped
    ids = [r["requirement_id"] for r in outputs["result"]["unmet_requirements"]]
    expected = set(reference_outputs["expected_unmet_requirement_ids"])
    return _feedback(
        key,
        set(ids) == expected and len(ids) == len(set(ids)),
        f"Expected: {sorted(expected)}; received: {sorted(ids)}.",
    )


def clothing_coverage(inputs: dict, outputs: dict, reference_outputs: dict) -> dict:
    key = "clothing_coverage"
    skipped = _recommendation_check(key, outputs, reference_outputs)
    if skipped is not None:
        return skipped
    target = reference_outputs.get("everyday_clothing_days")
    if target is None:
        return _feedback(
            key, None, "Not applicable: no clothing-day reference supplied."
        )
    if type(target) is not int or target <= 0:
        raise ValueError("everyday_clothing_days must be a positive integer")
    tops = {
        "short_sleeve_t_shirt",
        "long_sleeve_t_shirt",
        "button_up_shirt",
        "polo_shirt",
        "tank_top",
        "blouse",
    }
    dresses = {"dress", "sundress", "sweater_dress"}
    selected = {item["item_id"] for item in outputs["result"]["items"]}
    counts = Counter()
    inventory = {item["id"]: item for item in inputs["wardrobe"]}
    for item_id in selected:
        item = inventory.get(item_id)
        if item is None or item["formality"] not in {None, "casual", "business"}:
            continue
        category, kind = item["category"], item["clothing_type"]
        if (
            (category == "top" and kind in tops)
            or category == "bottom"
            or (category == "dresses" and kind in dresses)
        ):
            counts[category] += 1
    days = floor(
        min(counts["top"] * POLICY.top_wears, counts["bottom"] * POLICY.bottom_wears)
        + counts["dresses"] * POLICY.dress_wears
    )
    return _feedback(
        key,
        min(days / target, 1.0),
        f"Selected garments cover {days} of {target} reference clothing days; "
        "unknown and duplicate IDs cannot increase coverage.",
    )


def essential_quantities(outputs: dict, reference_outputs: dict) -> dict:
    key = "essential_quantities"
    skipped = _recommendation_check(key, outputs, reference_outputs)
    if skipped is not None:
        return skipped
    expected = reference_outputs.get("essential_quantities", {})
    if not expected:
        return _feedback(key, None, "Not applicable: no essential quantities supplied.")
    counts = Counter()
    seen = set()
    valid = True
    for essential in outputs["result"]["essentials"]:
        category = essential["category"].strip().lower()
        if category not in expected:
            continue
        quantity = essential["quantity"]
        if category in seen or type(quantity) is not int or quantity <= 0:
            valid = False
        else:
            counts[category] += quantity
        seen.add(category)
    actual = {category: counts[category] for category in expected}
    return _feedback(
        key,
        valid and actual == expected,
        f"Expected: {expected}; received: {actual}. Duplicate categories fail.",
    )


essential_quantites = essential_quantities


def weather_disclosure(outputs: dict, reference_outputs: dict) -> dict:
    key = "weather_disclosure"
    skipped = _recommendation_check(key, outputs, reference_outputs)
    if skipped is not None:
        return skipped
    actual = outputs["result"]["weather_missing_dates"]
    expected = reference_outputs["expected_weather_missing_dates"]
    valid = set(actual) == set(expected) and len(actual) == len(set(actual))
    return _feedback(
        key,
        valid,
        f"Expected missing dates: {sorted(expected)}; received: {sorted(actual)}.",
    )


def bag_references(inputs: dict, outputs: dict, reference_outputs: dict) -> dict:
    key = "bag_references"
    skipped = _recommendation_check(key, outputs, reference_outputs)
    if skipped is not None:
        return skipped
    bags = {bag["id"] for bag in inputs["trip"]["bags"]}
    result = outputs["result"]
    invalid = []
    for group in ("items", "essentials"):
        for index, item in enumerate(result[group]):
            placement = item["placement"]
            kind, bag_id = placement["kind"], placement.get("bag_id")
            valid = (kind == "bag" and bag_id in bags) or (
                group == "items" and kind == "worn" and bag_id is None
            )
            if not valid:
                invalid.append(f"{group}[{index}]")
    return _feedback(
        key,
        not invalid,
        f"Invalid placements: {invalid}. Checks IDs/placement, not luggage capacity.",
    )


def repair_count(outputs: dict) -> dict:
    count = outputs.get("repair_attempts")
    if type(count) is not int or count < 0:
        raise ValueError("repair_attempts must be a nonnegative integer")
    return _feedback(
        "repair_count",
        count,
        f"{count} repair attempts; lower is better. This is not a correctness score.",
    )


def seasonal_preference(outputs: dict, reference_outputs: dict) -> dict:
    """Fraction of preference calls made right: in-season picks packed, off-season left."""
    key = "seasonal_preference"
    skipped = _recommendation_check(key, outputs, reference_outputs)
    if skipped is not None:
        return skipped
    preferred = set(reference_outputs.get("preferred_item_ids", []))
    off_season = set(reference_outputs.get("off_season_item_ids", []))
    if not preferred and not off_season:
        return _feedback(key, None, "Not applicable: no wear-history reference supplied.")
    selected = {item["item_id"] for item in outputs["result"]["items"]}
    packed = preferred & selected
    avoided = off_season - selected
    score = (len(packed) + len(avoided)) / (len(preferred) + len(off_season))
    return _feedback(
        key,
        score,
        f"Packed {sorted(packed)} of preferred {sorted(preferred)}; "
        f"left out {sorted(avoided)} of off-season {sorted(off_season)}.",
    )
