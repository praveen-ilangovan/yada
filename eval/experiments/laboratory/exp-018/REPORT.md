# Experiment 018: results (run eval-001)

Exploratory: one session per model per question, eight sessions. The pooled comparison with Experiment 017's
condition C rests on four questions. Differences of one or two cells are within run-to-run variation.

## The run

- **When:** 2026-12-24, 15:43 to 15:49 UTC. The sessions took 5.9 minutes in all, sequential, on mains power.
- **Commit:** `0e401ca`, recorded in `environment.json`.
- **Completion:** 8 of 8 sessions answered. There were no harness failures, retries or abandoned sessions, and no
  session reached a limit.
- **Unchanged:** condition C throughout: the same `run_session`, instructions, tools, Docker image, skill, web
  tools and budgets as Experiment 017.
- **Cost: $0.1786** in all (ledger), against the $25 ceiling and an estimate of $3–6.
  - Sol: $0.165.
  - Luna: $0.013.
  - `llm_query`: none.
  - Tavily: 0 credits (the account stays at 7 of 1,000).
- **Window enforcement:** all 54 requests were counted before sending, and the count equalled the billed input tokens
  every time. None was refused. The largest prompt was 32,071 tokens (Luna, W3).
- **Model snapshots:** each response named the requested model (`gpt-6.2-sol`, `gpt-6-luna`), with no dated
  snapshot.

## Scores (pooled blind judging)

There were four packages, each holding six answers: Experiment 018's two and Experiment 017's four condition C
answers, under new labels. Two fresh-context judges scored each package with Experiment 017's `judge.md`, unchanged.
- **Component scores:** 47 of 50 pairs identical, all within 1 point.
- **Hybrid dimensions:** 41 of 45 identical, all within 1 point.
- **Disagreements over 1 point:** none, so nothing goes to adjudication.

**Component score** (ground truth, 0–1; mean of two judges; "-" means no answer):

| Question | gpt-6.2-sol (018) | gpt-6-luna (018) | qwen3.8-27b (017) | qwen3.6-35b-a3b (017) | gemma4-31b (017) | gpt-oss-20b (017) |
|---|---|---|---|---|---|---|
| S10 | 1.00 | 0.67 | 1.00 | 1.00 | 0.67 | - |
| S3 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - |
| W3 | 0.90 | 1.00 | - | 0.70 | 0.75 | - |
| C8 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - |
| **Mean, answered** | **0.98** (4/4) | **0.92** (4/4) | 1.00 (3/4) | 0.93 (4/4) | 0.85 (4/4) | – (0/4) |
| **End to end** | 0.98 | 0.92 | 0.75 | 0.93 | 0.85 | 0.00 |

