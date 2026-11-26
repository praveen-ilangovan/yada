# Baseline: benchmark run-001 (2026-11-24)

The first run of YADA's reasoning agent on the benchmark: the five questions with verified ground truth
(W3, R4, M4, X3, U4). Later runs are compared against this one.

**Mean score 0.18** (component scoring 0/1/2, normalised 0-1; provisional, single non-blind judge).

| Question | Outcome | Score |
|---|---|---:|
| W3 Andrew's view of life (War and Peace) | answered | 0.10 |
| R4 Russell: induction and a priori knowledge | answered | 0.50 |
| M4 Mill on a seatbelt law | answered | 0.30 |
| X3 Federalist 78 in Loper Bright | interrupted (Ollama error 500) | 0.00 |
| U4 false premise (Russell) | answered, premise accepted | 0.00 |

## Configuration

- Code: commit `29e36de` (agent, sessions, `yada ask`), with the uncommitted benchmark tooling
  (`eval/setup_benchmark.py`, `eval/run_benchmark.py`, `eval/verify_ground_truth.py`).
- LLM: `gpt-oss:20b`, revision `17052f91a42e` (MXFP4), 32,768-token context, model defaults for sampling.
- Embeddings: `qwen3-embedding:0.6b`, revision `f2d9809d46a6`, FEU budget 512 tokens; exact cosine search.
- Agent limits: 8 model calls per run (paused runs resumed up to 3 times), 5 search results, 6,000-character reads.
- Data: `~/.local/share/yada-benchmark` (`make benchmark-setup`); collections `literature`, `reference`, `all`.

## Results and findings

- `run-001/`: W3, R4, M4, U4 (and X3 recorded as not runnable before the `all` collection existed).
- `run-001-x3/`: X3, in the `all` collection.
- `run-001/summary.md`: the run's findings; `run-001/scores.json`: every component's score with its reason.

Main findings: answers pass YADA's citation validation (keys exist) yet misstate or invert the evidence they cite;
investigations are shallow (W3 read nothing); the Federalist Papers' parse leaves essays' headings as empty
sections whose heading-only FEUs outrank content (X3); `gpt-oss:20b` produced malformed tool calls (X3) and
accepted a false premise it had itself identified (U4).
