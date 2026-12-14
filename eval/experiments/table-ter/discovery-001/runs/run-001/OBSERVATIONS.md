# Discovery 001, run-001: observations for joint review

The numbers are in `RESULTS.md` (generated) and `results.json`. This note says what they show and what they cannot. It
recommends nothing about F.

## What was run

- **Configurations.** Two isolated libraries, D and E. Each holds the three approved representations (PGS, T03, T05)
  and nothing else, each table embedded whole as one unit.
- **Controls.** The caption and footnote of T03 are excluded (`../../DECISIONS.md`). Everything else was held constant:
  - Embedding: `qwen3-embedding:0.6b`, `num_ctx` 2048, YADA's query instruction. Every representation fit (642–1,154
    tokens), and each stored vector matched a fresh embedding (cosine ≥ 0.99997).
  - Search: YADA's `ExactCosineSearch` over all three units.
  - Analyser: `qwen3.6:35b-a3b` through the benchmark's 32k profile, unchanged, with YADA's default agent settings and
    tools.
  - Questions: the 16 approved questions and the 2 negative controls, each asked once per configuration.
- **Outcomes.** All 36 analyser sessions finished with an answer. No session paused or was resumed. 4 of 196 tool
  calls failed: the model passed a document key to `read_section`, then recovered.

## What the results show

1. **Direct semantic search cannot tell D from E at this scale.**
   - Every question ranked its expected table first in both configurations: 16/16, MRR 1.0. This is the saturation the
     proposal predicted for three unrelated tables.
   - The mean margin over the next table is the same: 0.323 for both.
2. **Margins differ by table, in opposite directions.** Mean margin, E minus D:

   | Table | Mean | Range | Questions where E's margin is lower |
   |---|---|---|---|
   | PGS (records) | −0.018 | −0.049 to +0.012 | 4 of 5 |
   | T03 (matrix) | −0.036 | −0.085 to −0.013 | 6 of 6 |
   | T05 (journeys in columns) | +0.062 | +0.044 to +0.099 | 0 of 5 |

   - Most per-question differences exceed the measured run-to-run noise of 0.0023 in score.
   - **The directions do not follow the proposal's "natural fit" column.** E was expected to suit T03 and suits T05;
     D was expected to suit PGS and suits T03 too.
   - With three tables, one embedding model and sighted questions, this is a pattern to examine, not a finding.
   - A plausible reading, not tested: E repeats every header path with every value. T05's headers carry the journeys,
     so E's repetition binds stops and times to journeys more often. T03's headers are bare years and quarters,
     repeated 54 times, which may dilute the region names.
3. **Absolute scores are not a relevance signal.**
   - The negative controls' best scores (N1 0.410 and 0.414 on T05; N2 0.423 and 0.419 on PGS) are higher than the
     scores of several truly relevant tables. H1 scored 0.340 (D) and 0.317 (E); H5 scored 0.404 (D) and 0.366 (E).
   - No threshold separates "relevant" from "not relevant" here in either configuration.
4. **The analyser found every expected table in both configurations, and rejected both negative controls in both.**
   - With three documents, discovery through search is barely needed. The analyser listed every document in 29 of 36
     sessions, read all three in 15, and made no search at all in 8.
   - So these analyser results measure reading three documents, not discovering one among many. At this scale they
     cannot show a discoverability limitation in D or E.
5. **The excluded caption shows in the answers, not in the rankings.**
   - T03 still ranked first for its six questions, because only three tables compete and its region and quarter
     words match.
   - But the analysers saw that the table does not say what it counts:
     - D, H1: "it is unclear whether these figures represent heat pump installations or some other metric".
     - D and E, H5: no title or label says what the values measure.
     - D, N2 called T03 "Quarterly regional sales data", an invented label.
     - E, H1 accepted the question's premise ("contains quarterly heat pump installation figures") without support.
       This is one sample each, so it may be sampling variance rather than a difference between D and E.
   - For H6 both analysers read "[p]" as "provisional" from general convention, and D said the document does not define
     it. The meaning came from the model, not the source.
   - These are source limitations (`DECISIONS.md`), not failures of D or E.
6. **Smaller observations.**
   - Some D answers that cite the timetable call it "D1" instead of D3 (S1, S3): the file name is right, the key wrong.
   - Answers often name the document without citing a passage, so the citation check reads "unverifiable": 3 such
     answers for D and 4 for E among the 16. This is why the analyser columns use read verdicts, not citation
     counts.

## What this run cannot establish

- **Whether D or E limits discoverability when tables compete.** With three tables there is nothing to compete with.
  Distractors were deferred by decision; any later difference between D and E would show first in the margins and in
  how many searches the analyser needs.
- **Anything about variance.** Each analyser question ran once per configuration. Semantic scores are stable to about
  0.002, but analyser behaviour is sampled (the profile sets no temperature or seed).
- **Anything about generality.** One embedding model, three tables (two synthetic), sighted questions written by the
  designer of D and E, and no long or wide tables.

## Preserved

- `run.json`: configuration, versions, input hashes, library checks.
- `semantic.json` and `semantic.first-pass.json`: two passes of the full rankings and scores.
- `analyser/<config>/<question>/`: `answer.md`, `process.json` and `session.json`, the last holding the full event
  log, every tool call with its arguments and results, and the search queries.
- `judgements.json`: the verdicts, each with the quote it rests on.
- `libraries/`: both scratch libraries, with the exact source files the analyser saw.
- `../../inputs.json`: hashes of the approved inputs, recorded before the run.
