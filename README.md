# YADA

YADA is an experimental **investigation agent for documents**. You give it a collection of documents and a question.
It searches, reads and navigates the documents as an investigation, and answers with citations to the exact passages
it was shown. YADA checks that every cited passage was actually shown to the model.

**Status: v0.1.0, experimental.** It is a research-grade, command-line tool for developers. Expect breaking changes,
rough edges and the limitations listed below. It is not production software.

## What it does

- **Ingests Markdown, DOCX and PDF** into one canonical tree of sections and content blocks, each block with its source
  location. PDF layout is detected locally with a vision model (PP-DocLayoutV3), so headers, footers and other page
  furniture are left out.
- **Indexes passages** (units of about 512 tokens) for semantic search, using local embeddings through Ollama, and for
  lexical search, using SQLite FTS5 with stemming.
- **Investigates a question** with one agent and 21 tools:
  - search;
  - document structure and navigation;
  - bounded reading;
  - a notebook;
  - a record of what it has read;
  - its own event log.
- **Answers with citations.** Passages are cited as session-scoped keys (`[S3]`, `[S3-S5]`). The answer is checked
  against what the session showed and marked `valid`, `partially_valid` or `unverifiable`, with warnings.
- **Keeps sessions.** Every model call and tool result is stored. An investigation that reaches its step limit, or is
  interrupted, can be resumed, and follow-up questions see the earlier turns.
- **Handles long contexts.** The full history is sent while it fits. When it does not, a local curator model selects
  from the event log, and deterministic compaction is the fallback (`docs/adr/0004-context-management-workflow.md`).
- **Is model-agnostic.** A model is a profile (`config/models/*.toml`), never a code path. Local models run through
  Ollama, hosted models through the OpenAI Responses API or any OpenAI-compatible Chat Completions service.

## Requirements

