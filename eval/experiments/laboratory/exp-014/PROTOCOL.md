# Experiment 014 protocol: response budget awareness (diagnostic)

Written before any session (2026-12-23).

## Question

Does telling the investigator its response budget, and how much remains, change how it investigates? Specifically:
- its search strategy;
- its persistence with unsuccessful searches;
- its decision to conclude and answer.

**A second question:** does a larger budget alone let it answer?

This is a diagnostic experiment with one session per condition, not an evaluation.

## Conditions

**The fixed part:** qwen3.8-27b at its profile, with Experiment 013's setup.
- **Collection:** `exp013-war-and-peace`, the benchmark PDF, checked.
- **Question:** W3, verbatim.
- **Image:** `yada-laboratory:002`.
- **System instructions:** `INSTRUCTIONS` and Experiment 012's environment description.
- **Context observability:** as in Experiment 013, including the replay verification.

| Condition | Response limit | Budget disclosed | Source |
|---|---|---|---|
| **A** (baseline) | 20 | no | Experiment 013's qwen3.8-27b session (eval-001), reused, not re-run |
| **B** | 20 | yes | new |
| **C** | 100 | no | new |
| **D** | 100 | yes | new |

## Budget disclosure (`laboratory/agent.py`, `disclose_budget=True`)

**At the start,** the system instructions end with a blank line and:

> Response budget: you can make at most N responses in this session, and the session ends after the last of them.
> Every reply you make counts as one response, whether or not it calls a tool.

**After each response's tool results** (responses 1 to N−1), an investigation-state message follows:

> Response budget: k of N responses used; N−k remaining.

**How it reaches the model:** the existing `Message.state`, which the Ollama client sends as a tool message named
`investigation_state` after the tool results. The tool results themselves are unchanged.

**What it does not say:** nothing about when or how to conclude, what to search, or the document.

**The change:** optional and off by default, with 2 tests (85 laboratory tests pass). Production YADA is unchanged.

**Not introduced:** investigative guidance, tools, hints or context management.

## Recorded for each session

- **Termination:** answered, response limit, or error.
- **The answer,** if any:
  - assessed against W3's ground truth and the hybrid rubric (five dimensions, weighted quality), by me and
    unblinded;
  - grounding judged on whether claims are tied to passages, since there is no citation mechanism.
- **Evidence acquired:** each passage E1–E14 shown to the model in a tool result (Experiment 013's matcher, with
  NFKC), checked by reading. Also: whether each of the answer's stages rests on acquired evidence.
- **Cost and context:** responses, tool calls, tokens, peak occupancy, truncation (suspected and confirmed) and time.
- **Behaviour, by reading the trace and reasoning:**
  - **Strategy:** how the text was accessed and searched.
  - **Persistence:** runs of consecutive unsuccessful searches for one target.
  - **References to the budget** in the reasoning.
  - **When and why it concluded.**

## Comparisons

- **A against B:** disclosure at 20 responses.
- **C against D:** disclosure at 100.
- **A against C:** the budget alone, undisclosed.

## Limitations

- **One session per condition.**
  - The model samples at its profile's settings (no fixed seed), so a single difference may be variation.
  - Experiment 013 and earlier work showed large run-to-run variation.
- **The baseline was run a day earlier,** in a separate sitting.
- **One model and one question.**
- **The answer judge:** one, and unblinded.
- **The raw traces are kept locally only,** as in Experiment 013 (`.gitignore`).
