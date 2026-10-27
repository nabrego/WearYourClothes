from langgraph.stream.run_stream import asyncio
from langsmith import Client

from src.evals.packing.evaluators import (
    correct_shortages,
    correct_status,
    valid_item_references,
)
from src.evals.packing.target import packing_target


async def main():
    client = Client()

    await client.aevaluate(
        packing_target,
        data="packing-baseline-v1",
        evaluators=[
            correct_status,
            valid_item_references,
            correct_shortages,
        ],
        experiment_prefix="packing-baseline",
        max_concurrency=1,
        num_repetitions=1,
        metadata={
            "dataset_version": "v1",
            "policy_version": "v1",
        },
    )

if __name__ == "__main__":
    asyncio.run(main())
