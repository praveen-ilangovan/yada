# BERT Base vs Raw, repeat-001: does the answer-quality degradation recur? (2026-12-17)

Criteria: `CRITERIA.md` (recorded before execution). Execution, verification and discrepancies: `RUN-LOG.md`. Failure
coding: `FAILURES.md`. Numbers: `analysis.json` (`analyse.py`).

## Answer

**Qwen3.6, objective 1: inconclusive by the pre-set rule, and not reproduced at the original size.**
- **Measured:** Raw was 0.021 below Base (2 questions worse, 1 better). The original difference, re-judged by the same
  judge, was 0.125 (7 worse, 1 better).
- **Pattern:** the original failure pattern (a row/column misassociation in an answer given from search results only)
  recurred once, against 4 times in run-001.
- **Base also fell:** Qwen3.6's Base answers were worse than in run-001 (0.917 against 0.979). Three of its four Base
  partial answers were row misassociations made after reading the table in its section.

**Gemma 4, objective 2: not observed.**
- **Measured:** Raw scored 24 of 24 correct (1.000) against Base's 0.938.
- **Pattern:** no Raw answer showed the pattern, although 23 of its 24 Raw answers were given from search results
  only.

**Interpretation (not a causal finding):**
- Run-001's Raw degradation looks like a sample of a Qwen3.6 tendency to misread flattened PDF tables, a tendency that
  appears in both conditions, rather than a stable effect of searchable raw tables.
- Answering from a search hit is not by itself enough to cause errors: Gemma 4 did it 23 times without one.
- With one sample per cell, this cannot be separated from run-to-run variation.

## What was run

- **Questions:** the original BERT document and 24 table-dependent questions, Base and Raw, one fresh session per
  question, condition and model. 96 new sessions, run sequentially.
- **Code:** from a separate checkout at `cd5f07d`, whose `src/` and harness are identical to run-001's `2f86eef`.
- **Libraries:** copies of run-001's preserved libraries, byte-identical before the runs.
- **Settings:** each model's 32k profile; agent settings identical to run-001's records.
- **Models:** Qwen3.6 `a7eb95c53bcf`, the digest of run-001's sessions; Gemma 4 `17ba34c06c80`.
- **Answers:** all 96 answered, with no process failures.
- **Judging:**
  - One fresh agent judge judged all 144 answers: the 96 new ones and run-001's 48.
  - It used run-001's prompt, recovered verbatim, with the changes listed in `RUN-LOG.md`.
  - It was blind to model, condition, run, session and earlier verdicts, under random IDs, shuffled per question.
  - Score: correct 1, partial 0.5, wrong and not found 0, as set in `CRITERIA.md`.
- **Judge stability:** the new judge agreed with run-001's judge on 46 of run-001's 48 answers. It rated two answers
  partial that run-001's judge had rated correct: Base R11, and Raw R02.

## Results

### Answer quality, of 24 questions **[measured]**

| Run | Condition | Correct | Partial | Wrong | Mean score | Raw − Base | Questions Raw worse / equal / better | Sign test p (descriptive) |
|---|---|---|---|---|---|---|---|---|
| Q-orig (run-001, re-judged) | Base | 23 | 1 | 0 | 0.979 | | | |
| | Raw | 17 | 7 | 0 | 0.854 | **−0.125** | 7 / 16 / 1 | 0.07 |
| Q-new (Qwen3.6) | Base | 20 | 4 | 0 | 0.917 | | | |
| | Raw | 19 | 5 | 0 | 0.896 | **−0.021** | 2 / 21 / 1 | 1.00 |
| G-new (Gemma 4) | Base | 21 | 3 | 0 | 0.938 | | | |
| | Raw | 24 | 0 | 0 | 1.000 | **+0.062** | 0 / 21 / 3 | 0.25 |

run-001's own judge had given 24 / 0 (Base) and 18 / 6 (Raw).

### Per question: the questions with any non-correct answer **[measured]**

C = correct, P = partial. The 13 questions not listed were correct in all six cells.

