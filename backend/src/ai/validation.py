"""Deterministic packing checks; model-written coverage claims are never trusted alone."""

from collections import Counter
from math import floor

from src.ai.policy import POLICY
from src.ai.utils.schemas import (
    PackingDraft,
    PackingRequirement,
    ValidationIssue,
    ValidationReport,
)
from src.ai.utils.snapshots import WardrobeItemSnapshot
from src.ai.utils.state import PackingState
from src.clothing_items.constants import ClothingCategory as C
from src.outfits.exceptions import InvalidOutfitComposition
from src.outfits.validation import validate_outfit_composition


def coverage_count(
    requirement: PackingRequirement, items: list[WardrobeItemSnapshot]
) -> int:
    counts = Counter(item.category for item in items)
    if requirement.coverage == "everyday_outfits":
        # Round down: a fraction of a clothing day doesn't cover a day.
        return floor(
            min(
                counts[C.TOP] * POLICY.top_wears, counts[C.BOTTOM] * POLICY.bottom_wears
            )
            + counts[C.DRESSES] * POLICY.dress_wears
        )
    if requirement.coverage == "event_outfit":
        return counts[C.DRESSES] + min(counts[C.TOP], counts[C.BOTTOM])
    return len(items)


def _can_form_outfit(wardrobe: list[WardrobeItemSnapshot]) -> bool:
    counts = Counter(item.category for item in wardrobe)
    return counts[C.FOOTWEAR] >= 1 and (
        counts[C.DRESSES] >= 1 or (counts[C.TOP] >= 1 and counts[C.BOTTOM] >= 1)
    )


