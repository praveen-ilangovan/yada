# YADA

**Yet Another Document Analyser**

Not all questions about documents require the same approach. Finding a particular fact, understanding how a character evolves throughout a novel and identifying contradictions across hundreds of pages are fundamentally different tasks.

YADA is an experimental investigation agent that explores this distinction. Rather than prescribing a retrieval strategy, it gives language models the capabilities to search, read, navigate and investigate documents, allowing the model to determine how those capabilities should be used.

As the name suggests, YADA is not an attempt to reinvent document analysis. It is an engineering exploration of building such a system from scratch, understanding the challenges involved and investigating how much can be achieved with language models running locally on a personal computer.

**Current release: v0.2.0**

YADA is currently a developer-oriented command-line application, with a web application in development. It supports fully local execution and hosted language models through APIs. Expect rough edges, breaking changes and limitations. It is an experimental project, not production software.

## What YADA Does

- Ingests PDF, DOCX and Markdown documents into a common hierarchical representation.
- Organises documents into collections for investigation.
- Supports semantic and lexical search using structure-aware retrieval units.
- Gives language models tools to search, read and navigate documents, maintain notes and examine their reading coverage.
- Produces answers with citations to the original source material.
- Maintains a persistent investigation history, supporting follow-up questions and resumable investigations.
- Manages context through a dedicated local curator when necessary.
- Supports local and hosted language models through a single model-agnostic investigation harness.

## Architecture

### Document Representation

YADA represents documents independently of their original file formats using what we rather grandly call a **Type-Agnostic Structural Hierarchy with Typed Content Blocks**.

The hierarchy represents the logical structure and containment relationships within a document without imposing predefined structural levels. Individual content blocks retain their specific types, such as text, tables, illustrations and code, alongside their original source locations.

For PDFs, YADA combines conventional text extraction using PyMuPDF with a locally running vision-based layout detection model, PP-DocLayoutV3. The extracted text and detected layout regions are reconciled to reconstruct the document's structure and exclude recurring page furniture such as headers and footers.

This representation provides the foundation for searching, reading and navigating documents.

### Fundamental Embedding Units

Rather than splitting documents into arbitrary chunks, YADA constructs Fundamental Embedding Units (FEUs) using the document structure reconstructed during ingestion.

FEUs respect section boundaries, sentence boundaries and the integrity of individual content blocks, targeting a configurable token budget of approximately 512 tokens by default. Each unit retains its relationship to the original document and its underlying content blocks.

YADA generates embeddings locally using Qwen3-Embedding 0.6B and supports:

- Semantic search using exact cosine similarity.
- Lexical search using SQLite FTS5 with stemming.

Both search mechanisms operate over the same FEUs.

An FEU is not an isolated fragment of text. It provides an entry point into the document, allowing the investigator to explore preceding or subsequent content, read the containing section, examine a page or navigate elsewhere.

### The Investigation Agent

YADA exposes 21 investigation tools covering search, document discovery, structure, navigation, bounded reading, note-taking, reading coverage and access to the investigation history.

The model determines which tools to use and in what sequence. A factual question might require a single search, while an analytical question might involve multiple rounds of reading, navigation and reasoning.

The same model-agnostic harness is used for both local and hosted inference. Models are configurations, not separate implementations of the agent.

### The Event Log

Every model interaction, tool call, tool response and available reasoning is recorded in a persistent event log.

The event log is the permanent record of an investigation, independent of what the model can accommodate in its current context window. It allows investigations to be inspected, interrupted investigations to be resumed and working contexts to be reconstructed.

Follow-up questions can continue within the same investigation session.

### Evidence and Citations

Every piece of evidence presented to the model receives a stable, session-scoped reference, such as `[S3]`.

When the model produces an answer, YADA extracts its citations and deterministically checks whether the referenced evidence was actually presented during the investigation.

Citation validation produces one of three statuses:

- `valid`
- `partially_valid`
- `unverifiable`

Validation establishes the provenance of cited evidence. It does not establish whether the evidence supports the model's interpretation.

The integrity of the evidence is the responsibility of the system; the interpretation of that evidence is the responsibility of the model.

### The Curator

YADA treats the model's context as a working set of information rather than the permanent record of an investigation.

While the complete investigation history fits within the available context budget, it is retained. When it no longer fits, a dedicated local language model, the Curator, selects and condenses relevant information from the original event log.

