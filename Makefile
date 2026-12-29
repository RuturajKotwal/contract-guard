.PHONY: sync lock-check lint typecheck test smoke check

sync:
	uv sync --locked

lock-check:
	uv lock --check

lint:
	uv run --locked ruff check .
	uv run --locked ruff format --check .

typecheck:
	uv run --locked mypy

test:
	PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --locked python -m pytest

smoke:
	PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --locked python -m pytest -v tests/integration/test_fixture_matrix.py

check: lock-check lint typecheck test
