# Benchmark material not distributed

The public repository leaves out the evaluation material that reproduces the benchmark documents' text at length.
These files were removed from the tree and from the whole Git history on 2026-11-30, before the v0.1.0 release.
The maintainers keep them locally. Everything needed to read and check the scores is kept.

## What is excluded

| Material | Files in v0.1.0's tree | Why it reproduces text |
|---|---|---|
| Raw investigation logs, `results/**/session.json` | 112 | Every tool result, so every passage shown to the model |
| Evaluation packages' answers, `evaluations/**/answers/<Q>/<Q>-NN.md` | 177 (140 in `eval-2026-11-29/`, 37 in `hybrid-2026-11-26/`) | Each answer followed by the full text of the passages it cites |
| From history only: the curator experiment's runs and the context-window experiment's packages | (already removed from the tree) | Session histories and cited passages |

## Why

The nine benchmark PDFs were never in the repository. Several editions add their own material and state no licence,
so redistribution is not established (`README.md`, `manifest.json`). The excluded files carried that text in bulk.

**Measured:** every file version in history was compared with the benchmark text that YADA stored, by counting
matching 10-word sequences.
- The excluded files reproduce passages of up to 400 consecutive words, and up to about 229,000 matching sequences in
  a single log.
- Their content includes material that raises specific concerns:
  - The Problems of Philosophy: Russell died in 1970, so the text is public domain in the US but not everywhere.
  - Edition-added text: the Project Gutenberg licence header, and the Global Grey and Batoche notices.
  - RFC 9110 text: the IETF permits copying in full but not modification, and these logs hold modified excerpts.

## What is kept

- The questions, the ground truth and the hybrid rubric.
- The plans, the configurations and the scripts.
- Every answer as the model wrote it (`results/<run>/<Q>/answer.md`, `process.json`) and the run records
  (`run.json`).
- The assessment sheets, the sealed keys, the analyses and the reports, including every score, timing, token count
  and cost.
- The citation revalidation (`evaluations/eval-2026-11-29/revalidated/`).

After the exclusion, the longest benchmark passage anywhere in the repository or its history is 79 words, inside a
model's answer. Ground truth quotations are at most 50 words. These are short quotations within analysis. This is
our assessment, not legal advice.

## Consequences

- **The packages cannot be re-judged from the repository alone.** A judge needs the answers with their cited
  passages. The questions, rubric, sheets and keys are complete.
- **Scripts that read session logs** need the logs:
  - `eval/benchmark_metrics.py`;
  - `eval/revalidate_citations.py`;
  - `eval/build_evaluation_package.py`.

  Anyone with the benchmark PDFs can regenerate logs by running the benchmark, but a rerun gives new answers, not
  these.
- **Commit hashes changed** for the commits after the benchmark was added. Hashes cited in documents and records
  written before 2026-11-30 refer to the original history; `docs/history-rewrite-2026-11-30.md` maps them.
- `.gitignore` keeps these paths out of Git, so the local copies can stay in place.
