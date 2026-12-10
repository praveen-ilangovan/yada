# Changelog

## v0.2.0 (experimental)

The web application, in development, and the analysis it shows. Besides the command line, YADA can now be used in a
browser on the same library: documents and collections, sessions that analyse a collection, and the evidence behind
each answer. It is still experimental: research-grade, with known limitations (`docs/agent-limitations.md`) and no
compatibility guarantees. The API is `/api/v1`.

- **The web application** (`app/`, with its API client in `packages/core/`; `make app`):
  - a Library of documents and collections, with uploads by browsing or dropping files, processing status and retry;
    every library has a default collection that documents join as they become ready;
  - sessions: a question per turn with the analyser and curator chosen for it, follow-ups, stop and resume;
  - the analysis as it runs (each step, the current phase and the elapsed time) and, for each answer, its details:
    an overview, the runs and the models that took part, the activity, what was presented, and the sources with
    their citation validation;
  - an evidence viewer that highlights a cited source in its PDF, DOCX or Markdown document;
  - a design system: tokens, the Graphite palette, and typography in four roles with self-hosted fonts
    (`docs/design/`).
- **The API** (FastAPI): documents, collections and sessions, paged and searchable by name; questions and resumes
  as jobs for a worker (`yada worker`), followed from a cursor, with each running job's current phase.
- **Sessions:** each run records the configuration it was built with; a resume keeps the recorded models or the
  ones a person substitutes; a turn's analysis in detail, derived from its log.
- **Documents:** the original's hash and size and what produced each parse are recorded; a document's own metadata,
  page count, block regions on the page and section headings are stored.
- **The CLI:** `yada ask` on an interactive terminal follows the analysis live and renders the answer, its Overview
  and its sources in the web app's terms; redirected output is unchanged.
- **Models:** a profile may declare its curator configuration and names who provides it.
- **Known issue:** a PDF heading that begins with an emoji the layout model takes for an image can be lost, its text
  attributed to the section before it (`docs/known-issues.md`).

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
