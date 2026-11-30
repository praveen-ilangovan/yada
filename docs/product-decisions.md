# Product decisions

Decisions recorded here are locked: they change only by a new, dated entry that says what it replaces and why.

## 2026-11-27: A session is bound to one collection

**Status: locked.**

A session investigates one collection. This is an intentional architectural decision, not a limitation of the agent
or harness, and is not tracked as one (`agent-limitations.md`).

- A question whose documents span collections is asked in a collection that holds all of them (as the benchmark's
  `all` collection does for X3).
- The agent and harness are unchanged by this decision.

## 2026-11-27: Model-agnostic investigation modes

**Status: locked.** Informed by run-005, run-006 and hybrid evaluation 1
(`eval/corpus/benchmark/EVALUATION-PHASE-2026-11.md`).

### Decisions

1. **YADA remains model-agnostic.** The agent depends only on the `Llm` contract (`src/yada/llm.py`); a model is a
   configuration (provider, model, reasoning effort), never a code path.
2. **One agent for every mode.** All investigation modes use the same agent, harness, tools and retrieval
   infrastructure. A mode differs only in the model it runs.
3. **Users choose the mode for the task.**
4. **Credits.** Local consumes no credits; Standard and Pro consume credits.
5. **Current model candidates:**

   | Mode | Candidates | How it runs today |
   |---|---|---|
   | **Local** | Gemma 4, Qwen3.8 | Ollama on the user's machine |
   | **Standard** | GPT-6 Luna, without reasoning | OpenAI, reasoning effort `none` |
   | **Pro** | GPT-6.2 Sol, GPT-6.2 Astra | OpenAI Responses API, reasoning effort `high` (Chat Completions refuses tools with reasoning on these models) |

6. **Model selection evolves through continuous evaluation.** Candidates are confirmed, replaced or added by
   evaluation results, not assumption.
7. **Every existing benchmark model stays under evaluation**, alongside new candidates, under the same conditions.

### Why (evidence)

Three judges, three-judge mean end-to-end quality under the hybrid rubric; one run per model, five questions:

| Model | Mode | Quality | Benchmark cost (run-006) |
|---|---|---|---|
| GPT-6.2 Astra | Pro | 1.000 (ceiling) | $1.42 |
| GPT-6.2 Sol | Pro | 1.000 (ceiling) | $4.19 |
| GPT-6 Luna, no reasoning | Standard | 0.924 | $0.01 |
| Gemma 4 | Local | 0.888 | none (local) |
| Qwen3.8 | Local | 0.867 | none (local) |

All three judges ranked these identically. The same agent produced every answer: the quality differences are the
models'.

### Consequences and open questions

- **Not decided here:** credit prices, a mode's default model when it has two candidates (Local, Pro), and how a user's
  mode choice is presented.
- **Not built yet:** mode selection is today a matter of configuration: a model profile per candidate
  (`config/models/`: `gemma4-31b`, `qwen3.8-27b`, `gpt-6-luna`, `gpt-6.2-sol`, `gpt-6.2-astra`), selected with
  `YADA_LLM_PROFILE` (updated 2026-11-27 for AL-03; previously separate `YADA_LLM_*` settings). The agent and harness
  are unchanged by this decision.
- **Known limits of the evidence** (see the close-out): one run per model; Sol and Astra saturate the benchmark, so it
  cannot yet say which belongs in Pro; Gemma 4 and Qwen3.8 are within run-to-run noise of each other; two harness gaps
  affect results (fixing them is a separate change).
- **Pro's cost varies by investigation**: Sol spent $3.10 on one long question; budgets per mode will need limits.

## 2026-11-30: Investigation modes and credits withdrawn

**Replaces**, in the entry of 2026-11-27 above ("Model-agnostic investigation modes"), the planned Local, Standard
and Pro modes, their credits and their model candidates (decisions 3 to 5, and the consequences and open questions
about modes). None of it was built, and it is not part of v0.1.0. Decisions 1, 2, 6 and 7 stand, with "every mode"
read as "every model": YADA runs whichever model profile is selected (`YADA_LLM_PROFILE`, with no default).
