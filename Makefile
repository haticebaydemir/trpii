.PHONY: install test lint bench
install:
	uv sync --group dev
	uv run pre-commit install
test:
	uv run pytest -q
lint:
	uv run ruff check . && uv run ruff format --check . && uv run mypy
bench:
	@echo "benchmark not implemented yet"
