# Regression check: Gemma 4 at 256K, W3 / R4 / M4 (2026-12-05)

**Question:** has the work since the evaluation of 2026-11-29 lowered the agent's investigative capability? That work
covers the application (T4–T6), stored structural metadata (ADR 0014), PDF regions, document metadata (ADR 0015) and
ingestion provenance (ADR 0016).

**Answer: no regression was found.** All three questions answered. Every tool call recorded in the reference returns
the same passages, in the same order, with today's code (*Tool replay*). The differences between the runs are in the
model's choices, within what a single sample per question allows. The assessment's limits are below.

## Configuration

| | Reference: `eval-20261129-gemma4-31b` | This run: `regression-20261205-gemma4-31b` |
|---|---|---|
| Model | `gemma4:31b@17ba34c06c80…`, 262,144 window, 16,384 output, model's default sampling | same (same digest) |
| Curation | `gemma4:31b`, 262,144 window, 24,000 output; curation, then compaction if curating fails | same |
| Budget | 8 steps per process, up to 3 resumes; 244,736 prompt and 16,384 output tokens per call; tool limits | identical (`run.json` `agent` and `llm` equal field by field) |
| Runtime | Ollama 0.34.3 | same version, same `ollama serve` process (running since 2026-11-28) |
| Library | isolated copy of the benchmark (`yada-benchmark-eval-20261129`) | isolated copy of the migrated benchmark (`yada-benchmark-regression-20261205`): blocks, FEUs and embeddings verified unchanged by the migration |
| Command | `run.sh local` | the same command line, limited to `--questions W3 R4 M4` (the reference ran them first, in that order) |
| Harness | `458e054` (removed by the 2026-11-30 history rewrite) | `d05b553` |

The runner changed in two ways after the reference run. It matches the CLI's "analysis" wording (264ad67). It also
counts citation ranges separately (AL-21, 87d3acf), so `run.json`'s `citations` is now `citation_expressions` and the
comparison maps one to the other.

## Results

| | W3 ref → new | R4 ref → new | M4 ref → new |
|---|---|---|---|
| Outcome | answered → answered | answered → answered | answered → answered |
| Pauses / processes | 0 / 1 → 0 / 1 | 1 / 2 → 0 / 1 | 0 / 1 → 0 / 1 |
| Time | 273 s → 315 s | 437 s → 370 s | 289 s → 225 s |
| Tool calls / model calls | 6 / 7 → 8 / 7 | 8 / 9 → 7 / 7 | 4 / 5 → 3 / 4 |
| Input / output tokens | 70,099 / 1,721 → 94,586 / 2,217 | 108,717 / 3,781 → 93,637 / 3,244 | 46,323 / 2,667 → 33,268 / 2,239 |
| Largest prompt | 15,334 → 16,978 | 18,994 → 18,533 | 12,826 → 11,589 |
| Cited sources | 6 → 8 | 10 → 16 | 3 → 3 |
| Citation validation | valid → valid | valid → partially valid | valid → valid |
| Ground truth read / glimpsed (`benchmark_metrics.py`) | 0 / 8 → 0 / 6 of 14 | 1 / 3 → 5 / 6 of 12 | 0 / 3 → 0 / 3 of 11 |
| Ground-truth passages on a cited page | 8 → 6 of 14 | 3 → 6 of 12 | 3 → 3 of 11 |
| Coverage: blocks presented in full (in part) | 72 → 87 | 41 → 53 | 12 (7) → 14 (2) |
| Failed tool calls, parser failures, refusals | none | none | none |

Curation never triggered in either run: the largest prompt stayed under 19,000 tokens against a 244,736-token budget.
The reference's R4 paused once at 8 steps and was resumed; this run's did not pause.

- **W3:** the new answer cites the Austerlitz sky only through later passages that recall it (pp. 642 and 1055–1056),
  not the battlefield scene itself (p. 466, ground truth W3-E1 and W3-E2), which none of its searches surfaced. The
  reference reached p. 466 with a semantic search scoped to the document and a phrase-matched lexical search. The new
  run searched the whole collection and didn't use phrase matching. Replayed today, the reference's searches return p.
  466 exactly as before (below), so the difference lies in the model's choice of searches.
- **R4:** the investigation read more of the ground truth (5 passages against 1) and cited twice as many ground-truth
  pages. Validation is `partially_valid` because of the citation extractor, not the investigation: the answer wrote
  `[S1, S26]` inside a parenthetical clause. The extractor took the outer parentheses as the citation group, split it
  at the comma, and reported both halves as malformed. Both keys are cited, and resolve, elsewhere in the answer, so
  no source was lost. That reporting arrived with AL-21, after the reference run. Recorded as AL-25
  (`docs/agent-limitations.md`).
- **M4:** the same three ground-truth passages cited, one search fewer.

## Tool replay

`replay_tools.py` runs each recorded session's tool calls again, in order and with the same arguments, with today's
code, in a fresh toolbox on a copy of the migrated benchmark. It compares each result's text with the recorded one.
The results are in `replay.json`.

- **The reference's W3, R4 and M4 (18 calls):** identical, every one: search results and their order, section reads,
  listings, labels and page numbers.
- **This run's 18 calls:** identical, except that one semantic search in M4 shows a score of 0.53 where 0.52 was
  recorded. The passages and their order are the same.
- **The reference's other seven questions (replayed with the rest of its run):** identical, except one semantic score
  in X2 (0.58 against 0.59).

The two score differences come from Ollama computing the query's embedding afresh on each call: a score at a rounding
boundary falls either side of it from one replay to the next (M4's call matched exactly on an earlier replay). YADA's
search, ranking and presentation are unchanged.

## Limits of this assessment

- **One sample per question**, at the model's default sampling, as in the reference: the run-to-run variance is not
  known, so only a clear drop would count as a regression. Three of the ten questions.
- **No judged scoring.** The reference's hybrid scores (Gemma 4 revised: W3 0.90, R4 0.76, M4 0.84) came from a
  separate assessment by judges, which was not repeated. The comparison uses deterministic measures only: completion,
  validation, ground truth shown and read, ground-truth pages cited, coverage, and execution metrics.
- **"Ground-truth passages on a cited page"** matches each passage's document and PDF page against the cited sources'
  pages. It shows where an answer points, not whether a claim is right.
- **Coverage was read with today's code.** For the reference, that meant a migrated scratch copy of its library,
  which has no stored section headings, so its sections are unlabelled there; the counts are unaffected.
- **The reference harness commit no longer exists** (history rewritten on 2026-11-30); its configuration is taken from
  the recorded `run.json`, `run.sh` and the report.
- **Curation and context reduction were not exercised.** Prompts stayed far below the budget in both runs.

## Files

- **This run:** `run.json` and per question `answer.md`, `session.json` (answer, citations, sources, tool calls with
  results, model calls, tokens, full event log), `process.json` and `ollama_parser_failures.json`.
- **This check:** `metrics.json` (`benchmark_metrics.py` output for the reference and this run), `replay_tools.py`
  and `replay.json`.