| Q | Q-orig Base | Q-orig Raw | Q-new Base | Q-new Raw | G-new Base | G-new Raw |
|---|---|---|---|---|---|---|
| R02 | C | P | C | C | C | C |
| R03 | C | C | C | P | C | C |
| R04 | C | P | P | P | C | C |
| R05 | C | P | C | C | P | C |
| R07 | C | C | C | P | C | C |
| R08 | C | P | P | P | C | C |
| R09 | C | P | P | P | C | C |
| R10 | C | P | P | C | P | C |
| R11 | P | C | C | C | C | C |
| R12 | C | P | C | C | C | C |
| N09 | C | C | C | C | P | C |

**Qwen3.6, new against original:**
- Base: 4 questions worse (R04, R08, R09, R10), 1 better (R11).
- Raw: 2 worse (R03, R07), 4 better (R02, R05, R10, R12).
- R04, R08 and R09 were partial in Raw in both runs.

### Investigation process **[measured]**

| Run | Condition | Duration, sum (median per session) | Input tokens (cached) | Output tokens | Model / tool calls (mean tool calls) | Failed tool calls | Resumes | Curator |
|---|---|---|---|---|---|---|---|---|
| Q-orig | Base | 901 s (33 s) | 1.70M (1.38M) | 42k | 166 / 157 (6.5) | 2 | 6 | 0 |
| | Raw | 829 s (28 s) | 1.14M (0.94M) | 44k | 125 / 112 (4.7) | 4 | 2 | 0 |
| Q-new | Base | 1,430 s (34 s) | 1.72M (1.40M) | 45k | 168 / 152 (6.3) | 2 | 6 | **1** (R01, 569 s) |
| | Raw | 728 s (25 s) | 0.94M (0.78M) | 39k | 109 / 88 (3.7) | 1 | 0 | 0 |
| G-new | Base | 3,886 s (142 s) | 1.42M (1.24M) | 32k | 163 / 138 (5.8) | 4 | 5 | 0 |
| | Raw | 2,372 s (83 s) | 0.63M (0.55M) | 25k | 89 / 65 (2.7) | 1 | 0 | 0 |

- **Qwen3.6 Base:** the 1,430 s includes R01, where YADA's context curator ran for the first time in this experiment
  (569 s, 290k input tokens). run-001 never triggered it.
- **Gemma 4 time:** 1 h 44 min for 48 sessions, above the estimated 1–1.5 h. Qwen3.6 took 36 min, as estimated.

### Reading the table, or answering from search results **[measured]**