The original history remains intact. If curation fails, the harness falls back to deterministic compaction.

The curator currently defaults to Gemma 4 31B and operates locally, even when the investigation model is hosted.

Further architectural details and the rationale behind these decisions are available in the [Architecture Decision Records](docs/adr/).

## Requirements

- Python 3.12.12 or later.
- [uv](https://docs.astral.sh/uv/) for dependency and environment management.
- [Ollama](https://ollama.com), running locally, for embeddings, local inference and context curation.
- An appropriate API key if using a hosted language model.
- Sufficient disk space for the models you choose to download.

The installation and usage instructions have been verified on macOS. Linux has not yet been tested.

YADA has been evaluated on an Apple M4 Max with 64 GB of unified memory. Minimum hardware requirements have not been established.

See the [evaluation section](#evaluation-v01-baseline) for the hardware, model sizes and configurations used during development.

## Installation

Clone the repository, install the dependencies and initialise the database:

```bash
git clone https://github.com/praveen-ilangovan/yada.git
cd yada

uv sync --locked --extra layout
uv run alembic upgrade head
```

Download the embedding model:

```bash
ollama pull qwen3-embedding:0.6b
```

### PDF Layout Model

PDF ingestion requires PP-DocLayoutV3, a locally running layout detection model of approximately 132 MB.

YADA uses a pinned revision of the model and does not download it implicitly. Fetch it once (into `YADA_MODELS_DIR`):

```bash
uv run python -c "from yada.settings import Settings; from yada.providers.parsers.pdf.layout import download_model, model_directory; print(download_model(model_directory(Settings())))"
```

If you only intend to ingest Markdown and DOCX documents, you can omit `--extra layout` during installation and skip the layout model download.

### Development Setup

For development, `make install` performs the dependency synchronisation and database migration and installs a pre-commit hook.

```bash
make install
make test
make check
```

The checks use Ruff and strict mypy. The `layout` extra is required for the complete checks.

Database changes are Alembic migrations (`src/yada/migrations/`), applied with `uv run alembic upgrade head`. On
SQLite, a migration that changes a table rebuilds it (copy, drop, rename), so the migrations run with foreign keys not
enforced (dropping the old table would otherwise delete the rows that refer to it) and in one transaction. Once they
have run, every foreign key is checked: a violation fails the migration and rolls all of it back. Enforcement is turned
on again either way. Other databases alter tables in place and are migrated as usual.

### The Application (In Development)

The YADA web application is at an early stage. Its Library holds the documents and collections: you upload a PDF,
DOCX or Markdown file and follow its ingestion (retrying or deleting it), group documents in collections, search
documents and collections by name, and preview any document. Ingestion runs in a background worker, so it continues
when the browser is closed. The architecture is recorded in
[ADR 0006](docs/adr/0006-application-architecture.md).

The API also runs investigations: sessions of a collection, where questions are asked and resumed through the worker,
followed while they run, stopped on request, and read back as conversations with their sources
([ADR 0013](docs/adr/0013-sessions-and-investigation-lifecycle.md)). The app's Sessions views come next; generating
session titles waits for the app's Settings.

| Part | Where | What it is |
|---|---|---|
| API | [`src/yada/api/`](src/yada/api/) | FastAPI over the services, at <http://127.0.0.1:8174/api/v1> |
| Worker | `yada worker` | Runs background jobs (ingestion, and investigations' questions and resumes) one at a time |
| Web app | [`app/`](app/README.md) | React, TypeScript and Vite, at <http://localhost:5174/> |
| Core | [`packages/core/`](packages/core/README.md) | `@yada/core`: the API client and domain logic, without React |

It needs Node.js (developed with 22.20) and pnpm, which Corepack provides at the version pinned in the root
`package.json`, as well as the setup above (`make install`, and Ollama for embeddings):

```bash
corepack enable
make app
```

`make app` installs the workspace's locked dependencies, migrates the database, and starts the API, the worker and
the web app; Ctrl-C stops all three. The ports are fixed: if 8174 or 5174 is already in use, everything stops with
an error rather than moving to another port. If the worker exits on its own, the API and web app keep running and
uploads and questions wait until `make app` is restarted. The CLI does not need any of them: `yada ingest` and `yada
ask` still run synchronously, and what they make appears in the app. A question asked in the CLI is not coordinated
with those queued through the API (ADR 0013).

`make app-check` runs the frontend's lint, type checks, tests and build; `make app-types` regenerates `@yada/core`'s
API types after the API changes.

## Configuration

YADA settings can be supplied as environment variables prefixed with `YADA_` or through a `.env` file in the repository root. The `.env` file is excluded from Git.

All available settings are documented in [settings.py](src/yada/settings.py).

| Setting | Description |
|---|---|
| `YADA_LLM_PROFILE` | Required to ask questions. A shipped profile name or a path to a custom TOML profile. There is no default investigator. |
| `YADA_LLM_API_KEY` | API key for a hosted model provider. Keep it in the environment or `.env`, never in a model profile. |
| `YADA_DATA_DIR` | Location of the database and documents. Defaults to `~/.local/share/yada`. |
| `YADA_MODELS_DIR` | Location of the layout model. Defaults to `~/.local/share/yada/models`, and does not follow `YADA_DATA_DIR`. |
| `YADA_CURATOR_MODEL` | Local Ollama model used for context curation. Defaults to `gemma4:31b`. |

### Model Profiles

Model profiles define the provider, model, reasoning configuration and operating bounds used by the investigation harness.

The context windows and output budgets below are the configured operating bounds used by YADA, rather than claims about the maximum capabilities of the underlying models.

| Profile | Provider | Model | Context / output | Reasoning |
|---|---|---|---|---|
| `qwen3.6-35b-a3b` | Ollama | `qwen3.6:35b-a3b` | 262,144 / 16,384 | Model default |
| `gemma4-31b` | Ollama | `gemma4:31b` | 262,144 / 16,384 | Model default |
| `qwen3.8-27b` | Ollama | `qwen3.8:27b` | 262,144 / 16,384 | Model default |
| `gpt-oss-20b` | Ollama | `gpt-oss:20b` | 32,768 / 4,096 | Model default |
| `gpt-6.2-astra` | OpenAI Responses | `gpt-6.2-astra` | 262,144 / 16,384 | High |
| `gpt-6.2-sol` | OpenAI Responses | `gpt-6.2-sol` | 262,144 / 16,384 | High |
| `gpt-5.6-luna` | OpenAI Responses | `gpt-5.6-luna` | 262,144 / 16,384 | High |
| `gpt-6-luna` | OpenAI Responses | `gpt-6-luna` | 262,144 / 16,384 | None |

The `gpt-oss-20b` profile was not included in the v0.1 evaluation baseline.

YADA deliberately does not select an investigation model on your behalf. The evaluation results below provide a starting point for choosing a configuration based on your hardware, privacy requirements, performance expectations and budget.

See the [model profile documentation](config/models/README.md) for details on configuring additional models.

### Local Inference

Download the model you wish to use. For example:

```bash
ollama pull qwen3.8:27b
```

Select its profile in `.env`:

```dotenv
YADA_LLM_PROFILE=qwen3.8-27b
```

YADA does not download investigation models automatically. Ollama loads the selected model using the context window configured in its profile.

With a local investigation model, document processing, embeddings, investigation and context curation all run locally.

### Hosted Inference

YADA supports the OpenAI Responses API and OpenAI-compatible Chat Completions providers.

For example, to use the GPT-6 Luna profile, add the following to `.env`:

```dotenv
YADA_LLM_API_KEY=<your OpenAI API key>
YADA_LLM_PROFILE=gpt-6-luna
```

YADA uses one investigation profile at a time. Switching between local and hosted inference requires changing the selected profile.

**Privacy:** Hosted inference sends the document passages and investigation context presented to the model to the selected provider. Embeddings and context curation remain local.

**Cost:** YADA currently limits investigation steps, not token consumption or monetary cost. Each model call re-sends the working context. During our v0.1 evaluation, hosted configurations cost between $0.07 and $2.99 for ten investigations. A single question in an earlier experiment cost $3.10.

These measurements are not cost guarantees.

### Configuring the Curator

The default curator is Gemma 4 31B, running locally through Ollama.

```bash
ollama pull gemma4:31b
```

The curator model is approximately 20 GB. It is only invoked when the investigation context exceeds the available budget.

You do not need to download the curator to perform a basic investigation that fits within the context window. However, it must be available for the default curation mechanism to function when invoked.

If curation fails, YADA falls back to deterministic compaction and reports this through the CLI.

None of the investigations in the v0.1 baseline required curation.

## Usage

### Ingest Documents

YADA supports PDF, DOCX and Markdown. Each ingestion command returns the document's ID.

The repository includes example documents that can be used to try YADA:

```bash
uv run yada ingest eval/corpus/markdown/files/document-001.md

uv run yada ingest eval/corpus/markdown/files/document-006.md
```

These examples contain the Requests README and FastAPI's Request Body tutorial.

### Create a Collection

Group the ingested documents into a collection using the IDs returned during ingestion:

```bash
uv run yada collection create docs <document-id-1> <document-id-2>
```

The command returns the collection's ID.

### Ask a Question

```bash
uv run yada ask -c <collection-id> "How does FastAPI declare a request body?"
```

YADA displays investigation progress on stderr. The final answer, sources, citation validation status and session ID are written to stdout.

Each stream is presented for what it is. On an interactive terminal, progress is live: each completed step stays as a line, beneath them the current phase and the run's elapsed time update in place, and the answer is rendered from its Markdown with the analysis's Overview and its sources grouped by document and section, in the same terms as the web app. Redirected to a file or a pipe (or with `TERM=dumb`), a stream receives the same plain lines as before, so scripts are unaffected. `--quiet` shows no progress.

### Ask a Follow-up Question

```bash
uv run yada ask -s <session-id> "Can you give me an example?"
```

The investigation continues within the existing session.

### Resume an Investigation

If an investigation is interrupted or reaches its allocated step limit, it can be resumed:

```bash
uv run yada ask -s <session-id>
```

### Search Directly

Semantic and lexical search can also be used independently of the investigation agent.

```bash
uv run yada search <collection-id> "request validation"

uv run yada find <collection-id> "BaseModel"
```

Lexical search also supports `--phrase` and `--any`.

### Other Commands

| Command | Purpose |
|---|---|
| `yada collection list` | List collections |
| `yada collection show` | Inspect a collection |
| `yada collection rename` | Rename a collection |
| `yada collection add` | Add documents |
| `yada collection remove` | Remove documents |
| `yada collection delete` | Delete a collection |
| `yada units` | Generate a document's retrieval units |
| `yada embed` | Generate embeddings |
| `yada embeddings` | Inspect embeddings |
| `yada reindex` | Rebuild the lexical index |

Run `uv run yada --help` or the relevant command's `--help` for further details.

### Understanding Citation Validation

A `valid` citation status means that every cited evidence key refers to material presented to the model during the investigation.

It does not mean that the answer is correct, that the cited evidence supports every claim or that the investigation gathered all relevant evidence.

Read the cited sources when accuracy matters.

## Evaluation (v0.1 Baseline)

We wanted to evaluate YADA as an investigation system, rather than simply measure retrieval accuracy or construct another language model leaderboard.

Throughout development, we repeatedly evaluated a core set of five questions, using the results to identify shortcomings in the investigation tools, context management and agent harness. Hosted models also underwent two rounds of evaluation.

The results below represent the final v0.1 baseline of that iterative engineering process.

**All published answer assessments were conducted by AI models, not humans.** The ground truth was drafted with AI assistance and remains marked as draft for review.

### Benchmark Corpus

The benchmark consists of nine born-digital PDFs spanning 4,046 pages, organised into two collections.

**Literature**

- War and Peace
- The Problems of Philosophy
- On Liberty
- Meditations
- On the Origin of Species
- The Federalist Papers

**Reference**

- The 9/11 Commission Report
- RFC 9110
- Loper Bright v. Raimondo

We developed 50 questions covering factual retrieval, analytical reasoning, cross-document investigation and unanswerable or false-premise questions.

Ten questions have detailed ground truth and were selected for the v0.1 evaluation. Seven are analytical or cross-document questions, one is a factual control, and two are unanswerable or false-premise controls.

Verbatim evidence quotations can be checked against their original PDF pages using `make benchmark-verify`, with the source PDFs available locally.

### Evaluation Methodology

Seven model configurations were evaluated using the same document representation, retrieval mechanisms, investigation tools and agent harness.

Each configuration investigated the same ten questions under the following operating bounds:

- Context window: 262,144 tokens.
- Maximum output: 16,384 tokens.
- Investigation limit: eight model calls per run, with up to three resumes.
- Curator: Gemma 4 31B.

Answers were anonymised and shuffled before assessment by separate AI judges.

Quality scores are calculated using a weighted rubric:

| Dimension | Weight |
|---|---:|
| Correctness | 30% |
| Completeness | 25% |
| Grounding | 25% |
| Reasoning | 15% |
| Clarity | 5% |

See the [evaluation rubric](eval/corpus/benchmark/hybrid-rubric.md) and [evaluation plan](eval/corpus/benchmark/evaluations/eval-2026-11-29/PLAN.md) for further details.

### Hardware

All local evaluations were conducted on a single machine:

- Apple M4 Max.
- 64 GB unified memory.
- macOS.
- Ollama 0.34.3.

Hosted investigations used OpenAI's API.

The following are the model download sizes reported by Ollama, not measured memory requirements:

| Model | Download size |
|---|---:|
| Qwen3.6 35B-A3B | 22 GB |
| Gemma 4 31B | 20 GB |
| Qwen3.8 27B | 17 GB |
| Qwen3-Embedding 0.6B | 639 MB |

Minimum hardware requirements have not been established.

### Results

Evaluation date: 29 November 2026.

All 70 investigations completed, including those that required resuming.

| Configuration | Quality (0–1) | Time (10 questions) | API cost (10 questions) |
|---|---:|---:|---:|
| GPT-6.2 Astra (high) | 1.000 | 4.6 min | $2.99 |
| GPT-6.2 Sol (high) | 0.988 | 3.7 min | $0.93 |
| GPT-5.6 Luna (high) | 0.971 | 5.1 min | $0.14 |
| GPT-6 Luna (none) | 0.941 | 2.9 min | $0.07 |
| Qwen3.8 27B (local) | 0.904 | 89.5 min | None |
| Gemma 4 31B (local) | 0.855 | 44.9 min | None |
| Qwen3.6 35B-A3B (local) | 0.729 | 17.6 min | None |

The 70 investigations incurred $4.13 in API charges, excluding the cost of running local models. An aborted start brought the evaluation's total to $4.74.

The largest prompt across all 70 investigations was 64,075 tokens. None required context curation.

In a separate experiment using a 32K context window, four curations allowed investigations to continue successfully. The two curations that condensed the history took approximately nine minutes each on the tested hardware; the two that did not took under three minutes.

### Assessment and Interpretation

The original assessment was conducted by five fresh Claude agents, each assessing two questions.

During evaluation, we discovered a defect in YADA's citation extractor that affected answers containing citation ranges. Following the fix, citations were re-extracted and the grounding of the 17 affected answers was reassessed by three further blind Claude agents. The results above represent this revised baseline.

These results should be interpreted within the following limitations:

- The final baseline contains ten questions and one run per question per configuration.
- Run-to-run variation has not been measured under the final configuration.
- All assessments were conducted by AI judges, from the same model family as the agent that prepared the evaluation packages.
- Each item was assessed by one judge, so inter-judge agreement has not been established for this baseline.
- The highest-scoring models have effectively reached the ceiling of what the current benchmark can distinguish.
- Local execution times were measured on one machine.
- API costs were calculated using recorded token usage and the prices applicable to the evaluation.

These measurements are intended to help us understand YADA's behaviour and guide its development. They should not be interpreted as a general ranking of language models.

See the [full evaluation report](eval/corpus/benchmark/evaluations/eval-2026-11-29/REPORT.md) and [revised assessment methodology](eval/corpus/benchmark/evaluations/eval-2026-11-29/hybrid-revised/README.md).

### Availability of Evaluation Evidence

The repository includes the benchmark questions, ground truth, evaluation methodology, model configurations, answers, assessment sheets, scores, timings, token usage and costs.

The original benchmark PDFs are not distributed with YADA.

Raw investigation logs and evaluation packages containing extensive reproductions of the source documents have also been excluded from public distribution due to copyright considerations. These materials were removed from the Git history before release.

See [Excluded Evaluation Material](eval/corpus/benchmark/EXCLUDED.md) for details of what has been excluded and the implications for independently reviewing the evaluation.

## Known Limitations

YADA v0.1 is an experimental system. Several important problems remain open.

### Investigation Completeness

Making information accessible to a model does not guarantee that it will examine all relevant information.

YADA provides reading coverage, investigation history and visibility into the remaining step budget. However, the model determines when to conclude an investigation.

The harness cannot currently establish whether the model has gathered sufficient evidence to answer a question completely.

### Evidence Interpretation

Citation validation establishes whether cited material was presented to the model. It does not establish whether the material supports the associated claim.

A model can misinterpret evidence, overlook relevant passages or introduce information from its own knowledge while producing citations that pass validation.

### Document Understanding

Although YADA identifies and represents different content types, richer interpretation of tables, illustrations and other non-textual content remains future work.

The evaluated corpus consists of English PDFs with selectable text. Scanned documents have not been evaluated.

PDF extraction also has known issues involving line-break hyphenation, private-use glyph codes and fragmented passages.

### Context Management

The complete working context is re-sent on every model call.

The curator has been exercised in separate experiments, but was not invoked during the final v0.1 evaluation. Its effectiveness and performance require further investigation.

The deterministic compaction fallback has not yet been exercised in a live model investigation.

### Other Limitations

- No graphical user interface.
- No token or monetary cost limits for hosted investigations.
- A session is bound to one document collection by design.
- Hosted models cannot necessarily be pinned to an exact revision.

The complete [limitations register](docs/agent-limitations.md) tracks known issues using stable identifiers, including resolved and deferred limitations.

## What's Next?

There are several areas we would like to explore further:

- Richer understanding of tables, illustrations and other content types.
- A user interface for interacting with documents, investigations and their evidence.
- Better investigation strategies and meaningful stopping conditions.
- Improved context curation.
- More rigorous and extensive evaluations.

In particular, we are interested in the distinction between what a model has been able to access, what it has actually examined and what it has understood.

YADA provides a foundation for exploring these questions. It does not claim to have answered them.

## Documentation

| Documentation | Description |
|---|---|
| [Architecture Decision Records](docs/adr/) | Evidence identity, answer contracts, investigation tools, curation and context management |
| [Tool Reviews](docs/tool-review/) | Detailed reviews of the investigation tools |
| [Product Decisions](docs/product-decisions.md) | Recorded product and design decisions |
| [Known Limitations](docs/agent-limitations.md) | Open, resolved and deferred limitations |
| [Known Issues](docs/known-issues.md) | Application problems known and not yet fixed |
| [Model Profiles](config/models/README.md) | Model configuration and operating bounds |
| [Evaluation Corpora](eval/corpus/) | Document sources, provenance and licences |
| [Benchmark](eval/corpus/benchmark/) | Questions, evaluation methodology and results |
| [Excluded Evaluation Material](eval/corpus/benchmark/EXCLUDED.md) | Material excluded from public distribution |
| [History Rewrite](docs/history-rewrite-2026-11-30.md) | Mapping of original and current commit hashes |
| [Changelog](CHANGELOG.md) | Release history |

## Licence

YADA is licensed under the **GNU Affero General Public License v3.0 only (AGPL-3.0-only)**.

See [LICENSE](LICENSE) for the full licence text.

PyMuPDF, a core dependency, is available under the AGPL or a commercial licence. The other runtime dependencies use licences compatible with the AGPL, and the PP-DocLayoutV3 model weights are licensed under Apache-2.0.

Documents included in the evaluation corpora retain their respective licences and are not covered by YADA's software licence. See the individual corpus documentation for details.

## Acknowledgements

YADA was built through a collaboration between myself and two AI partners in crime: Donna (GPT) and Mike (Claude).

Donna has been my sounding board, research partner and architectural sparring partner throughout the project, helping explore design decisions, challenge assumptions, review implementations, develop evaluation strategies, assess results and articulate what we learned.

Mike, working through Claude Code, has been responsible for much of the implementation, working directly with the repository, developing and testing the system, running experiments, maintaining technical documentation and preparing the release.

My role has been to establish the direction, make architectural and product decisions, review their work and take responsibility for the project.

Both have contributed to engineering discussions and evaluations. Both have different strengths, weaknesses and occasionally rather different opinions about what constitutes a sensible implementation.

The resulting system reflects an iterative collaboration rather than the output of a single prompt.

Claude is credited as co-author throughout the repository's commit history. All published answer assessments were conducted by AI models, with their involvement and the limitations of these assessments documented in the evaluation reports.

Feedback, criticism, contributions and alternative perspectives are all welcome.
