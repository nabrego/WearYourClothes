from pathlib import Path

from langsmith import Client
from pydantic import ValidationError

from src.evals.packing.schemas import PackingEvalCase


def load_cases() -> list[PackingEvalCase]:
    cases_dir = Path(__file__).resolve().parent / "cases"
    paths = sorted(cases_dir.glob("*.json"))

    if not paths:
        raise ValueError(f"No evaluation cases found in {cases_dir}.")

    cases: list[PackingEvalCase] = []
    seen_ids: set[int] = set()

    for path in paths:
        try:
            case = PackingEvalCase.model_validate_json(
                path.read_text(encoding="utf-8")
            )
        except ValidationError as exc:
            raise ValueError(
                f"Invalid evaluation case in {path.name}:\n{exc}."
            ) from exc

        if case.case_id in seen_ids:
            raise ValueError(
                f"Duplicate case id {case.case_id} in {path.name}."
            )

        seen_ids.add(case.case_id)
        cases.append(case)

    return cases

def upload_dataset(client: Client, cases: list[PackingEvalCase], dataset_name: str) -> str:
    cases = load_cases()

    if not cases:
        raise ValueError("Cannot publish an empty evaluation dataset.")

    dataset = client.create_dataset(
        dataset_name=dataset_name,
        description="Packing agent evaluation dataset.",
    )

    client.create_examples(
        dataset_id=dataset.id,
        examples=[
            {
                "inputs": case.inputs.model_dump(mode="json"),
                "outputs": case.reference_output.model_dump(mode="json"),
                "metadata": {
                    "case_id": case.case_id,
                    "description": case.description,
                },
            }
            for case in cases
        ],
    )

    version = client.read_dataset_version(
        dataset_id=dataset.id,
        tag="latest",
    )

    client.update_dataset_tag(
        dataset_id=dataset.id,
        as_of=version.as_of,
        tag="v1",
    )

    return dataset_name
