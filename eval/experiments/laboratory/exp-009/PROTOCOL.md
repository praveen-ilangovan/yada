# Experiment 009 protocol: familiarisation without explicit planning (qwen3.8-27b)

Written before any evaluated run (2026-12-21).

## Hypothesis

Explicit planning after familiarisation improves investigative performance beyond what familiarisation alone
achieves.

## Condition D, the only condition run

1. The existing system instructions and the original question (Experiment 005's Q2, verbatim).
2. **Familiarisation** with Experiment 008's prompt, exactly:
   > Familiarise yourself with the available documents and the context relevant to the user's question. Do not
   > attempt to answer the question or conduct the investigation yet.

   `bash` is offered, for up to 5 responses. As in Experiment 008, the stage ends at the model's first reply without
   tool calls or at the limit, and at the limit the fifth response's calls still run.
3. **No planning stage.**
4. The transition prompt, exactly: `Now carry out the investigation.`
5. The existing investigation loop, with its 20-response budget and existing completion.

The whole conversation (familiarisation reasoning, tool calls and outputs) stays in the conversation and in the
record.

## Fixed, identical to Experiment 008

- **Imported from Experiment 008's `run.py`, so identical by construction:** the prompts, the familiarisation limit,
  the profile, the collection and the question.
- **Model:** `qwen3.8-27b` at its garden profile, unchanged.
- **Collection:** `payments-r1000-with-context`.
- **Environment:**
  - image `yada-laboratory:001`;
  - the `bash` tool;
  - the system instructions;
  - the resource limits and output bound.
- **Not introduced:** new prompts, specialist guidance, further restrictions on familiarisation, or other harness
  changes.

## Harness change

- **`laboratory/agent.py`:** with `familiarise_prompt` and `proceed_prompt` but no `plan_prompt`, `proceed_prompt`
  follows familiarisation directly. Other combinations are unchanged; inconsistent combinations still raise
  `ValueError`.
- **Tests:** one new test covers this path, and the combination test was updated. 75 laboratory tests pass.

## Sessions

- **Evaluation:** three sessions, D1, D2 and D3, each with a fresh container and conversation. The model stays
  loaded throughout and is unloaded at the end.
- **Smoke run (validation, not evaluated):** one D session is run first to check the new path end to end against the
  real model (`runs/smoke-D/`). It is excluded from the results whatever its outcome.

## Evaluation (as Experiment 008, where applicable)

Recorded per session in the report:
1. **Familiarisation:** the information acquired (files, rows, `context.txt` and the £10,000 rule, the reply).
2. **Premature investigation** during familiarisation, recorded explicitly.
3. **Checks performed** in the investigation, including any split or near-threshold check.
4. **Discovery:** P1, P2 and P3, with their evidence (`../exp-006/expected.json`, via `expected.json`).
5. **The final answer:** accuracy, unsupported claims, and completion status.
6. **Metrics:** responses, tokens and elapsed time for familiarisation, investigation and combined.

**Comparison:** against Experiment 008's A, B and C, particularly C. C differs from D only in its planning stage.

## Limits, stated in advance

- **Exploratory evidence only:** three runs per condition.
- **The extra response:** C has one more model response than D, the planning call.
- **Separate runs:** D runs in a separate sitting (Experiment 009) from A, B and C (Experiment 008). Differences in
  machine state or time may contribute.