- macOS or Linux with Python ≥ 3.12.12 and [uv](https://docs.astral.sh/uv/). The setup below was verified on macOS
  only.
- [Ollama](https://ollama.com), running locally, for embeddings (always), for local models, and for the context
  curator.
- For hosted models: an OpenAI API key.
- Disk space for the models you pull (see [Evaluation](#evaluation-v01-baseline) for the sizes Ollama lists).

YADA has been evaluated on one machine (below). No minimum hardware has been established.

## Installation

```bash
git clone <repository-url> yada && cd yada
uv sync --locked --extra layout              # dependencies, including the PDF layout runtime
uv run alembic upgrade head                  # create the database (in ~/.local/share/yada by default)
ollama pull qwen3-embedding:0.6b             # the embedding model (about 0.6 GB)
```

The PDF layout model (PP-DocLayoutV3, about 132 MB, pinned revision) is never downloaded implicitly. Fetch it once:

```bash
uv run python -c "from yada.settings import Settings; from yada.providers.parsers.pdf.layout import download_model, model_directory; print(download_model(model_directory(Settings())))"
```

To ingest only Markdown and DOCX you can skip `--extra layout` and the layout model.

For development, `make install` does the same sync and migration and installs a pre-commit hook. Then use `make test`
and `make check` (ruff and mypy, which also needs the `layout` extra).

## Configuration

Settings are environment variables prefixed `YADA_`, or lines in a `.env` file in the repository root, which Git
ignores. Every setting is documented in `src/yada/settings.py`. The ones you need:

| Setting | Meaning |
|---|---|
| `YADA_LLM_PROFILE` | **Required to ask questions; there is no default.** A profile name in `config/models/` or a path to a `.toml` profile |
| `YADA_LLM_API_KEY` | The key for a hosted profile. Keep it in `.env` or the environment, never in a profile (profiles holding secrets are refused) |
| `YADA_DATA_DIR` | Where the database, documents and layout model live (default `~/.local/share/yada`) |
| `YADA_CURATOR_MODEL` | The local Ollama model that curates an overflowing context (default `gemma4:31b`) |

### Model profiles

The profiles shipped in `config/models/`. Their bounds are the safe operating limits YADA budgets every call within
(`config/models/README.md`).

| Profile | Provider | Model | Window / output | Reasoning |
|---|---|---|---|---|
| `qwen3.6-35b-a3b` | Ollama | `qwen3.6:35b-a3b` | 262,144 / 16,384 | model default |
| `gemma4-31b` | Ollama | `gemma4:31b` | 262,144 / 16,384 | model default |
| `qwen3.8-27b` | Ollama | `qwen3.8:27b` | 262,144 / 16,384 | model default |
| `gpt-oss-20b` | Ollama | `gpt-oss:20b` | 32,768 / 4,096 | model default (not in the v0.1 evaluation) |
| `gpt-6.2-astra` | OpenAI Responses | `gpt-6.2-astra` | 262,144 / 16,384 | high |
| `gpt-6.2-sol` | OpenAI Responses | `gpt-6.2-sol` | 262,144 / 16,384 | high |
| `gpt-5.6-luna` | OpenAI Responses | `gpt-5.6-luna` | 262,144 / 16,384 | high |
| `gpt-6-luna` | OpenAI Responses | `gpt-6-luna` | 262,144 / 16,384 | none |

**Local inference.** Pull the model:

```bash
ollama pull qwen3.8:27b
```

Then select its profile in `.env`:

```
YADA_LLM_PROFILE=qwen3.8-27b
```

YADA never downloads a model, and Ollama loads a local model with the profile's 262,144-token window.

**Hosted inference.** Put the key and a hosted profile in `.env`:

```
YADA_LLM_API_KEY=<your OpenAI API key>
YADA_LLM_PROFILE=gpt-6-luna
```

YADA reads one profile at a time, so switching between local and hosted means changing the `YADA_LLM_PROFILE` line.

Hosted modes send the passages the agent reads to the provider. Embeddings stay local, and so does curation.

**Cost.** YADA limits steps (8 model calls per run), not tokens or cost (AL-04), and each call re-sends the context.
The ten-question evaluation cost $0.07 to $2.99 per hosted model (below). One question in an earlier run cost $3.10.

**The curator.** By default the curator is `gemma4:31b`, a local model even when the investigator is hosted. Ollama
needs it pulled (`ollama pull gemma4:31b`, about 20 GB) for curation to run. It is contacted only when a context
overflows. If curation fails, the history is compacted instead, and the CLI says so. No call in the v0.1 evaluation
needed it.

## Usage

Ingest documents (each command prints the document's ID), make a collection of them, and ask:

```bash
uv run yada ingest eval/corpus/markdown/files/document-001.md           # the Requests README
uv run yada ingest eval/corpus/markdown/files/document-006.md           # FastAPI's "Request Body" tutorial
uv run yada collection create docs <document-id> <document-id>          # prints the collection ID
uv run yada ask -c <collection-id> "How does FastAPI declare a request body?"
```

- `yada ask` shows progress on stderr. The answer, its sources and the validation of its citations go to stdout, with
  the session ID.
- Follow up in the same session with `uv run yada ask -s <session-id> "..."`.
- A paused or interrupted investigation resumes with `uv run yada ask -s <session-id>`.

Other commands:

| Command | What it does |
|---|---|
| `yada search <collection-id> "<query>"` | Semantic search |
| `yada find <collection-id> "<words>"` | Lexical search, with `--phrase` or `--any` |
| `yada collection list` / `show` / `add` / `remove` / `delete` | Manage collections |
| `yada units`, `embed`, `embeddings`, `reindex` | Re-run or inspect ingestion's steps |

`uv run yada --help` and `<command> --help` give the details.

**What `valid` means.** Validation checks that every cited key names a passage the session showed the model. It does
not check that the passage supports the claim (AL-16). Read the cited sources.

## Evaluation (v0.1 baseline)

**All answer assessments in this repository were produced by AI models, not by people.** The judges were Claude
agents and, in the earlier evaluation, also GPT. The ground truth was drafted with AI assistance and is marked "draft
for review". Treat the scores as AI-judged measurements with the limits listed below.

### The benchmark

- **Documents:** nine born-digital PDFs, 4,046 pages, in two collections:
  - *Literature:* War and Peace, The Problems of Philosophy, On Liberty, Meditations, On the Origin of Species, The
    Federalist Papers.
  - *Reference:* the 9/11 Commission Report, RFC 9110, and Loper Bright v. Raimondo.
- **Questions:** 50, of which 10 have ground truth. Verbatim evidence quotes are checked against their PDF pages
  (`make benchmark-verify`).
- **Evaluated:** the ten questions with ground truth. Seven are analytical or cross-document, one is a factual control,
  and two are unanswerable or false-premise controls.
- **The PDFs are not in this repository** (`eval/corpus/benchmark/README.md`).
- **Not distributed either:** the raw investigation logs, and the evaluation packages' answers with their cited
  passages. Both reproduce the benchmark editions' text at length. They were removed from the whole Git history
  before release (`eval/corpus/benchmark/EXCLUDED.md`). The models' answers, the scores, timings, costs and the
  method are all here.

### Configurations

All seven ran under the same bounds:
- a 262,144-token window and 16,384 output tokens;
- 8 steps per run, up to 3 resumes;
- the curator `gemma4:31b`.

The plan is in `eval/corpus/benchmark/evaluations/eval-2026-11-29/PLAN.md`.

**Hardware** (the only machine measured):
- Apple M4 Max with 64 GB of unified memory, macOS;
- Ollama 0.34.3 for the local models;
- OpenAI's API for the hosted ones.

**Model sizes as Ollama lists them:**

| Model | Size |
|---|---|
| `qwen3.6:35b-a3b` | 22 GB |
| `gemma4:31b` | 20 GB |
| `qwen3.8:27b` | 17 GB |
| `qwen3-embedding:0.6b` | 639 MB |

These are not memory requirements.

### Results (measured, 2026-11-29)

70 investigations (10 questions × 7 configurations, one run each), all answered.

| Configuration | Quality (0–1) | Wall time, 10 questions | API cost, 10 questions |
|---|---|---|---|
| GPT-6.2 Astra (reasoning high) | 1.000 | 4.6 min | $2.99 |
| GPT-6.2 Sol (reasoning high) | 0.988 | 3.7 min | $0.93 |
| GPT-5.6 Luna (reasoning high) | 0.971 | 5.1 min | $0.14 |
| GPT-6 Luna (reasoning none) | 0.941 | 2.9 min | $0.07 |
| Qwen3.8 27B (local) | 0.904 | 89.5 min | none |
| Gemma 4 31B (local) | 0.855 | 44.9 min | none |
| Qwen3.6 35B-A3B (local) | 0.729 | 17.6 min | none |

**Quality** is under the hybrid rubric (`eval/corpus/benchmark/hybrid-rubric.md`), averaged over the ten questions.
Its dimensions are weighted: correctness 0.30, completeness 0.25, grounding 0.25, reasoning 0.15, clarity 0.05.

**How the scores were produced:**
- Answers were anonymised and shuffled before judging.
- The original assessment used five fresh Claude agents, one per pair of questions.
- For the baseline, citations were re-extracted after a citation-parsing fix (AL-21). Grounding was then re-scored by
  three further blind Claude agents for the 17 affected answers. All other scores are the original's.
- Method: `evaluations/eval-2026-11-29/hybrid-revised/README.md`. Full report: `evaluations/eval-2026-11-29/REPORT.md`.

**Limits of these results:**
- **Sample:** one run per question and configuration, and ten questions. Temperature and seed were not set.
- **Judges:**
  - AI only, and of the same model family as the assistant that prepared the evaluation packages.
  - One judge per item, so there is no agreement measure.
  - No human scored the v0.1 baseline.
- **Saturation:** the benchmark no longer separates the top two models.
- **Times** are from one machine, with the local models run one after another.
- **Costs** are priced from recorded token usage at the prices in `eval/corpus/benchmark/results/run-006-prices.json`.

## Known limitations

`docs/agent-limitations.md` tracks every known limitation with a stable ID. Among the open ones:
- Citations are checked for existence, not support (AL-16).
- Investigation depth is up to the model (AL-09).
- There are no token or cost limits (AL-04).
- The whole context is re-sent on every call (AL-05).
- PDF text keeps line-break hyphenation and some private-use glyph codes (AL-19, AL-22).
- Some passages are fragments (AL-23).

Other limits:
- A session is bound to one collection; this is by design.
- Compaction has never run with a model.
- Nothing has been evaluated on scanned documents.

## Documentation

| Where | What |
|---|---|
| `docs/adr/` | Architecture decisions: evidence identity and the answer contract, the context curator, the tool contract, the context workflow |
| `docs/tool-review/` | The review of each agent tool |
| `docs/product-decisions.md` | Locked product decisions |
| `docs/agent-limitations.md` | Known limitations |
| `config/models/README.md` | Model profiles and their bounds |
| `eval/corpus/*/README.md` | The evaluation corpora, their provenance and licences |
| `eval/corpus/benchmark/` | The benchmark, its evaluations and results (`EXCLUDED.md`: what is not distributed) |
| `docs/history-rewrite-2026-11-30.md` | Original and current commit hashes, for references written before the release |

## Licence

YADA is licensed under the **GNU Affero General Public License v3.0** (`LICENSE`).

- PyMuPDF, a core dependency, is AGPL-3.0 or commercially licensed.
- The other dependencies are under licences compatible with the AGPL-3.0: MIT, BSD, Apache-2.0, MPL-2.0, PSF and
  LGPL.
- The PP-DocLayoutV3 weights are Apache-2.0.

The documents in `eval/corpus/` keep their own licences and are not covered by YADA's; see each corpus's README.

## Acknowledgements

YADA was built with two AI collaborators:
- **Mike**, Anthropic's Claude (through Claude Code), who co-authored the code, documentation and evaluation tooling,
  prepared the evaluation packages and ran the agent judges;
- **Donna**, OpenAI's GPT, who judged the answers of the first hybrid evaluation.

Every commit in this repository was made with Claude as co-author. The evaluations here are AI-generated (see
[Evaluation](#evaluation-v01-baseline)).
