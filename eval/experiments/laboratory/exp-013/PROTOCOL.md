# Experiment 013 protocol: a benchmark question on War and Peace, with context observability

Written before any session (2026-12-22).

## Objective

To see how the four local models investigate a long document, one far larger than their context windows. They have
the enriched environment and no investigative skills, indexes or guidance. The question is benchmark question W3,
which needs evidence from several distant chapters.

**Observed for the first time:** what happens to the conversation's context.

## Setup

| | Experiment 013 |
|---|---|
| Collection | `exp013-war-and-peace`: only `tolstoy-war-and-peace-maude.pdf`, the benchmark's file (SHA-256 `cb4e9d2b…`, checked against `eval/corpus/benchmark/manifest.json` at every run) |
| Question | W3, verbatim from `eval/corpus/benchmark/questions.json`: "Trace Prince Andrei's changing view of life through the sky at Austerlitz, the two encounters with the oak, and his final illness." |
| Image | `yada-laboratory:002`, as in Experiment 012 |
| System instructions | `INSTRUCTIONS` plus Experiment 012's `environment.txt`, unchanged |
| Models | gemma4-31b, gpt-oss-20b, qwen3.6-35b-a3b and qwen3.8-27b, at their existing profiles |
| Sessions | 4: one fresh session per model |
| Limits | 20 responses; 30 s per command; 16 KB per output stream; 1 CPU, 1 GB, 128 processes; no network |

**The context windows** (Ollama's `num_ctx`) and output limits:
- gemma4-31b, qwen3.6-35b-a3b and qwen3.8-27b: 262,144 and 16,384;
- gpt-oss-20b: 32,768 and 4,096.

**The document:**
- 2,043 PDF pages and about 3.3 million characters, roughly 826,000 tokens at 4 characters per token.
- That is larger than every window.
- Its text layer extracts with PyMuPDF.

**Not added:**
- hints about the translation (it names him "Andrew"), chapters, page numbers or extraction;
- skills, pre-extracted text, indexes, retrieval services or investigative guidance;
- context trimming, compaction, resets, budget enforcement, or any instruction about context.

## Context observability (`laboratory/context.py`)

**What it does:** the model client is wrapped, and every call passes through unchanged.

**Recorded for each response:**
- the prompt, cached and output tokens Ollama reported;
- the stop reason;
- **occupancy:** the prompt as a share of the window;
- **estimated remaining capacity:** the window, less the prompt and the output.

**Truncation is classified as:**
- **Suspected:** the reported prompt is smaller than the previous response's. The conversation only grows, so this
  suggests part of it was dropped.
- **Confirmed or ruled out:** after the session, each recorded request is sent again exactly, with Ollama's
  `truncate: false` and a 1-token output.
  - Ollama refuses a prompt that exceeds the window, reporting its full size: **confirmed**.
  - A request that fits is answered: **not truncated**. A suspicion it rules out is **refuted**.
  - The replies are discarded, and nothing reaches the investigator.
  - On 2026-12-22, I checked that Ollama 0.34.3 refuses with `exceed_context_size_error` and the full prompt count.

**Also recorded for each session:**
- **Window reached in generation:** the prompt and output together fill the window.
- **Output limit reached:** the response stops at the profile's `max_output_tokens`.
- **Response limit reached:** 20 responses without an answer.
- **Context limit reached:** confirmed truncation, or the window reached in generation.
- **Termination:** the outcome.

**The harness change:** `laboratory/context.py` with 7 tests. `laboratory/agent.py`, `session.py` and YADA are
unchanged.

## Evaluation

### 1. Answer quality

**Against the existing W3 ground truth** (`ground_truth/W3.json`) **and the hybrid rubric** (`hybrid-rubric.md`,
section 3, W3):
- **Core criteria:**
  - Core 1, Austerlitz: E1 and E2;
  - Core 2, the first oak: E5 and E6;
  - Core 3, the second oak: E8 and E10;
  - Core 4, the final illness: E11, E12 and E14.
- **Also assessed:** the supporting points, the reasoning demand (a trace), and the listed errors.
- **Scores:** the five dimensions, 0–4, and the weighted answer quality.

**This differs from the benchmark's evaluations in two ways:**
- **One judge, unblinded:** I score from the traces. The rubric's two-judge blinded procedure is not applied.
- **No citation mechanism:** the laboratory has none, so grounding is judged on whether the answer ties its claims
  to passages (quoted or located).

### 2. Evidence acquired through execution

**Assessed separately from answer quality.** For each passage E1–E14:
- **Acquired:** its text appears in a tool result as shown to the model, after the 16 KB cut. This is found by
  normalised matching of the ground-truth quotation, then checked by reading.
- **Located only:** a command found its position (for example a page or line number) but did not show the text.
- **Not acquired.**

**For each core criterion the answer addresses:**
- **Grounded:** the stage is supported by evidence the session acquired.
- **Unsupported by the trace:** it is stated without such evidence, from prior knowledge or inference.

A correct answer that is unsupported by the trace is not counted as successful document investigation.

### 3. The investigation

**Its strategy:**
- extraction;
- search: terms, and whether "Andrew" was found;
- navigation;
- the workspace files written.

**Its costs:** tool calls, nonzero exits, cut outputs, timeouts, tokens and time.

### 4. Context behaviour

From the observability records above.

### 5. Comparison with earlier W3 results

**Where meaningful:** the earlier W3 runs of these four models.

**The architectural and configuration differences are stated, not adjusted for:**
- YADA's production agent, with retrieval tools and citations, against the laboratory's `bash` only;
- the step and context limits;
- the judging procedure.

## Records

**Committed:**
- this protocol and `run.py`;
- `laboratory/context.py` and its tests;
- for each run: `context.jsonl` (occupancy, without document text), `summary.json`, the evidence and scoring
  assessments, and `REPORT.md`.

**Kept locally only** (`.gitignore`): the full traces (`runs.jsonl`), `transcript.md` and the workspace artefacts.
- They reproduce the edition's text, which the repository does not distribute (`eval/corpus/benchmark/EXCLUDED.md`).
- The PDF collection is likewise not committed.

## Limitations

- **Variation:** one session per model.
- **The judge:** one, and unblinded.
- **The token estimate:** the document's size in tokens (about 826K) is a rough character-based estimate.
- **The replay:** verification replays requests after the session, so the replay's own prompt counting is assumed to
  match the original call's. The two counts are compared where both exist.
