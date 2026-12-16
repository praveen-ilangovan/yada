# Regression check after table indexing: the main evaluation's seven configurations (2026-12-16)

**Question:** has table indexing (table FEUs in place, random FEU IDs; `docs/table-indexing-plan.md`) lowered the
agent's investigative capability on the main evaluation suite?

**Answer: no regression attributable to table indexing was found**, on the three local configurations or the four
frontier ones (§ Frontier configurations). All 70 investigations answered. Mean answer quality moved within
single-sample variance, and the questions where it fell are questions whose searches return exactly what they
returned before table indexing (tool replay, below). One effect of table FEUs on retrieval was found, on H3 only, and
it did not lower H3's scores in either run. Table FEUs were used, and cited, in C8 by three frontier models.

## Configuration

| | Reference: `eval-20261129-<profile>` | This run: `regression-20261216-tables-<profile>` |
|---|---|---|
| Models | qwen3.6:35b-a3b, gemma4:31b, qwen3.8:27b at 262,144 (same digests) | same |
| Curation, budget | gemma4:31b at 262,144; 8 steps, up to 3 resumes | same (`run.sh local`'s command line, unchanged) |
| Questions | W3 R4 M4 X3 U4 N1 H3 X2 C8 U2 | same |
| Library | benchmark copy, old ingestion (no table FEUs) | benchmark copy re-ingested with the new ingestion (`~/.local/share/yada-benchmark-tables-20261215`): same documents, blocks and text FEU counts; 25 table blocks indexed as 25 table FEUs (RFC 9110 18, 9/11 Report 4, Origin 1, Problems of Philosophy 1) |

## Execution

| | Qwen3.6 | Gemma 4 | Qwen3.8 |
|---|---|---|---|
| Answered | 10 → 10 | 10 → 10 | 10 → 10 |
| Wall time (s) | 1,050 → 1,009 | 2,684 → 3,016 | 5,365 → 4,294 |
| Processes (resumes) | 19 → 18 | 13 → 12 | 12 → 11 |
| Model / tool calls | 124/126 → 121/132 | 61/54 → 65/58 | 46/87 → 52/87 |
| Input / output tokens | 2.12M/45k → 1.96M/43k | 605k/22k → 707k/25k | 678k/41k → 683k/36k |
| Largest prompt | 48,015 → 42,516 | 20,938 → 23,267 | 36,681 → 36,864 |
| Failed tool calls | 4 → 6 | 0 → 0 | 2 → 2 |
| Validation (new) | 7 valid, 2 partially valid, 1 unverifiable | 9 valid, 1 unverifiable | 9 valid, 1 partially valid |
| Ground truth read / shown (of 114) | 56/81 → 34/73 | 18/56 → 30/68 | 34/71 → 25/68 |

No curation, compaction, unrecoverable failure or embedding refusal.

## Answer quality (hybrid rubric, blind)

`hybrid/`: the old and new answers of each question mixed and shuffled in one package (60 items; old answers with
their revalidated citations, as the baseline), judged by five fresh agent judges, two questions each, as in the
2026-11-29 evaluation; sheets merged unchanged after two judges added four missing deduction texts (no score changed);
`validate_assessment.py`: valid; `analysis.json`: `analyse_hybrid_evaluation.py`.

| | Old (same judges) | New | Old, 2026-11-29 revised baseline |
|---|---|---|---|
| Qwen3.6 | 0.779 | 0.752 | 0.729 |
| Gemma 4 | 0.846 | 0.843 | 0.855 |
| Qwen3.8 | 0.931 | 0.879 | 0.904 |

Per question, old → new:

| | W3 | R4 | M4 | X3 | U4 | N1 | H3 | X2 | C8 | U2 |
|---|---|---|---|---|---|---|---|---|---|---|
| Qwen3.6 | 0.85→0.66 | 0.66→0.55 | 0.76→0.69 | 0.90→0.76 | 0.79→0.81 | 0.74→0.90 | 0.80→0.86 | 0.84→0.90 | 1.00→0.94 | 0.45→0.45 |
| Gemma 4 | 0.90→0.84 | 0.84→0.90 | 0.84→0.90 | 0.80→0.96 | 0.75→0.75 | 0.54→0.56 | 1.00→1.00 | 0.96→0.96 | 1.00→1.00 | 0.84→0.55 |
| Qwen3.8 | 0.86→1.00 | 1.00→0.66 | 1.00→1.00 | 0.92→0.92 | 0.85→0.85 | 0.86→0.65 | 1.00→0.92 | 0.94→1.00 | 0.94→1.00 | 0.94→0.78 |

Mean dimensions (0–4), old → new: correctness 2.8→2.6, 3.9→3.8, 3.6→3.4; grounding (citation correctness) 2.9→2.8,
3.3→2.9, 3.5→3.5 (Qwen3.6, Gemma 4, Qwen3.8).

## Do table FEUs displace relevant text FEUs?

**Tool replay** (`eval/experiments/table-indexing/replay_searches.py`; `runs/run-001/replay-searches.json`): every
recorded search of the 70 sessions of 2026-11-29 (all seven configurations; 298 `search_collection` and `list_feus`
calls) re-run on the old and the new index.

- Table FEUs appeared in **18 searches** (23 FEUs): H3 17, C8 6. Text FEUs dropped out of **8 searches** (12 FEUs): H3
  11, X3 1. Every search of W3, R4, M4, U4, N1, X2 and U2 returns the same FEUs on both indexes.
- In H3 (RFC 9110 redirects), **4 of the 11 displaced text FEUs hold ground-truth passages**; none of the 17 table FEUs
  does (by quote match). This is the one retrieval effect of table indexing on the suite.
- 13 scoped calls follow an earlier difference, so their keys may name other sections (a replay limitation).

**In this run's sessions:** table FEUs were returned in H3 and C8 only (Qwen3.6: H3 3, C8 1, none cited; Gemma 4: C8 1,
cited; Qwen3.8: none). H3's quality was 0.86, 1.00 and 0.92 (old 0.80, 1.00, 1.00).

