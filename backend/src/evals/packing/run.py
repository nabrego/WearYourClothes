import asyncio

from langsmith import Client

from src.evals.config import eval_settings
from src.evals.packing.evaluators import (
    bag_references,
    clothing_coverage,
    correct_shortages,
    correct_status,
    essential_quantities,
    output_contract,
    repair_count,
    seasonal_preference,
    valid_item_references,
    weather_disclosure,
)
from src.evals.packing.target import packing_target


async def main():
    client = Client(
        api_key=eval_settings.langsmith_api_key.get_secret_value(),
        api_url=eval_settings.langsmith_endpoint,
    )

    await client.aevaluate(
        packing_target,
        data="packing-baseline-v2",
        evaluators=[
            correct_status,
            valid_item_references,
            correct_shortages,
            output_contract,
            clothing_coverage,
            essential_quantities,
            weather_disclosure,
            bag_references,
            seasonal_preference,
            repair_count,
        ],
        experiment_prefix="packing-baseline",
        max_concurrency=1,
        num_repetitions=1,
        metadata={
            "dataset_version": "v2",
            "policy_version": "v1",
        },
    )


if __name__ == "__main__":
    asyncio.run(main())
