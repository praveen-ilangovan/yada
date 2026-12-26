# The Investigator's Laboratory (research harness)

This is a standalone research harness, kept apart from production YADA (`src/yada`).
- **Independence:** it does not depend on YADA's ingestion, retrieval or investigation code. It uses only YADA's
  model clients (`yada.llm`).
- **Runtime:** it calls the Docker CLI directly.

**Where to read more:**
- The research record: `docs/research/investigator-laboratory/EXPERIMENTS.md`.
- The checkpoint and founding objective of YADA Lab: `docs/research/investigator-laboratory/HANDOVER-2026-12-26.md`.

## Contents, as of Experiment 018

| | |
|---|---|
| `image/`, `image-002/`, `image-003/` | Image definitions:<br>- **001:** Debian Python 3.12, pinned by digest; `file`; non-root user `lab`, uid 10001.<br>- **002:** adds PyMuPDF, python-docx, openpyxl, pandas, NumPy, bs4, lxml, Pillow (hash-pinned), plus unzip, ripgrep, jq, strings.<br>- **003:** adds the persistent Python kernel. |
| `session.py` | `Session`: one research session, one container.<br>- Isolation: no network, no capabilities, read-only root, 1 CPU, 1 GB, 128 processes.<br>- Mounts: the collection read-only at `/documents`; writable `/workspace` and `/tmp`; read-only `/skills`.<br>- Commands: `execute` (Bash, 30 s) and `execute_python` (the persistent kernel). |
| `agent.py` | `investigate()`: the tool loop.<br>- Tools: `bash`, optionally `python`, and host tools.<br>- `INSTRUCTIONS`; `MAX_STEPS = 100`.<br>- Optional, off by default: planning, familiarisation and budget disclosure. |
| `python_tool.py` | The `python` tool: one persistent namespace per session, 7,200 s per call, 14,400 s per session. |
| `llm_query.py` | The `llm_query` broker for Ollama (the same model; one message; 3,600 s per call; 400 calls), and the `QueryBroker` protocol. |
| `openai_lab.py` | OpenAI models (Experiment 018):<br>- the window enforced before each request with OpenAI's own token count;<br>- a cost ledger with cache writes and a run-level ceiling;<br>- the OpenAI `llm_query` broker. |
| `web.py` | Host-side `web_search` (Tavily, basic) and `web_read`:<br>- provenance-limited and SSRF-safe;<br>- robots.txt respected;<br>- budgets of 30 searches and 60 reads per session;<br>- results labelled as external web content. |
| `context.py` | Context observability: occupancy per response, suspected truncation, and verification by replay (Ollama). |
| `rlm/` | The paper-era RLM: `rlm-minimal` vendored at `973f8d4` (MIT), with `llm_query` as the sub-model (Experiment 016). |
| `skills/persistent-python/` | The one skill: how `python` and `llm_query` behave (not how to investigate). |
| `profiles/` | The laboratory's own OpenAI profiles (high effort). Production's `config/models/` is not changed. |
| `collections/` | Source documents, one subdirectory per collection, selected by name. Plain files: no database, registry or ingestion. |
| `tests/` | 181 tests: lifecycle, collections, execution, safeguards, the loop, the kernel, `llm_query`, context, the RLM, web, OpenAI. Docker is needed; tests are skipped without it. |

Each experiment's runner, protocol, analysis and report are in `eval/experiments/laboratory/exp-0NN/`.

## Usage

```sh
docker build --platform linux/arm64 -t yada-laboratory:003 laboratory/image-003   # network at build time only
uv run pytest laboratory/tests                                                     # builds image 001 if missing
uv run python -c "from laboratory.session import Session
with Session(collection='alpha') as s: print(s.execute('find /documents -type f'))"

MYPYPATH=src uv run mypy --strict laboratory/openai_lab.py laboratory/llm_query.py
```

**Checks:** the laboratory's tests are not part of `make test`, and `make check`'s mypy run covers only `src` and
`tests`. Ruff does cover this folder.

**Approval:** no local model is run without explicit approval, and model runs are done on mains power. See the
conventions in the handover, §5.2.