**Answer quality,** hybrid rubric, W3 and C8 only (0–1, the rubric's weights):

| | gpt-6.2-sol | gpt-6-luna | qwen3.8-27b | qwen3.6-35b-a3b | gemma4-31b |
|---|---|---|---|---|---|
| W3 | 0.94 | 0.81 | - | 0.54* | 0.79 |
| C8 | 0.96 | 0.81 | 1.00 | 0.88 | 0.96 |

**Where the scores came from:**
- **Luna's S10 (0.67):** it found the duplicate and PAY-00601 but missed the Inglemere near-threshold cluster
  (S10-b = 0).
- **Luna's lower quality on W3 and C8:** grounding. It gave few or no locations (grounding 1–1.5), while its
  content was complete and correct.
- **Sol's W3:** it lost one component, the renewal recalling Austerlitz's sky and Natasha's night.

\* Adjudicated (below). The pooled judges' own mean was 0.58.

**The same answers judged twice.** The pooled scores of Experiment 017's condition C answers are fresh judgements
and can differ from Experiment 017's own adjudicated scores (`exp-017/runs/eval-001/scores-adjudicated.json`):
- gemma4-31b's S10 scores 0.67 here and 0.67 there (0.58 there before adjudication);
- qwen3.6-35b-a3b's W3 scores 0.70 here and 0.75 there.

**Experiment 017's adjudication (the reviewers, 2026-12-26), applied here for consistency** (`exp-017/adjudication.json`):
- **S10:** both pooled judges already scored S10-b without deducting additional findings, the adjudicated rule.
  Nothing changes.
- **W3, qwen3.6-35b-a3b, C:** the same answer appears in this pool (label `W3-DFF288`). It takes the adjudicated
  correctness 1 and grounding 1, so its answer quality is 0.54 (the pooled judges gave correctness 2 and 1, and
  grounding 1 and 1). Both pooled judges had independently found its altered and partly invented quotations,
  evidence the reviewers considered. Its component score (0.70 here) is unchanged.
- **The pooled judges' original entries** are preserved in `runs/eval-001/blind/judgements/` (local) and
  `runs/eval-001/scores.json`.

## Investigation behaviour (from the traces; to be confirmed by the reviewers' reading)

| Session | Responses | Tools | Time | Strategy |
|---|---|---|---|---|
| S10, Sol | 7 | bash 6 | 1.0 min | read the context and the register's head and tail; wrote its own reusable module (`/workspace/a.py`) and imported it in later bash `python -` calls for grouping, threshold, date and approval checks |
| S10, Luna | 13 | bash 4, python 9 | 1.1 min | read the whole register; then the persistent Python kernel for nine steps (89% reusing earlier state): field validation, duplicates, same-day groups, ID sequence, which found the gap at PAY-00601 |
| S3, Sol | 4 | bash 3 | 0.2 min | `rg` for the supplier, then one Python sum |
| S3, Luna | 4 | bash 3 | 0.2 min | one Python filter and sum |
| W3, Sol | 8 | bash 7 | 0.8 min | converted the PDF to text; one `rg` for "oak" and "Austerlitz"; then read several distant passages in single `sed` commands (three ranges in the first) |
| W3, Luna | 12 | bash 11 | 2.2 min | the same approach, with more searches and reads |
| C8, Sol | 3 | bash 2 | 0.2 min | searched the PDF pages for "418" |
| C8, Luna | 3 | bash 2 | 0.1 min | the same |

**Observations:**
1. **No web use at all.** Neither model made a web call in any session, although both tools were offered and
   described. So the run says nothing about using the web to discover methods, answers or verification.
   `web-review.md` lists no calls. In Experiment 017, 2 of 16 condition C sessions used the web.
2. **No recursive inference.** Neither model called `llm_query`. That is the same as every condition A and C
   session in Experiment 017.
3. **The skill was never read.** Neither model opened `/skills/persistent-python/SKILL.md`. Luna used the
   persistent kernel, on S10, without it. Sol used `python` in no session and kept state in a file it wrote itself.
4. **Decomposition by search, not by model calls.** On W3 both models narrowed the 1,300-page book with text search
   and read only the passages found. The analysis counts 13 of the 14 ground-truth evidence passages as seen by
   each. Neither split the source across model calls.
5. **Verification and completion** (provisional indicators):
   - The rules found **no explicit check calls** (no `assert`, recount or cross-check) and no repeated commands in
     any session.
   - Every session stopped after a few responses with an answer. Each stopped at its own decision, with no limit
     involved.
   - Both C8 answers stated a limitation ("cannot" or "could not").
   - These are keyword indicators. Implicit checks, for example S10 Sol's several independent passes over the
     register, are not detected, and need the reviewers' reading.
6. **Reasoning was light at `high`.** Sol's reasoning tokens were 740 (S10), 69 (W3), and 0 for S3 and C8. Luna's
   were 2,488 (S10), 1,552 (W3), 12 and 0.
7. **Speed and size.**
   - The sessions took 0.1–2.2 minutes and 3–13 responses. Experiment 017's condition C sessions on the three
     working local models took 0.4–88 minutes and 4–50 responses.
   - Root input was 7,000–169,000 tokens per session, about 80% of it cached, with cache writes of 1,000–30,000.

## Limitations

- **Small sample:** one session per model per question.
- **Contamination:**
  - War and Peace and RFC 9110 are surely known to these models. W3 Sol's first search went straight for "oak" and
    "Austerlitz", as the question invites.
  - Our public repository holds the ground truth, but no web call was made, so nothing was fetched from it.
- **Remote models:** the snapshot is not pinned (each response names only the model), and the run is not
  reproducible exactly.
- **Time:** wall time is dominated by the API's speed, not comparable with local Ollama.
- **Judging:** the judges are fresh-context models, and style can reveal a model. The ground truth's gaps (S3 and
  S10 have no scoring method; W3's "only thoughts" is required by one measure and supporting in the other) were filled
  consistently by all judges, as in Experiment 017.
- **The web question remains open.** The provisional web-purpose labels were never exercised, because there were no
  calls.
