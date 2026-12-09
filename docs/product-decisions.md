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

## 2026-12-05: Model selection per turn, from the backend's profiles

**Status: locked.** Agreed by Praveen (with Harvey and Donna) and Mike after reviewing the session composer.

**Replaces** the selection rule in the entry of 2026-11-30 above: in the application, a person now chooses the models
for each turn, so "YADA runs whichever model profile is selected (`YADA_LLM_PROFILE`)" holds for the command line and
evaluations only. **Confirms** the withdrawal of 2026-11-30: there are no investigation modes (no Local, Standard or
Pro, no mode-to-model associations, locality flags or per-mode preferences), as modes would not change how an
investigation runs and model profiles already own their configuration. Decisions 1, 2, 6 and 7 of 2026-11-27 stand.

### Decisions

1. **Model profiles are defined in the backend** (`config/models/`). Each owns its model-specific configuration and
   budgets. The application discovers the profiles through the API; it never creates or edits them.
2. **A profile may declare a curator configuration**, used when the profile serves as the curator; for now only
   `gemma4-31b` does. It is separate from the investigator configuration. Duplicating values between the two is
   acceptable; nothing is inherited or merged. The curation configuration that was evaluated (`gemma4:31b`: a 262,144-token window, 24,000 output tokens,
   its sampling) is preserved. Only Ollama-based curation is supported.
3. **The composer** offers an investigator dropdown, with a curator dropdown under advanced options. Both are chosen
   per turn. A conversation's collection stays fixed.
4. **The last investigator and curator selected are remembered in the database,** across conversations and restarts,
   from the moment they are selected. On first launch, the first item of each list is selected; lists are in
   alphabetical order of display name. Settings has no section for model defaults.
5. **Each execution attempt records its configuration.** Every run of a turn (its start and each resume) persists the
   resolved investigator and curator configuration, as snapshots without credentials or secrets. A later change to a
   profile never changes what was recorded.
6. **Resuming.** By default, a resume uses the configuration its turn last ran with. A person may explicitly substitute
   either model before resuming; that substitution also becomes the remembered selection. Earlier snapshots are kept,
   not overwritten. Switching models across resumes must work, including between models whose context budgets
   differ. Models are never substituted automatically. A turn recorded before snapshots existed resumes with the
   remembered selection; clicking Resume is confirmation enough.
7. **Availability is kept simple.** There are lightweight checks on selection where practical: for an Ollama profile,
   whether its server lists the model; for a hosted profile, only whether a key is configured, with no network call.
   An earlier check never disables Ask or Resume: the operation is attempted, and a failure is reported gracefully,
   the person's work is kept, and they choose another model explicitly. There is no background monitoring, no test
   inference call, no prediction of local models' memory needs, and no automatic substitution.
8. **Analysis details** show the investigator and curator configurations of the investigation. Where models were
   substituted across resumes, they show the configuration history and which models actually took part. They
   distinguish the configured curator from whether curation actually took place.
9. **Curation falling back to compaction** when curating fails is the harness's existing context management, not a
   model substitution. It stays unchanged, as does the rest of the investigation harness.
10. **The command line and benchmarks are unchanged:** they keep the environment-based configuration
    (`YADA_LLM_PROFILE`, `YADA_CURATOR_*`) and the evaluation workflow.

### Out of scope

Credits, billing, pricing tiers and cost limits; a hosted (non-Ollama) curator; a model profile management UI;
changes to investigation tools, retrieval, FEUs or embeddings; any mode infrastructure.

## 2026-12-05: No Settings for now

**Status: locked.** Decided by Praveen (with Harvey and Donna) after reviewing an inventory of the application's
configuration.

**Supersedes** the Settings requirements of the original design brief (`docs/design/system/README.md`, experience 3:
"investigation models, providers, embeddings, the curator and API credentials") and the Settings entry in the
sidebar described in ADR 0012. The application has no Settings view, and its sidebar no Settings entry.

### Decisions

1. **Model selection and preferences are handled by the composer** (the entry above): the models are chosen per
   turn, and the last ones chosen are remembered.
2. **API credentials stay in `.env`** (`YADA_LLM_API_KEY`). The application has no credential management.
3. **All other configuration stays where it is:** the environment and `.env` (`YADA_*`), the model profiles
   (`config/models/`), and the code.
4. **Nothing is built for Settings:** no settings infrastructure, no API endpoints, no user interface.
5. **Settings is revisited when there is a genuine product requirement.** What ADR 0013 deferred until Settings exist
   (generating session titles, S8, and how changed settings reach the worker) stays deferred.

## 2026-12-10: Every library has a default collection

**Status: locked.** Decided by Praveen (with Harvey and Donna) to simplify the first-time experience: no collection
has to be created before a first analysis.

1. **One default collection per library**, initially named "All docs": a real, persisted collection, identified by a
   stored designation, never by its name. It can be renamed and emptied, not deleted.
2. **Documents join it automatically** when they first become ready, in the backend (the CLI, the API and the web
   application alike), once: a document taken out of it is never added back by restarts, retries or reprocessing.
   Only ready documents belong to collections, as before; its other memberships are untouched.
3. **It is a working collection**, not a view of every document: sessions and retrieval treat it like any other.
4. **Existing libraries** get it by migration, holding every document ready then; their collections are kept.
5. **The first-time experience:** an empty library (no documents, only the empty default collection) still shows the
   welcome, with upload first; New session's welcome says documents are added to the default collection.

Implementation: ADR 0009 ("The default collection") and ADR 0011 (joining it on ingestion).
