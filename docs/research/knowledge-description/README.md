# Knowledge description: research

YADA's research into describing the knowledge an artefact contains, starting with tables. Status: the research plans
(Tracks A and B) remain drafts for joint review (2026-12-11). **Table discoverability, phase 1, is complete (2026-12-14):**
its approved decisions (the searchable representation of a table per format) and consolidated evidence are in
[`TABLE-DISCOVERABILITY.md`](TABLE-DISCOVERABILITY.md). Nothing else here is an approved design.

| File | What it is |
|---|---|
| [`JOURNAL.md`](JOURNAL.md) | The research journal: questions, hypotheses, experiments, observations, understanding and decisions, in order |
| [`TRACK-A-table-descriptor.md`](TRACK-A-table-descriptor.md) | Research plan, Track A: the standalone table descriptor |
| [`TRACK-B-tabular-access.md`](TRACK-B-tabular-access.md) | Research plan, Track B: reliable tabular knowledge access for YADA's tools |
| [`TABLE-DISCOVERABILITY.md`](TABLE-DISCOVERABILITY.md) | Decision record, table discoverability phase 1 (complete): approved searchable representations, evidence, limitations, corrections, open questions, deferred research, artefacts |
| This file | Organisation, the journal convention, and the map of shared assets, dependencies and integration points |

Experiments and their data stay where they are run (`eval/experiments/<name>/`); this folder records the reasoning and
points to them.

## Journal convention

Light on purpose: one file, appended to, never rewritten.

- **One entry per event that changes what we know or intend:** a question posed, a hypothesis stated, an experiment
  designed, run or analysed, an observation, a decision, a change of understanding. Not every working step.
- **Append only.** An entry is never edited once recorded, except to fix a broken link or a typo. A later finding that
  revises an earlier one is a new entry that names the one it revises (`Revises J-007`); the earlier text stays as it
  was, so superseded hypotheses and interpretations remain visible.
- **Entry heading:** `## J-NNN · YYYY-MM-DD · Title`. The date is the event's date, in UTC as the records give it.
- **Entry header lines:**
  - `Kind:` question, hypothesis, experiment, observation, decision, understanding (one or more);
  - `Record:` **contemporaneous** (written at the time) or **reconstructed** (written later from the sources listed,
    with the date it was reconstructed);
  - `Sources:` the artefacts the entry rests on (paths, run IDs, commits, the date and time of a brief);
  - `Status:` for hypotheses and interpretations only: open, supported (preliminary), not supported, superseded by J-NNN.
- **Body:** what happened or was established, then, where it applies, a short `Interpretation` paragraph labelled as such,
  so facts and readings stay apart.
- **Hypothesis index** at the end of the journal: the one part that is updated in place, as an index of where each
  hypothesis was stated and where its status changed. The entries remain the record.
- **Who writes it:** Mike (the coordinating agent) drafts entries as events happen; Harvey and Donna (the reviewers)
  correct or annotate them in review. Annotations are added as a dated line, not by rewriting.

## Shared assets, dependencies and integration points

### Assets

| Asset | Where | Track A uses it for | Track B uses it for |
|---|---|---|---|
| Experiment 01: 12 synthetic tables in MD, DOCX and PDF, with ground-truth tables (JSON), inventories, 20–21 candidate inputs each, YADA's extraction recorded | `eval/experiments/table-semantics/dataset/` | Controlled description experiments | Ground truth for extraction fidelity (every cell, span, header path and note is known) |
| Experiment 02: 15 real tables from 5 corpus documents (8 PDF tables transcribed by hand and verified against the text layer), their contexts, 15 reviewed reference descriptions, 42 verified queries, frozen (`FREEZE.json`), run-001 results | `eval/experiments/table-retrieval/` | Reference descriptions (not gold); the frozen retrieval benchmark as a downstream check | Real-document ground truth for extraction fidelity on PDF, DOCX and Markdown |
| Track B, B1: fidelity audit of today's extraction (script, per-table results, every extraction, findings) | `eval/experiments/table-access-b1/` | Measured input fidelity of the observed arms | Baseline for B3–B5 |
| Track A, A1: design (version 2), rubrics v2, inputs and fidelity matrix, runners, scorer, calibration tools (no model runs) | `eval/experiments/table-descriptor-a1/` | The first run | — |
| Table extraction findings (read-only investigation of today's pipeline) | `docs/table-extraction-findings.md` | What today's inputs lose | The baseline and its 12 open questions |
| Literature review (6 research notes and a report, 63 references) | `eval/experiments/table-semantics/research/` | Representations, description methods, models, context, scale | Structure-recognition models and industry practice |
| Phase 1 plan (superseded in scope by Track A, kept as written) | `eval/experiments/table-semantics/PLAN-phase1.md` | The starting point of Track A's first run | — |
| Evaluation corpus documents | `eval/corpus/` | Real tables | Real tables, multi-page tables, layout tables (`docx/document-002`: 123) |

### Dependencies and integration points

- **No blocking dependency between the tracks.** Track A proceeds on controlled ground-truth inputs and today's
  extraction; Track B proceeds without any descriptor.
- **I1 · Grid recovery (shared capability).** Both tracks need a table's cells, spans, header rows and notes recovered
  from the source. Track B researches it; once it exists, Track A uses it to build realistic inputs, instead of building
  its own. One implementation, two packagings: Track A is not required to consume Track B's canonical representation.
- **I2 · Input bundle for the descriptor.** The descriptor's caller assembles the artefact and its context. In YADA that
  caller will be ingestion, and it needs what Track B establishes: caption and note linkage, logical multi-page tables,
  and which tables carry knowledge at all. Until then Track A uses controlled bundles.
- **I3 · Downstream retrieval check.** Track A's generated descriptions are evaluated on Experiment 02's frozen benchmark
  (never tuned against it); a held-out query set comes later.
- **I4 · Table identity.** Both tracks refer to a table by document and source location (page range and region, line
  range or paragraph range), so their results can be joined. Nothing more is shared until a need appears.