**So the falls in R4, N1, W3 and U2 are not attributable to table indexing**: their searches return what they did
before, so the differences come from the models' own choices in one sample each (the 2026-12-05 regression found the
same kind of spread with an unchanged index).

## Frontier configurations

`run-frontier.sh`: `eval-2026-11-29/run.sh frontier` unchanged (GPT-6.2 Astra high, GPT-6.2 Sol high, GPT-5.6 Luna
high, GPT-6 Luna none; same questions, curator, budget, resumes and price file) apart from the data directory, the run
IDs (`regression-20261216-tables-<profile>`) and a $15 spend limit. Run 2026-12-16 09:56–10:09 UTC.

**Pre-flight** (OpenAI's billing pages, read 2026-12-16): the $100 credit grant of 2026-11-25 had $86.77 left,
expiring 2026-12-25; no payment method on file, so no top-up. All four models served (`/v1/models`), list prices
unchanged from `run-006-prices.json`. New since that file: models from GPT-5.6 on bill uncached input as **cache
writes** at 1.25× the input rate (30-minute retention, the default). The harness prices uncached input at the input
rate, so its ledger under-counts: 2026-11-29 billed $5.89 against a ledger of $4.74. The reviewers accepted a billed
cost of up to about $19 (the $15 ledger cap) and the original price file.

### Execution

| | Astra | Sol | GPT-5.6 Luna | GPT-6 Luna |
|---|---|---|---|---|
| Answered | 10 → 10 | 10 → 10 | 10 → 10 | 10 → 10 |
| Model time (s, sum) | 268 → 193 | 217 → 226 | 301 → 253 | 168 → 94 |
| Processes (resumes) | 10 → 10 | 10 → 10 | 10 → 10 | 12 → 10 |
| Model / tool calls | 38/69 → 39/76 | 42/98 → 49/96 | 47/93 → 45/85 | 59/56 → 49/45 |
| Input (cached) / output tokens | 513k (180k)/6.4k → 496k (185k)/6.5k | 617k (200k)/7.9k → 714k (236k)/8.1k | 793k (226k)/22k → 699k (216k)/19k | 890k (288k)/5.3k → 606k (236k)/5.1k |
| Largest prompt | 50,687 → 51,130 | 48,158 → 54,673 | 64,075 → 51,931 | 43,443 → 34,634 |
| Failed tool calls | 1 → 1 | 0 → 0 | 0 → 0 | 1 → 0 |
| Validation (new) | 10 valid | 10 valid | 9 valid, 1 partially valid (W3: a malformed key) | 10 valid |
| Ground truth read / shown (of 114) | 18/98 → 48/98 | 56/101 → 43/102 | 39/91 → 54/98 | 15/77 → 18/79 |
| Cost, ledger (USD) | 2.99 → 2.82 | 0.93 → 1.06 | 0.145 → 0.123 | 0.066 → 0.042 |

No curation, compaction, unrecoverable failure, spending stop or embedding refusal. **Cost:** ledger $4.05 (2026-11-29:
$4.13); **billed $4.92** (OpenAI's spend dashboard, 2026-12-16: Astra $3.44, Sol $1.29, GPT-5.6 Luna $0.13, GPT-6
Luna $0.04; cache writes $4.45 of it), 1.21× the ledger. Balance after the run about $81.85.

### Answer quality (hybrid rubric, blind)

`hybrid-frontier/`: built as `hybrid/` (old answers with their revalidated citations; 80 items, shuffled per question,
seed 202612162), judged by five fresh agent judges, two questions each, with the same prompt; sheets merged unchanged;
`validate_assessment.py`: valid, no warnings.

| | Old (same judges) | New | Old, 2026-11-29 revised baseline |
|---|---|---|---|
| GPT-6.2 Astra | 1.000 | 0.992 | 1.000 |
| GPT-6.2 Sol | 0.994 | 1.000 | 0.988 |
| GPT-5.6 Luna | 0.971 | 0.950 | 0.971 |
| GPT-6 Luna | 0.951 | 0.964 | 0.941 |

Per question, where old ≠ new: Astra X3 1.00→0.92; Sol M4 0.94→1.00; GPT-5.6 Luna W3 0.92→0.86, M4 1.00→0.86, U4
0.91→0.85, N1 0.94→1.00, C8 0.94→1.00, U2 1.00→0.93; GPT-6 Luna W3 0.94→0.96, R4 1.00→0.94, U4 1.00→0.94, N1
0.84→0.94, U2 0.88→1.00. Every other cell is unchanged (H3 1.00 for all four, old and new).

### Retrieval or model variability?

- **Table FEUs in the new sessions** (by text): C8 for all four models (the status-code table's 418 row); cited by
  Astra, Sol and GPT-5.6 Luna, whose C8 scores are 1.00. H3 for GPT-5.6 Luna (3 table FEUs, none cited; H3 1.00).
  U2 for GPT-6 Luna (the Origin of Species table, not cited; U2 0.88 → 1.00).
- **The falls** (Astra X3; GPT-5.6 Luna W3, M4, U4, U2; GPT-6 Luna R4, U4): the replay found every recorded search
  of W3, R4, M4, U4 and U2 unchanged for all seven configurations, and X3's one displaced FEU in GPT-6 Luna's session
  only (whose X3 score did not change). They are attributable to the models' choices in one sample each. The judges'
  deductions on the new answers (unsealed): Astra X3, the dissent presented as engaging Federalist 78; GPT-5.6 Luna W3,
  a malformed citation key with a drafting note left in, M4, an overstated passage and a partial core point, U4, the
  conclusion misstated as "cannot be proved", U2, a partial core point and padding; GPT-6 Luna R4, one claim not tied
  to its passage, U4, a partial core point. None concerns tables or a passage the new index stopped returning.
- No material difference: the largest per-question change is 0.14 on one answer, and the configuration means move by
  at most 0.021.

## Limitations

- One sample per question and configuration; the per-question changes are within the spread seen between repeated
  runs. The same five judges scored old and new, but their absolute scale differs from 2026-11-29's (third column).
- The frontier scores are near the rubric's ceiling (0.95–1.00), so the frontier half can show harm but hardly gain.
- The benchmark ledger prices uncached input at the input rate; OpenAI bills it as cache writes at 1.25×. Billed
  costs above are read from OpenAI's dashboard; the harness was not changed.
- The replay matches FEUs by text; ground-truth matching uses quote prefixes, a lower bound.
- The benchmark is nine long-form documents with few tables; it tests that table FEUs do no harm, not that they help.