The gold table counts as "shown" when its caption line appears in a tool result (run-001's rule).

| Run | Condition | Gold table shown | First shown (median call) | Read by a reading tool | Search only | Non-correct and search only |
|---|---|---|---|---|---|---|
| Q-orig | Base | 23 | 6 | 23 | 0 | 0 |
| | Raw | 24 | 3 | 12 | 12 | 4 |
| Q-new | Base | 24 | 5.5 | 24 | 0 | 0 |
| | Raw | 24 | 2 | 12 | 12 | 1 |
| G-new | Base | 20 | 6 | 20 | 0 | 0 |
| | Raw | 24 | 2 | 1 | **23** | 0 |

- **Base reads the whole section:** every Base session that saw the gold table saw it through `read_section`,
  `read_page` or `list_blocks`, so its section's prose came with it.
- **Gemma 4 Base without the table:** 4 sessions never showed the gold table.
  - R07, R08 and R11 were answered correctly from prose search hits.
  - R05 was answered from Table 1 and judged partial.
- **Raw is the shorter path:** in Raw both models reached the table sooner (median call 2) and stopped sooner. Gemma 4
  used a mean of 2.7 tool calls and Qwen3.6 3.7.

### Failure patterns **[measured counts; classes coded by one coder]**

| Run | Condition | Non-correct | Row/column misassociation | of which search only (the original pattern) | Wrong table attribution | Invention | Other |
|---|---|---|---|---|---|---|---|
| Q-orig | Base | 1 | 0 | 0 | 1 | 0 | 0 |
| | Raw | 7 | 5 | **4** | 1 | 1 | 0 |
| Q-new | Base | 4 | **3** | 0 | 0 | 1 | 0 |
| | Raw | 5 | 2 | **1** | 2 | 1 | 0 |
| G-new | Base | 3 | 0 | 0 | 0 | 0 | 3 (category misreading; wrong table, never reached T6; table shown but not reported) |
| | Raw | 0 | 0 | 0 | 0 | 0 | 0 |

- **Misassociation:** Qwen3.6 made 5 row or column misassociations in each run. In run-001 they were all in Raw, 4 of
  them search only. In the new run there were 3 in Base, after reading the section, and 2 in Raw, 1 of them search only.
- **Premature termination:** a non-correct answer given from search results only happened 4 times in run-001, once in
  Qwen3.6's new run and never with Gemma 4.
- **Recurrent failure:** R04 (SQuAD 2.0's human row given as SQuAD 1.1) recurred in Qwen3.6's Raw run. It follows the
  parser placing Table 3 under section "4.2 SQuAD v1.1". Gemma 4 answered R04 correctly in both conditions.
- **Gemma 4's failures are not table reading:** none of its three involved reading a table wrongly. They were a
  category misreading, a wrong table (the ablation never reached) and an omission.

## Assessment against the pre-set criteria

| Model | Direction | Magnitude | Original pattern in Raw | Label (`CRITERIA.md`) |
|---|---|---|---|---|
| Qwen3.6 | Raw < Base | −0.021: one partial answer's worth, within the stated single-sample variance (run-001 re-judged: −0.125) | 1 (run-001: 4) | **Inconclusive** (Raw < Base without the pattern recurring at least twice) |
| Gemma 4 | Raw > Base | +0.062: three partial answers in Base | 0 | **Not observed** |

## Measured findings and interpretations

**Measured:**
1. Re-judged blind with the new answers, run-001's degradation stands: Qwen3.6 Raw was 0.125 below Base, with 4 search-only
   misassociations.
2. A fresh Qwen3.6 sample under the same conditions gave a much smaller difference (−0.021), and the pattern occurred
   once.
3. Qwen3.6 made row and column misassociations in both runs, 5 each. In the new run, 3 were in Base, after reading the
   table in its section.
4. Gemma 4 answered all 24 Raw questions correctly, 23 of them from search results only, with a median of 2 calls to
   the table.
5. Raw sessions were shorter and used fewer tokens for both models: Qwen3.6 about 45% fewer input tokens, Gemma 4
   about 56% fewer.

**Interpretation, for review:**
- The original Raw-versus-Base gap is not a reliable effect for Qwen3.6. On this evidence it is better described as
  run-to-run variation around a Qwen3.6 tendency to misalign values in flattened PDF tables, which can occur whether
  the table is read in context or seen in a search hit.
- "Answering from search results" does not by itself produce errors. Gemma 4 read the same flat text from search hits
  without misaligning it. Model capability looks like the larger factor here than access path. That is an inference
  from one sample per model.
- This experiment does not show a Raw-specific comprehension problem. It does show that PDF flat text can be misread
  by Qwen3.6 in both conditions, in 5 of 48 answers per run.

## Limitations and discrepancies

- **Sample size:** one sample per question, condition and model, with no temperature or seed. Per-question changes
  between Qwen3.6's two runs (6 questions changed in Raw, 5 in Base) show the size of the variation.
- **One judge** (an agent of the same family as Mike). It agreed with run-001's judge on 46 of 48 answers. No second
  judge was used.
- **Failure classes** were coded by one coder after unblinding.
- **Runner:** the committed file differs from the script run-001 recorded (hash). Its behaviour was checked against
  run-001's records (`RUN-LOG.md`). The approved `--profile` option is the only change.
- **Libraries:** the copied libraries already held run-001's 60 sessions; only the session tables differ.
- **Curator:** it ran once (Qwen3.6 Base R01), where run-001 never triggered it. That session is still counted and
  was judged correct.
- **Recorded incidents:**
  - An empty first launch (no session ran).
  - A packet first built from `answer.md` was rebuilt from `session.json`, as run-001's was, before any judge saw it.
- **Scope:** one PDF with eight small tables, flat parser text, a 61-unit library. This says nothing about DOCX,
  Markdown, larger libraries or other representations.
