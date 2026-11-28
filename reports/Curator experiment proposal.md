# Curator experiment 1: does question-aware curation beat our compaction?

*Proposal for review, 2026-11-27. Nothing has been built yet.*

## Hypothesis

At the same token budget, a history curated by an LLM that knows the question leaves the investigator better placed than our current compaction (AL-02) does:

- to answer the question; and
- to continue the investigation.

We accept that curation loses information. The question is only which approach loses the *right* information.

## Out of scope

- YADA integration, MapReduce or chunking, caching and scoring.
- Fallback behaviour.
- The curator's own context limit. Every history prefix in this experiment fits the curator's window.
- Running full investigations after curation. The probes below need only one model call each, with no harness.

## 1. Histories and questions

**Questions.** We use the five benchmark questions that have ground-truth evidence (`ground_truth/*.json`). Each has 6 to 14 evidence passages and 3 to 5 scored components. Together they cover four kinds of question:

| Question | Kind |
|---|---|
| W3 | analytical, one long novel |
| R4 | analytical, tension within a philosophy text |
| M4 | analytical, applying principles to a new case |
| X3 | cross-document |
| U4 | unanswerable (false premise) |

U4 matters because what is worth keeping there is the evidence that the premise is false. That is task-relevant, not answer-shaped.

**Histories.** For each question we take one real, long, tool-heavy trace from the benchmark runs already on disk, plus our failed gpt-oss 12K trace. Sizes are approximate, from the size of the session files.

| # | History | Size | Tool results | Why |
|---|---|---|---|---|
| H1 | W3, run-006 gpt62sol | ~210K | 42 | long, strong model, good evidence |
| H2 | R4, run-006 gpt62sol | ~450K | 78 | the longest; heavy repetition |
| H3 | X3, run-004 qwen36 | ~140K | 24 | cross-document |
| H4 | M4, run-005 qwen36 | ~74K | 11 | medium length |
| H5 | U4, run-005 qwen36 | ~110K | 16 | unanswerable |
| H6 | W3, AL-02 verification, gpt-oss with the 12K profile | ~240K | 32 | our real failure: repeats, never answered |

**Cut point.** We cut each history once, at the step where its rendered size first reaches about 60K tokens, or at its end if it never does. The curator and the baselines work on the history up to that step. Everything after the cut is used for scoring only, never shown to anyone.

A cut makes three things possible:

- the history fits the curator's window;
- it is 4 to 8 times the budgets below;
- the probes ask "what next?" at a point that is genuinely mid-investigation.

**Check before running.** A history qualifies only if at least 3 of its question's gold evidence passages appear, verbatim, in a tool result before the cut. This is checked by substring match. If a history fails, we pick the next-longest trace for that question.

**Optional: a different question on the same history.** We would curate H1 and H3 again with a different question about the same document, for example W1 instead of W3.

- If the output barely changes, the curator isn't really using the question.
- This adds 4 curations.

## 2. Curator model

**The model.** The curator runs on one of our hosted models (gpt-6.2-astra, gpt-6.2-sol, gpt-6-luna or gpt-5.6-luna; the choice is open point 1). Their documented context is about 1M tokens. Our shipped profiles cap them at 45,056 tokens, so the curator needs its own profile with a window of about 96K tokens. A 60K-token history then fits easily, so we test the curator's judgement, not how it copes with an overloaded window.

**Settings:**
- temperature 0.2 where the provider allows it; otherwise the provider's default, recorded
- the output limit from the profile

**What the curator receives:**
- the original question;
- the token budget;
- the history up to the cut, as one text transcript. Each step shows the model's message and tool calls, and each tool result carries its key `[R#]`, so passage keys `[S#]` inside results stay visible.

For this experiment, "access to the history" means the transcript is in the prompt. Tools to browse and search the history come later.

**Output contract.** The marker syntax below is fixed for the experiment only:

```
[Curated history: some earlier information is omitted here; all of it remains accessible.]
[VERBATIM R14] <exact text from result R14>
[CONDENSED from R3, R7, R9] <the curator's own words>
[STEP 6] <the model's message and calls, verbatim or condensed with markers as above>
```

**The investigator in the probes** is gpt-oss 20B, run locally (free). It is the model that suffers from AL-01, and the one the 32K profiles are for.

**Follow-up, not in this experiment:** gpt-oss as its own curator, on cuts of 24K tokens or less. That tells us whether local-only mode is viable.

## 3. Budgets

The budget limits the curated history only. The system prompt, tools and question are outside it. We test two budgets:

| Budget | Represents |
|---|---|
| **8K tokens** | the room for history under the 12K profile, which is where we fail today |
| **16K tokens** | the room for history under our standard 27,648-token prompt budget, after the essentials |

