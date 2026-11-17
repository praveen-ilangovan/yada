.PHONY: check format test

# Lint, formatting and type checks. Also run by the pre-commit hook.
check:
	uv run ruff check
	uv run ruff format --check
	uv run mypy

# Apply formatting and safe lint fixes.
format:
	uv run ruff format
	uv run ruff check --fix

test:
	uv run pytest
