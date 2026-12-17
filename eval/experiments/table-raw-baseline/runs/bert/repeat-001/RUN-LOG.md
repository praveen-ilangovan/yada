# BERT Base vs Raw, repeat-001: run log

## Criteria recorded before execution

`CRITERIA.md`, SHA-256 `effbe3227569c692ac704691a880357b8aa2f892816ba7a533827664f33298e9`, written
2026-12-17 before 10:45Z, before any new session.

## Separate checkout

- **Location:** `git worktree` at `../yada-bert-repro`, detached at `cd5f07d`.
- **Identical to run-001's commit `2f86eef`:** `src/`, `alembic.ini`, `eval/run_benchmark.py`, `pyproject.toml` and
  `uv.lock` (empty `git diff 2f86eef cd5f07d`).
- **Environment:** `uv sync --frozen` gave its own `.venv`. `yada` resolves to the worktree's `src/`, and the harness runs
  `python -m yada` with the worktree as its working directory.
- **No `.env`** in the checkout. The runner removes every `YADA_*` variable and sets only the data directory, storage
  and profile, as in run-001.

## Runner

- **The committed runner** (`cd5f07d`, `e00a2d87…`) is not byte-identical to the script run-001 recorded
  (`48b25e84…`). The earlier text is not preserved.
- **Behaviour checked against run-001's records** (no session run):
  - **Inputs:** the document, question and profile hashes equal run-001's `inputs_sha256`.
  - **Control checks:** recomputed on the copied libraries (`--only build`), every field equal to run-001's
    `checks`: text units, minimum vector cosine, Ollama token counts of the table units, stops.
  - **Agent settings:** the harness's `agent_settings()` under the runner's environment equals run-001's recorded
    `analyser.<condition>.agent` for both conditions (steps 8, prompt budget 27,648, output 4,096, every limit).
  - **LLM settings:** `llm_settings()` equals run-001's apart from the profile path (the checkout's copy, same hash)
    and, for Gemma 4, the model name.
  - **Command and resumes:** `benchmark.ask` (identical file) issues `yada ask -c <collection> <question>` as in
    run-001's `process.json`. `RESUMES` = 2, consistent with run-001's largest session (2 processes).
  - **Console format:** the analyser's console lines match run-001's `analyser.log`.
- **Approved change** (`ffa8a040…`; also in the main tree for review): `--profile` (default: the Qwen3.6 32k profile)
  passed to `analyse()`. Nothing else differs from `cd5f07d`'s runner. The run ID was already an argument.

## Models and services (checked 2026-12-17)

| | Now | run-001 / reference |
|---|---|---|
| Ollama | 0.34.3 | 0.34.3 (J-017, J-020) |
| qwen3.6:35b-a3b | `a7eb95c53bcf` | `a7eb95c53bcf` (run-001 session records) |
| gemma4:31b | `17ba34c06c80` | `17ba34c06c80` (2026-12-16 regression sessions) |
| qwen3-embedding:0.6b | `f2d9809d46a6` | `f2d9809d46a6` |
| Curator | code default (`gemma4:31b`), code identical | run-001 never invoked it |

## Libraries

- **Copies:** run-001's preserved `libraries/{base,raw}` were copied (`cp -a`) into each new run folder. The `yada.db`
  SHA-256 equals the originals' before execution: base `d0f73a5d…`, raw `57f0d578…`.
- **Originals untouched:** run-001's folder is not written to.
- **Prior sessions:** the copies hold run-001's 60 sessions in their session tables (limitation recorded in
  `CRITERIA.md`).

## Execution

Sequential, from the checkout, 24 questions (R01–R13, N01–N11), `--only analyser`:
1. `run-002-qwen3.6` with `eval/profiles/qwen3.6-35b-a3b-32k.toml`
2. `run-002-gemma4` with `eval/profiles/gemma4-31b-32k.toml`

Started 2026-12-17 10:45Z (times and incidents appended below).

### Incident: empty first launch (10:45Z)

- **What happened:** the first launch passed the 24 question IDs as one unsplit string (zsh does not split unquoted
  variables). The runner matched no question and ran no session for either model.
- **What it wrote:** in each run folder, an empty `analyser` summary and a `finished_at` in `run.json`.
- **Libraries unaffected:** the `yada.db` hashes were re-checked, unchanged.
- **Relaunch:** under `bash`, 10:47Z. The runner merges its summaries, and `finished_at` is overwritten at the end.

### Clarification (before any new answer was seen; `CRITERIA.md` unchanged)

- **Test:** `analyse.py`'s session facts were run on run-001 alone. They reproduce run-001's figures: gold shown in 23
  (Base) and 24 (Raw) sessions, median first call 6 and 3.
- **R08:** under the operational "search results only" rule, run-001's R08 is not search-only, because it read the
  table after the search hit (a reading tool at call 4).
- **Effect:** run-001's misassociations given from search results only are R09 and R10, plus R05 if R05 counts as a
  misassociation, not the "R08, R09, R10" listed in `CRITERIA.md`.
- **Comparison:** recurrence is compared against these, by the same rule.

### Judge prompt (fixed before any new answer was seen)

`judging/PROMPT.md` (`56838d16…`) is run-001's prompt (recovered verbatim from the session record), with these changes:
- **Counts:** 24 questions and 144 answers, six per question.
- **Dropped:** the absent and prose-control rules (no such questions here) and Task 2, sufficiency (already recorded).
- **Added:** a sentence asking for consistent judging across a question's answers, and a note that the file may be
  built incrementally.

Verdict definitions, `evidence_ok`, the reason rule and the output shape are unchanged.

Scripts: `build_packet.py` (`fe29af80…`), `analyse.py` (`ff43bc6f…`).

### Execution times

- **Qwen3.6:** 10:45:56Z → 11:21:55Z (36 min). 48 answered, exit 0, 6 resumes (all in Base).
- **Gemma 4:** 11:21:55Z → 13:06:14Z (1 h 44 min). Above the estimated 1–1.5 h. 48 answered, exit 0, 5 resumes (all in Base).
- **Results:** copied (`cp -a`) from the checkout into `runs/bert/run-002-qwen3.6` and `run-002-gemma4`.
- **Originals:** run-001's `yada.db` hashes are unchanged after the runs.

### Packet

- **Contents:** `judging/packet.json`, 144 answers, 6 per question, under random IDs, shuffled per question.
- **Key:** written outside the repository, to be moved in after judging.
- **Blindness check:** a text search of the packet for model or run names returns only content.
- **Rebuilt before judging:** the first build took the answers from `answer.md`, which carries the CLI's sources,
  citation status and session line.
  - run-001's packet used `session.json`'s `answer` (checked: 60 of 60 identical).
  - `build_packet.py` was changed to do the same and the packet rebuilt, with new random IDs and a new shuffle.
  - No session IDs or tool names remain in the packet.
  - The first packet was never shown to a judge.

### Judging and unblinding

- **Judge:** one fresh agent, `judging/PROMPT.md`, `packet.json` only.
- **Verdicts:** `judging/verdicts.json` (`d1ae8643…`), 144 of 144, IDs and questions matching the packet. The judge
  disputed no reference.
- **Unsealing:** the key was moved into `judging/key.json` after the verdicts were validated. `analyse.py` was run
  unchanged.
- **Lint-only change:** `build_packet.py` was then reformatted (docstring wrapping, the `RUNS` expression), with no
  change in behaviour.
