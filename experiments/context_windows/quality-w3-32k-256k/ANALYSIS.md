# Why W3 quality differs across runs (2026-11-28)

**Scope:** W3 traces across three evaluations:
- run-005: the old harness, at 32K;
- the overnight evaluation (`al01-256k-curation-*`), at 256K;
- today's evaluation (`w3-32k-*`, `w3-256k-*`).

**Sources:** the stored `session.json` traces, the evidence coverage from `eval/benchmark_metrics.py`, and the
agent-judge sheets. No model was run.

**Caveats:**
- There is one answer per configuration.
- The judges were different agent instances.
- All these runs predate reasoning retention, AL-06 and AL-07.

## Scores (agent judge)

| Model | run-005 (32K) | Overnight (256K) | Today 32K | Today 256K |
|---|---|---|---|---|
| Gemma 4 | 0.96 | 0.96 | not submitted | 0.62 |
| Qwen3.6 | 0.79 | 0.69 | 0.72 | 0.40 |
| Qwen3.8 | 0.79 | 0.69 | 0.85 | 0.84 |

## What each run reached

W3's 14 evidence passages. *Read* means shown in full by a reading tool; *glimpsed* means only in search results.

| Run | Austerlitz sky (E1–E4) | First oak (E5–E6) | Second oak (E8–E10) | Final illness (E11–E14) | Calls / processes |
|---|---|---|---|---|---|
| Gemma 4, run-005 | E4 glimpsed | glimpsed | glimpsed | E11 glimpsed | 6 / 1 |
| Gemma 4, overnight | E3, E4 read | glimpsed | glimpsed | — | 8 / 1 |
| Gemma 4, today 32K | E1, E2 glimpsed | glimpsed | glimpsed | E14 glimpsed | 10 / 4 |
| Gemma 4, today 256K | none | glimpsed | glimpsed | none | 19 / 3 |
| Qwen3.6, run-005 | E1 read | read | read | E11, E14 glimpsed | 6 / 1 |
| Qwen3.6, overnight | E3, E4 read | read | E8 glimpsed | E12–E14 read | 8 / 1 |
| Qwen3.6, today 32K | E1, E2 read | read | E9, E10 read | E12–E14 read | 9 / 1 |
| Qwen3.6, today 256K | E3 glimpsed | glimpsed | read | none | 31 / 4 |

## Gemma 4

**Today at 256K (0.62): a retrieval failure, then an answer from memory.**
- It made 11 word searches for the Austerlitz scene ("Austerlitz sky", "Austerlitz lying sky", …). All returned
  nothing useful, because the sky passages do not contain the word "Austerlitz".
- Its one semantic search used the overnight run's exact query, "Prince Andrew lying on the battlefield of Austerlitz
  looking at the sky", and got the same five results:
  - an unrelated Chapter XXIV passage (p. 1287) ranked first;
  - Chapter XIX (p. 483, the E3–E4 scene) ranked fourth.
- Overnight, Gemma read that fourth result and scored 0.96. Today it read a different chapter.
- It used up its 8 steps twice and never reached the Austerlitz or final-illness passages. The answer then:
  - grounds the Austerlitz stage in the ferry passage (a grounding failure);
  - places the revelation of eternal love after the Austerlitz wound, not Borodino (a major error).

**Today at 32K (not submitted): a harness and runtime failure.**
- It reached enough evidence and wrote a prose answer, but did not call `submit_answer`.
- Offered only `submit_answer` while finalising, it replied eight times, across four processes, with reasoning that
  ended "I will now call `submit_answer`", then no text and no tool call.
- Its peak prompt was 39% of the budget, so context was not the cause.
- Two possible causes, neither confirmed:
  - the model ends its turn after reasoning without emitting the call, or Ollama drops it;
  - finalisation's instruction is a user message, and Gemma 4's renderer hides reasoning before the last user message.
- Finalisation repeats the same instruction. AL-06 and AL-07 do not cover this case, because an empty reply is not an
  error.

**run-005 and overnight (0.96).** Retrieval was partial. The readings Gemma chose still covered each stage, and its
reasoning was sound.

## Qwen3.6

**Today at 256K (0.40): an investigation driven by a false memory, then reasoning errors.**
- After three early searches, it spent about 30 calls looking for a deathbed scene it misremembered, "with Pierre,
  Natasha and the moon at the window". Its queries included "moon window dying" and "night moon shining window room
  Pierre".
- This took three step-limit pauses and four processes.
- It never read the Austerlitz or final-illness passages. The answer:
  - places the first oak before Austerlitz (a listed major error);
  - invents a passage;
  - moves the Austerlitz sky lines to Borodino;
  - includes a quotation the judge could not find in the passage cited for it.

**Today at 32K (0.72): the best retrieval of any run, minor reasoning errors.**
- It read the evidence for every stage.
- It lost points for minor chronology errors (the time of the second oak, the order of feelings in the final illness)
  and for some grounding.

**Overnight (0.69): partly an evaluation artefact.**
- Its answer cited S117 and S121 only in its prose. The old package therefore could not show those passages, and the
  judge deducted grounding for "death is an awakening", which S121 states verbatim.
- ADR 0001 has since fixed this. The remaining deductions were minor chronology errors.
- Qwen3.8 overnight (0.69) was affected the same way (S25 and S34). Without that artefact it scores a consistent
  0.84–0.85 today.

## Failures by type

| Type | Where | Cause |
|---|---|---|
| Retrieval: a query the tool cannot satisfy | Gemma 4, today 256K | Word search requires every word, and the sky passages do not contain "Austerlitz"; the query was repeated with small variations |
| Retrieval: ranking | Every Gemma 4 run | The semantic search ranks an unrelated passage first and the right chapter fourth; Book Three, Chapter XVI (E1) is not in the top five |
| Retrieval: corpus text | Every run (minor) | The PDF extraction dropped em dashes: "sky—the lofty sky" is stored as "skythe lofty sky", and 1 of 2,217 War and Peace passages keeps an em dash |
| Investigation driven by a false memory | Qwen3.6, today 256K | The model searched for a scene it misremembered until its steps ran out |
| Reasoning | Every Qwen3.6 run; Qwen3.8 (minor) | Chronology and attribution errors even when the evidence was read |
| Answering from memory without evidence | Gemma 4 and Qwen3.6, today 256K | Gaps filled from the model's own knowledge, producing the major errors |
| Harness and runtime | Gemma 4, today 32K | The finalisation loop: reasoning with no call, repeated across every resume |
| Evaluation artefact (fixed) | Qwen3.6 and Qwen3.8, overnight | Citations in the prose not resolved in the package, so grounding was deducted wrongly |

**Not shown to matter, but possible:**
- Earlier reasoning was dropped on every call before reasoning retention. That may explain repeated re-searching in long
  runs.
- 8 steps per process forces pauses and resumes. run-005's step limit is not recorded.
- Section labels do not name the book: "Chapter XVI" exists in several books, and both weak 256K runs read a
  "Chapter XVI".

The new limitations are recorded in `docs/agent-limitations.md` (AL-15 to AL-20, on `harness-dev`).
