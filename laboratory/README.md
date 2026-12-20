# The Investigator's Laboratory (research harness)

This is a standalone research harness, kept apart from production YADA (`src/yada`).
- It does not depend on YADA's ingestion, retrieval or investigation code.
- It calls the Docker CLI directly and adds no Python dependencies.

The research record is in `docs/research/investigator-laboratory/EXPERIMENTS.md`.

## Contents, as of Experiment 003 (container lifecycle; a collection mounted read-only; Bash commands)

| | |
|---|---|
| `image/Dockerfile` | `python:3.12-slim-bookworm` (pinned by digest), plus `file`, and a non-root user `lab` (uid 10001) |
| `session.py` | `Session`: one research session, one container. The container is created when the session starts and removed when it closes. |
| `collections/` | source documents, one subdirectory per collection (`alpha`, `beta`: small test collections). A plain filesystem layout: no database, registry or ingestion. |
| `tests/test_session.py` | Experiment 001: lifecycle validation against the real Docker daemon; skipped without Docker |
| `tests/test_collections.py` | Experiment 002: collection mounting, against the real daemon |
| `tests/test_execute.py` | Experiment 003: `Session.execute`, Bash commands in the session's container |

## Usage

```sh
docker build --platform linux/arm64 -t yada-laboratory:001 laboratory/image
uv run pytest laboratory/tests        # also builds the image
uv run python -c "from laboratory.session import Session
with Session(collection='alpha') as s: print(s.execute('find /documents -type f'))"

uv run mypy --strict laboratory
```

The laboratory's tests are not part of `make test` or `make check`'s mypy run, which cover `src` and `tests`. Ruff
does cover this folder.
