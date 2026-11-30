# Product decisions

Decisions recorded here are locked: they change only by a new, dated entry that says what it replaces and why.

## 2026-11-27: A session is bound to one collection

**Status: locked.**

A session investigates one collection. This is an intentional architectural decision, not a limitation of the agent
or harness, and is not tracked as one (`agent-limitations.md`).

- A question whose documents span collections is asked in a collection that holds all of them (as the benchmark's
  `all` collection does for X3).
- The agent and harness are unchanged by this decision.

## 2026-11-27: YADA is model-agnostic, with one agent

**Status: locked.** Informed by run-005, run-006 and hybrid evaluation 1
(`eval/corpus/benchmark/EVALUATION-PHASE-2026-11.md`).

1. **YADA remains model-agnostic.** The agent depends only on the `Llm` contract (`src/yada/llm.py`); a model is a
   configuration (a model profile in `config/models/`: provider, model, bounds, reasoning effort), never a code path.
2. **One agent for every model.** Every model uses the same agent, harness, tools and retrieval infrastructure, so
   differences in quality are the models'.
3. **Models are chosen by evaluation.** Every benchmark model stays under evaluation, alongside new candidates, under
   the same conditions; the current results are the v0.1 baseline
   (`eval/corpus/benchmark/evaluations/eval-2026-11-29/REPORT.md`).

## 2026-11-30: Investigation modes and credits withdrawn

**Replaces** the rest of the entry of 2026-11-27 ("Model-agnostic investigation modes"): the planned Local, Standard
and Pro modes, their credits and their model candidates. None of it was built, and it is not part of v0.1.0. YADA
runs whichever model profile is selected (`YADA_LLM_PROFILE`, with no default). The withdrawn entry is in the Git
history (`768dc6d`).
