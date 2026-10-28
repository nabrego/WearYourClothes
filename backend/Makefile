.PHONY: evals upload-dataset

# Run from backend so Python can resolve the src package.
evals:
	.venv/bin/python -m src.evals.packing.run

upload-dataset:
	.venv/bin/python -m src.evals.packing.dataset
