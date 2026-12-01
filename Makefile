.PHONY: app app-check app-types install check format test eval eval-layout eval-reconciliation eval-sections eval-documents eval-traversal eval-content units embeddings llm-smoke agent-sessions benchmark-setup benchmark-verify reports migrate downgrade

# Launch the YADA application: the API (http://127.0.0.1:8174), the worker and the web app (http://localhost:5174/),
# stopped together with Ctrl-C (scripts/run_app.py). Installs the workspace's locked JavaScript dependencies (pnpm
# through Corepack, pinned in package.json) and migrates the database first. Each port is fixed: a taken port stops
# everything.
app:
	pnpm install --frozen-lockfile
	uv run alembic upgrade head
	uv run python scripts/run_app.py

# The web app's and @yada/core's checks: lint, type check and tests (Vitest).
app-check:
	pnpm -r lint
	pnpm --filter @yada/core typecheck
	pnpm -r test
	pnpm --filter yada-app build

# Regenerate @yada/core's API types from the API's OpenAPI schema (after changing the API).
app-types:
	pnpm generate:types

# Development setup: locked dependencies (with the PDF layout runtime, which mypy and the PDF evaluations need), the
# pre-commit hook and the database. Safe to re-run.
install:
	uv sync --locked --extra layout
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

# Layout detection over the PDF corpus (PP-DocLayoutV3): needs the `layout` extra and the model weights,
# and takes about 20 minutes on CPU. Also writes eval/reports/pdf-layout-inspection.md.
eval-layout:
	uv run --extra layout python eval/evaluate_pdf_layout.py

# Reconciliation of source text with layout regions (tagging and composites) over the PDF corpus, compared
# with the approved research output: runs the layout model, so also about 20 minutes. Add
# ARGS=--research-regions for a quick check of the rules on the research's stored predictions.
eval-reconciliation:
	uv run --extra layout python eval/evaluate_pdf_reconciliation.py $(ARGS)

# E+ section discovery and hierarchy over the PDF corpus, compared with the approved research output where it
# exists (ACL, NIST, Privacy Act, Acts). Runs the layout model too; ARGS=--research-regions for a quick check.
eval-sections:
	uv run --extra layout python eval/evaluate_pdf_sections.py $(ARGS)

# The canonical document trees (sections and content blocks, furniture left out) over the PDF corpus: checks
# the tree's guarantees and that reconciliation and E+ are unchanged. Runs the layout model; ARGS=--research-regions.
eval-documents:
	uv run --extra layout python eval/evaluate_pdf_documents.py $(ARGS)

# DocumentService.walk and get_block over the Markdown, DOCX and PDF corpora (PDF from the stored research
# regions; ARGS=--model runs the layout model instead).
eval-traversal:
	uv run --extra layout python eval/evaluate_traversal.py $(ARGS)

# Markdown content retrieval: exact source text for every retrievable block.
eval-content:
	uv run python eval/evaluate_content.py

# FEUs (embedding units) over the Markdown, DOCX and PDF corpora at the default 512-token budget (ARGS="--budgets 512 256"
# to compare), validating provenance, coverage, section boundaries, identity and pages; writes eval/reports/units-inspection.md and every document's units (PDF from the stored research regions).
units:
	uv run --extra layout python eval/inspect_units.py $(ARGS)

# Embed every corpus document's FEUs with the configured provider and model (which must be running and have the
# model: nothing is downloaded), checking every unit is embedded once with a valid vector, all under one spec.
embeddings:
	uv run --extra layout python eval/embed_corpus.py $(ARGS)

# Live smoke test of the model profile selected with YADA_LLM_PROFILE (required; its model must be available):
# identity, a plain answer, tool-call round trips and an output limit.
llm-smoke:
	uv run python eval/llm_smoke.py

# Live evaluation of agent sessions through `yada ask` processes: a fresh library of four Markdown documents,
# four turns with Ctrl-C interruptions and resumption, checked against the stored session log. Needs the
# configured embedding provider (default: Ollama with qwen3-embedding:0.6b) and a profile selected with YADA_LLM_PROFILE.
agent-sessions:
	uv run python eval/agent_sessions.py $(ARGS)

# Set up the retrieval benchmark: ingest the nine PDFs of eval/corpus/benchmark (which must be in its files/: see its
# README) into ~/.local/share/yada-benchmark, and create the literature and reference collections. Repeatable: only
# what is left is done (ARGS=--fresh starts over). About an hour on CPU (layout analysis). Writes eval/reports/benchmark-setup.md.
benchmark-setup:
	uv run --extra layout python eval/setup_benchmark.py $(ARGS)

# Check the benchmark's ground truth against the original PDFs (every quote on its stated page), independently of YADA.
benchmark-verify:
	uv run python eval/verify_ground_truth.py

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