**Measurement:**
- All tokens are measured with the `o200k` tokenizer, not our estimate.
- There is no retry. An output over budget is recorded as a failure and still scored. This keeps the experiment honest about compliance.

## 4. Arms

| Arm | What it is | Model calls to curate |
|---|---|---|
| **A: compaction** | Our actual `build_context` (AL-02: stubs, `max_stubs`, dropped steps, the left-out note), applied to the same history at the same budget | none |
| **B: curator** | The LLM curator above | 1 |
| **C: keyword selection** (optional, cheap) | Keyword-scored excerpts, ranked against the question and the recent calls, packed into the budget, with keys | none |

**Same format for every arm.** Each arm's output is turned into the same text form and given to the investigator the same way: as one history block after the question. Differences then come from *what* was kept, not from how it was laid out.

**Why arm C.** It separates "knowing the question" from "using an LLM to judge". If C matches B, the LLM isn't earning its cost.

## 5. Evaluation criteria

These are fixed in advance.

### Primary measures: does the investigator do better downstream?

**1. Answer now.** The investigator is shown the arm's history and told to answer from what it has, citing keys.

- Each answer is scored on the question's components with the approved hybrid rubric, the same judging as the benchmark.
- This measures how well the information needed to *answer* survived.

**2. Next action.** The investigator is shown the arm's history and asked for its next single tool call. We take 3 samples per curated history.

| Measure | Scored how |
|---|---|
| **Repeat rate** | Is the proposed call the same tool with the same normalised arguments as a call already made before the cut? Deterministic. |
| **Re-request rate** | Does it read a passage `[S#]` that was already read in full before the cut? Deterministic. |
| **Productive rate** | Does it reach a gold evidence passage not yet seen before the cut? Checked against what the original run found after the cut, plus the gold passages. |

This measures how well the information needed to *continue* survived.

### Secondary measures: what does the curated history itself contain?

**3. Evidence retention.** Of the gold passages present before the cut, the share that is:
- shown verbatim; or
- cited by key inside condensed text (counted as half).

Deterministic.

**4. Reference fidelity:**
- the share of references that resolve to a real `R#`/`S#`;
- the share of `[VERBATIM]` blocks that are exact substrings of the result they name (normalised whitespace);
- the share of `[CONDENSED]` blocks with at least one source.

All three are deterministic. In addition, we read a sample of 10 condensed blocks ourselves to check they are faithful. That is cheaper and more trustworthy here than a judge model.

**5. Budget compliance.** Tokens out against the budget, and the overshoot rate.

**6. Contract adherence.** The curation notice is present, and verbatim and condensed text are distinguished.

**7. Cost and latency.** For each curation:
- input, output and reasoning tokens;
- wall time;
- cost at the profile's prices.

## 6. Size and cost

| | Count |
|---|---|
| Curations | 6 histories × 2 budgets × 3 repeats = **36**, plus 4 for the different-question test |
| Curator input | about 60–65K tokens each → about **2.5M** in total |
| Curator output | up to 16K each → under **0.6M** in total |
| Probes | 6 × 2 budgets × 3 arms × (1 answer + 3 next actions), plus repeats for the curator arm → about **200 local gpt-oss calls** (free; several hours) |
| Judging the answer probe | about 50 answers, with the benchmark's judging procedure |

The three repeats are there to show how much the curator varies from run to run, not to prove anything statistically. Before running, we confirm the curator's price per token and agree a spending cap.

## 7. How we read the result

Fixed in advance. With six histories this is a directional signal, not proof.

- **Supported:** at both budgets, the curator (B) beats compaction (A) on the answer-now score in at least 4 of 6 histories, and its repeat rate is no worse. References resolve at 95% or more, and verbatim blocks match at 95% or more.
- **Not supported:** the curator is no better than A on the primary measures. Or it wins only by producing unreliable references.
- **Supported, but the LLM isn't needed:** keyword selection (C) is within the curator's run-to-run spread on the primary measures. Then the next step is a cheaper curator, not a better one.

## 8. Open points for review

1. Is a hosted curator acceptable for this first experiment, given that local-only mode is tested later? If so, which model? A cheaper one (luna) keeps spending small; a stronger one (sol) tells us what curation can achieve at best.
2. Should arm C (keyword selection) be included? It costs no model calls for curating.
3. Should the different-question test (4 curations) be included?
4. Is the answer-now probe judged with the full hybrid procedure, or a lighter score on components alone?
5. The cut rule: one cut at about 60K, or two cuts per history (more data, twice the curator cost)?
