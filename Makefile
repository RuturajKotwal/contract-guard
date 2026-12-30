.PHONY: sync tools runner-image lock-check lint typecheck test smoke verify-smoke analyze check

OASDIFF ?= $(abspath artifacts/tools/oasdiff)
export OASDIFF

sync:
	uv sync --locked

tools:
	sh scripts/install-oasdiff.sh

runner-image:
	sh scripts/build-runner.sh

lock-check:
	uv lock --check

lint:
	uv run --locked ruff check .
	uv run --locked ruff format --check .

typecheck:
	uv run --locked mypy

test:
	CONTRACTGUARD_LIVE_KILL_SWITCH=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --locked python -m pytest --ignore=tests/docker

smoke:
	CONTRACTGUARD_LIVE_KILL_SWITCH=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --locked python -m pytest -v tests/integration/test_fixture_matrix.py

verify-smoke:
	CONTRACTGUARD_LIVE_KILL_SWITCH=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --locked python -m pytest -v tests/docker

analyze:
	@PYTHONPATH=src uv run --locked python -m contractguard analyze

check: lock-check lint typecheck test
