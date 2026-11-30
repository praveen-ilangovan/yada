# Changelog

## v0.1.0 (experimental)

The first public release of YADA, an investigation agent that answers questions about documents with cited
evidence. It is experimental: a research-grade command-line tool for developers, with known limitations
(`docs/agent-limitations.md`) and no compatibility guarantees.

- **Ingestion:**
  - Markdown, DOCX and PDF, parsed into one canonical tree of sections and blocks with source locations.
  - PDF layout detection with PP-DocLayoutV3, run locally.
- **Retrieval:** passages of about 512 tokens with local embeddings (Ollama) for semantic search, and SQLite FTS5
  for lexical search.
- **The agent:**
  - one agent with 21 tools for search, structure, reading, notes, coverage and its event log;
  - answers cite `S#` passage keys and ranges, checked against what the session showed;
  - sessions that resume and take follow-up questions;
  - the context workflow of ADR 0004: complete history, then curation, then compaction.
- **Models:**
  - Ollama, OpenAI Responses and OpenAI-compatible providers, configured by model profiles
    (`config/models/`).
  - There is no default model: `YADA_LLM_PROFILE` must be set.
- **Evaluation:** the v0.1 baseline.
  - 10 benchmark questions × 7 model configurations.
  - Scored by AI judges under the hybrid rubric (`eval/corpus/benchmark/evaluations/eval-2026-11-29/`).
- **Not distributed:** the benchmark's raw investigation logs and the packages' answers with their cited passages.
  They were removed from the tree and the history (`eval/corpus/benchmark/EXCLUDED.md`). Commit hashes from before
  the rewrite are mapped in `docs/history-rewrite-2026-11-30.md`.
- **Licence:** AGPL-3.0-only.

The tag `v0.1.0-pdf-extraction` marks an earlier internal milestone (PDF extraction) and is kept as history.
