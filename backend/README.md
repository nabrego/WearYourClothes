uv run ruff check --fix to lint the backend
uv run alembic revision --autogenerate -m "message" to create migration script
uv run alembic upgrade head to run the migration script
uv run python -m src.jobs.worker to run the worker
