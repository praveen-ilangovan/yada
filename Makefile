.PHONY: install check format test migrate downgrade

# Development setup: locked dependencies, the pre-commit hook and the database. Safe to re-run.
install:
	uv sync --locked
	uv run pre-commit install
	$(MAKE) migrate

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

# Database migrations, applied to the database in YADA's settings.
migrate:
	uv run alembic upgrade head

downgrade:
	uv run alembic downgrade -1