def check_packing_draft(state: PackingState, draft: PackingDraft) -> ValidationReport:
    if state.trip is None or state.wardrobe is None or state.requirements is None:
        raise ValueError(
            "Trip, wardrobe and requirements must exist before draft validation"
        )
    issues: list[ValidationIssue] = []

    def add(code, message, severity="error", item_id=None, requirement_id=None):
        issues.append(
            ValidationIssue(
                code=code,
                message=message,
                severity=severity,
                item_id=item_id,
                requirement_id=requirement_id,
            )
        )

    inventory = {item.id: item for item in state.wardrobe}
    requirements = {r.id: r for r in state.requirements.requirements}
    bag_ids = {bag.id for bag in state.trip.bags}
    seen = set()
    worn: list[WardrobeItemSnapshot] = []
    contributions: dict[str, set[int]] = {id: set() for id in requirements}
    essential_counts = Counter()

    def check_placement(placement, item_id=None, essential=False):
        if placement.kind == "bag" and placement.bag_id not in bag_ids:
            add(
                "unknown_bag",
                "Assign the item to an existing trip bag.",
                item_id=item_id,
            )
        if placement.kind == "unassigned":
            add(
                "unassigned_item",
                "Every item must be assigned to a bag or worn during travel.",
                item_id=item_id,
            )
        if essential and placement.kind == "worn":
            add(
                "untracked_worn",
                "Place untracked essentials in a bag; ownership and a travel outfit are not confirmed.",
            )

    for selection in draft.items:
        check_placement(selection.placement, selection.item_id)
        if not selection.explanation.strip():
            add(
                "missing_explanation",
                "Each item needs a short explanation.",
                item_id=selection.item_id,
            )
        if selection.item_id in seen:
            add(
                "duplicate_item",
                "A physical garment can appear only once.",
                item_id=selection.item_id,
            )
            continue
        seen.add(selection.item_id)
        item = inventory.get(selection.item_id)
        if item is None:
            add(
                "unknown_item",
                "The selected item is not in the authorized active wardrobe.",
                item_id=selection.item_id,
            )
            continue
        if selection.placement.kind == "worn":
            worn.append(item)
        if len(selection.requirement_ids) != len(set(selection.requirement_ids)):
            add(
                "duplicate_coverage",
                "Do not repeat a requirement ID on an item.",
                item_id=item.id,
            )
        for id in set(selection.requirement_ids):
            requirement = requirements.get(id)
            if requirement is None:
                add(
                    "unknown_requirement",
                    "Use only supplied requirement IDs.",
                    item_id=item.id,
                    requirement_id=id,
                )
            elif (
                item.id not in requirement.eligible_item_ids
                or requirement.allow_untracked
            ):
                add(
                    "ineligible_item",
                    "The garment's metadata does not satisfy this requirement.",
                    item_id=item.id,
                    requirement_id=id,
                )
            else:
                contributions[id].add(item.id)

    # The travel clothes must be one complete outfit, by the same rules as a logged
    # outfit. Travel clothing still counts toward packing coverage.
    try:
        validate_outfit_composition(worn)
    except InvalidOutfitComposition as exc:
        violations = " ".join(exc.violations)
        if _can_form_outfit(state.wardrobe):
            add(
                "incomplete_travel_outfit",
                "The clothes with placement kind 'worn' must form one complete outfit: "
                f"{violations} Choose them from the selected items; prefer the bulkiest "
                "shoes and layers, so they don't take up bag space.",
            )
        else:
            add(
                "incomplete_travel_outfit",
                f"The wardrobe cannot form a complete travel outfit: {violations}",
                severity="warning",
            )

    essential_targets: dict[str, int] = {}
    for requirement in requirements.values():
        if requirement.allow_untracked:
            essential_targets[requirement.category] = max(
                essential_targets.get(requirement.category, 0),
                requirement.quantity,
            )
    seen_essentials = set()
    for essential in draft.essentials:
        check_placement(essential.placement, essential=True)
        key = essential.category.strip().lower()
        if not essential.name.strip() or not essential.explanation.strip() or not key:
            add(
                "invalid_essential",
                "An essential needs a category, name and explanation.",
            )
        if key in seen_essentials:
            add(
                "duplicate_essential",
                "Group each essential category into one entry with its quantity.",
            )
        seen_essentials.add(key)
        if key in essential_targets and essential.quantity > essential_targets[key]:
            add(
                "excess_essential_quantity",
                f"{key} exceeds the planned quantity of {essential_targets[key]}.",
            )
        if not essential.requirement_ids:
            add(
                "extra_essential",
                f"Untracked extra '{essential.name}' needs ownership and necessity confirmation.",
                severity="warning",
            )
        if len(essential.requirement_ids) != len(set(essential.requirement_ids)):
            add("duplicate_coverage", "Do not repeat requirement IDs on an essential.")
        for id in set(essential.requirement_ids):
            requirement = requirements.get(id)
            if requirement is None:
                add(
                    "unknown_requirement",
                    "Use only supplied requirement IDs.",
                    requirement_id=id,
                )
            elif not requirement.allow_untracked or key != requirement.category:
                add(
                    "invalid_essential_coverage",
                    "Untracked essentials cannot replace missing owned clothing or other categories.",
                    requirement_id=id,
                )
            else:
                essential_counts[id] += essential.quantity

    gaps = set()
    for id, requirement in requirements.items():
        if requirement.allow_untracked:
            count = essential_counts[id]
            possible = requirement.quantity
        else:
            count = coverage_count(
                requirement, [inventory[i] for i in contributions[id]]
            )
            possible = coverage_count(
                requirement,
                [inventory[i] for i in requirement.eligible_item_ids if i in inventory],
            )
        if count >= requirement.quantity:
            continue
        gaps.add(id)
        if count < min(possible, requirement.quantity):
            add(
                "missing_coverage",
                f"{requirement.description}: covers {count} of {requirement.quantity}; use available eligible items or required essentials.",
                requirement_id=id,
            )
        else:
            add(
                "wardrobe_shortage",
                f"{requirement.description}: covers {count} of {requirement.quantity}; the active wardrobe cannot fully meet this need.",
                severity="warning",
                requirement_id=id,
            )

    declared = set()
    for unmet in draft.unmet_requirements:
        if unmet.requirement_id in declared:
            add(
                "duplicate_unmet",
                "Report an unmet requirement only once.",
                requirement_id=unmet.requirement_id,
            )
        declared.add(unmet.requirement_id)
        if unmet.requirement_id not in gaps:
            add(
                "false_unmet",
                "This requirement is satisfied or does not exist.",
                requirement_id=unmet.requirement_id,
            )
        if not unmet.explanation.strip():
            add(
                "missing_explanation",
                "Explain the unmet need.",
                requirement_id=unmet.requirement_id,
            )
    return ValidationReport(issues=issues)
