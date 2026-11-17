.PHONY: install check format test eval reports migrate downgrade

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

# Unit tests: small, controlled fixtures only; nothing under eval/corpus/.
test:
	uv run pytest

# Corpus evaluations (regression checks against eval/baselines/), independent of the unit tests.
eval:
	uv run python eval/evaluate_pdf_source.py

# Regenerate the corpus inspection reports in eval/reports/ (not tracked).
reports:
	uv run python eval/inspect_markdown_blocks.py
	uv run python eval/inspect_docx_blocks.py
	uv run python eval/inspect_pdf_blocks.py

# Database migrations, applied to the database in YADA's settings.
migrate:
	uv run alembic upgrade head

downgrade:
	uv run alembic downgrade -1
