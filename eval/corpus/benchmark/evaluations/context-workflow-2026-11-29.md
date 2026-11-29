# Context workflow evaluation (2026-11-29)

Two targeted runs of the one context management workflow (ADR 0004, harness-dev `6f8fdef`): the complete eligible
history sent unchanged while it fits, curated when it does not, compacted only if curating fails.

## Setup

- **Investigator:** Qwen3.6-35B-A3B (`qwen3.6:35b-a3b`, Ollama) at a 32,768-token window, 4,096 output tokens; prompt
  budget 27,648 tokens.
- **Curator:** `gemma4:31b` at 262,144 tokens.
- **Limits:** 8 steps per run, up to 3 resumes; the overnight run's data copy
  (`~/.local/share/yada-benchmark-overnight-20261129`).
- **Runs:**
  - `results/ctx-workflow-w3-qwen36-32k/`: W3, with `eval/run_benchmark.py`, as overnight;
  - `results/ctx-workflow-multiturn-qwen36-32k/`: three turns in one session, with `eval/run_multiturn.py`
    (W3; Pierre compared with Andrei; the passages cited earlier, quoted).

## Results

| Run | Turn | Processes | Time | Tool calls | Curations | Outcome |
|---|---|---|---|---|---|---|
| W3 | 1 | 2 (step limit, resumed) | 11.8 min | 19 | 1 | answered, 7 citations, valid |
| Multi-turn | 1 | 2 (step limit, resumed) | 11.1 min | 21 | 1 | answered, 5 citations, valid |
| Multi-turn | 2 | 1 | 4.2 min | 5 | 1 | answered, 12 citations, valid |
| Multi-turn | 3 | 1 | 3.0 min | 4 | 1 | answered, 3 citations, valid |

No curation failed; no compaction, empty reply or `context_limit` pause occurred. Overnight, W3 at 32K took
17.5 minutes and three processes.

### Curations

| Run, turn | Context needed | Selected | Selected tokens | Outcome | History | Time |
|---|---|---|---|---|---|---|
| W3 | 30,701 | 36 of 48 events | 32,670 | condensed once | 561 tokens | 542 s |
| Multi-turn 1 | 28,543 | 21 of 27 | 28,851 | condensed once | 516 tokens | 530 s |
| Multi-turn 2, first call | 43,515 | 2 of 66 (E1, E66) | 1,013 | as selected | 1,013 tokens | 152 s |
| Multi-turn 3, first call | 53,535 | 2 of 90 (E66, E91) | 2,264 | as selected | 2,264 tokens | 98 s |

E1 is turn 1's question, E66 its answer, E91 turn 2's answer.

## Checks

1. **The complete history is sent unchanged while it fits.** Within each turn, the input the provider reported grew
   with every call and never fell without a curation before it. Turn 2's first call needed 43,515 tokens: turn 1
   whole. Not exercised: an earlier turn that fits being sent unchanged (turn 1 alone exceeded the budget); unit
   tests cover it.
2. **Curation runs only on overflow.** All four curations followed a context over the budget (28,543 to 53,535
   against 27,648); no other call was curated.
3. **The investigation continues after reduction.** Every curation was followed by more tool calls (5, 6, 5 and 4)
   and a final answer; after each, the input fell to 7,508–8,904 tokens.
4. **Original evidence stays reachable.** All 49 tool results are stored whole. Read back offline through the event
   tools: E13, a turn-1 result of 17,544 characters the turn-2 curation left out, and a `search_events` over turn 1.
5. **Final answers and citations.** Every answer kept exactly as given; all four validated `valid`, no warnings. Keys
   from earlier turns still resolve in later turns.

## Limitations

- **Condensing is slow and drastic.** Each condensing curation took about 9 minutes and reduced about 30,000 tokens to
  about 550: more time than the rest of its turn, and most of the detail.
- **Earlier evidence is reachable but not reached.** For turns 2 and 3 the curator kept only earlier questions and
  answers. Asked for "the passages you cited earlier", turn 3 searched again and cited S20 and S157, not cited before,
  with S152 from turn 2. The investigator never called `read_event` in any turn.
- **Citations from earlier turns validate without their content.** A key shown in an earlier turn is valid even when
  the current view no longer holds what it names (turn 2 cites turn-1 keys it saw only in turn 1's answer). Validation
  checks that a key was shown in the session, not what the model saw last.
- **Keys outside square brackets are not citations.** Turn 1 of the multi-turn run wrote `(S128)`, `(S145)` and
  `(S1, S141)`; they are not counted.
- **The step limit still splits investigations.** Both W3 runs paused after 8 steps and needed a resume.
- **Scope.** One model, one window, one session; the answers are not scored for quality. The cross-turn case where an
  earlier turn fits whole is not exercised with a model, nor are compaction (curation never failed) and a round larger
  than the context.
