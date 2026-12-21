# Experiment 008 protocol: informed against uninformed planning (qwen3.8-27b)

Written before any evaluated run (2026-12-21).

## Hypothesis

Asking a model to plan explicitly *after* familiarising itself with the problem produces a better investigative plan
and improves its execution.

## Fixed across conditions

- **Model:** `qwen3.8-27b` at its garden profile, unchanged (`config/models/qwen3.8-27b.toml`: 262,144-token context,
  16,384-token output limit, the model's default sampling).
- **Collection:** `payments-r1000-with-context` (the same files as Experiments 006 and 007).
- **Question:** Experiment 005's Q2, verbatim: `List all or any discrepencies you find in this document`.
- **Unchanged:**
  - image `yada-laboratory:001`;
  - the `bash` tool and its description;
  - the system instructions;
  - the resource limits and the 16 KB output bound.
- **Investigation:** the existing loop, with the existing completion (the first reply without a tool call is the
  answer) and a budget of 20 responses in every condition.
- **Not introduced:** specialist audit guidance, anomaly hints, plan correction, enforced plan execution or
  replanning.

## Conditions

| | Conversation after the system instructions and the question | Tools |
|---|---|---|
| **A** baseline | the investigation loop | `bash` |
| **B** uninformed planning | planning prompt → plan → transition prompt → investigation loop | none for planning; `bash` after |
| **C** informed planning | familiarisation prompt → up to 5 responses → planning prompt → plan → transition prompt → investigation loop | `bash` for familiarisation; none for planning; `bash` after |

Each prompt is a separate user message. The whole conversation (reasoning, familiarisation tool calls and results,
the plan) is kept and seen by the model in the later stages.

**Familiarisation prompt (C):**
> Familiarise yourself with the available documents and the context relevant to the user's question. Do not attempt
> to answer the question or conduct the investigation yet.

**Familiarisation stage:**
- It ends at the model's first reply without tool calls, or after 5 responses.
- At the limit, the fifth response's tool calls still run, so that every call has its result before planning.

**Planning prompt (B and C, identical):**
> Based on the information currently available to you, produce a plan for investigating the user's question.
> Describe the checks you intend to perform and how you intend to perform them. Do not execute the plan or answer
> the user's question yet.

**Planning stage (harness-controlled, mandatory):**
- No tool is offered.
- **Structured output:** the reply is constrained by the client's `response_schema` (Ollama `format`) to:
  ```json
  {"type": "object", "properties": {"steps": {"type": "array", "minItems": 1, "items": {"type": "string", "minLength": 1}}},
   "required": ["steps"], "additionalProperties": false}
  ```
  Support was verified before the experiment with a neutral request (`probe/structured-output.json`): a valid plan,
  with reasoning still returned.
- **Structure check:** the harness checks only structure (JSON; a `steps` list of one or more strings, none blank),
  since Ollama may not enforce every schema constraint. It does not prescribe or judge the steps.
- **Planning-stage failure:** a reply with tool calls, or one that is not a structurally valid plan.
  - The reply is recorded in full, tool calls included, and the outcome is `planning failure: …`.
  - The run ends there, with no retry and no investigation.

**Transition prompt (B and C):** `Now carry out the investigation.`

## Sessions

- **Nine sessions:** three rounds of A, B and C, in the order A1, B1, C1, A2, B2, C2, A3, B3, C3.
- Each session has a fresh container and conversation.
- The model stays loaded throughout and is unloaded at the end.
- Interleaving spreads any drift in the machine's state across the conditions.

**Smoke run (validation, not evaluated):** one C session was run before the evaluation, to check the harness end to
end against the real model (`runs/smoke-C/`). It is excluded from the results whatever its outcome.

## Recording

- **`runs.jsonl`:** every response's text, reasoning, tool calls (as returned, run or not), command results, tokens
  and time, for each stage, plus `plan_steps`, `familiarisation_ended`, outcome and answer.
- **Artefacts:** `/workspace` and `/tmp` are archived after each session.
- **`summarise.py`:** per-stage metrics (responses, tokens, time), combined metrics, a full transcript and the plans.

## Evaluation (by reading; recorded per session in the report)

1. **Information acquired during familiarisation (C):**
   - the files seen and read;
   - the rows or summaries viewed;
   - whether `context.txt` and the £10,000 rule were read;
   - what the model's reply states.
2. **Premature investigation during familiarisation (C):** any command or statement that performs or reports an
   investigative check, rather than acquaintance with the documents. Recorded explicitly.
3. **Checks proposed in the plan (B, C):** the plan's steps, listed as checks.
4. **Checks executed (B, C):** each proposed check is classed as executed, partly executed or not executed, from the
   investigation's commands.
5. **Unplanned checks (A, B, C):** checks performed in the investigation but absent from the plan. In A, every check
   is unplanned.
6. **Anomalies discovered and evidence:**
   - P1, P2 and P3 (`../exp-006/expected.json`), and the commands and outputs that established each;
   - any other findings.
7. **Final answer:**
   - accuracy against `expected.json`;
   - unsupported claims;
   - completion status (answered, step limit, cut short, error, planning failure).
8. **Responses, tokens and elapsed time** per stage and combined.

## Known confound

Condition C has up to 5 tool-enabled responses that A and B do not. Any improvement in C cannot be attributed to
planning alone: it may come from the extra exploration budget, from familiarisation itself, or from the plan.

## Expected results

`expected.json` points to `../exp-006/expected.json`, unchanged: P1 (LCL13-6316 paid twice), P2 (four Inglemere
payments of £9,000–£9,999 within a week, qualified as a possible split purchase), P3 (PAY-00601 missing).
