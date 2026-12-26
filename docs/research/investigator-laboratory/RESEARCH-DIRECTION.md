# Research direction: the Investigator's Laboratory (computational investigation)

**Status:** direction recorded, 2026-12-19. **Decision:** explore computational investigation next.

**Update, 2026-12-20:** the reviewers agreed a broader direction. It is reconciled with this document, and a
staged programme is proposed, in `PROPOSAL.md`. This document is kept as written.

**Not decided:**
- objectives, hypotheses, experimental design and architecture, which are for discussion on 2026-12-20, before any
  implementation decision;
- implementing a sandbox;
- dependencies;
- production changes;
- evaluations.

**Labels:**
- **[O] observed:** recorded.
- **[I] inference.**
- **[H] hypothesis:** untested.
- **[Q] open question.**

## 1. Motivation

**Context pressure.** Table investigations created context pressure, repeated retrieval and curation difficulties
that pre-table evaluations never showed [O]. See `eval/experiments/curation/STATUS.md`.

**Curation is parked** (2026-12-19), because table retrieval itself has not been shown to be effective. Curation
should not compensate for retrieval that may be inefficient.

**The S8 symptom.** YADA's investigator brings evidence into its context through tools, page by page, and reasons
over it there. On S8 (is the 1,000-row ID sequence complete?), that design met the context budget head on:
- many pages;
- curation;
- re-reading;
- step limits.

See `eval/experiments/curation/runs/e2e-001`, `e2e-003` and `REPEATED-RETRIEVAL.md`.

**The Codex comparison.** Independent Codex sessions, with the original documents and a general-purpose computing
environment, operated on the evidence instead of reading it into context. Details are in §2.

## 2. Exploratory observations

Full record, checked against the trace: `eval/experiments/laboratory/exploratory-2026-12-19/`. In summary [O]:

**S8 (`register.docx`, the exact question):**
- Codex read its documents skill, inspected the DOCX archive, and parsed the table with Python's standard library.
- It checked the ID pattern, range, duplicates and jumps, and answered "PAY-00601 is missing". That is correct.
- The turn took **31.2 s**. The reported "7 s" was the follow-up turn explaining it.

**Open-ended "discrepancies":** in **70.0 s** (reported as 15 s; that was the explanation turn), it found four
findings:
- all three planted issues: the gap, the duplicate invoice, and the near-threshold cluster, framed as a suspicion;
- an unplanted but factual outlier (PAY-00171, £18,420, about 25 times the supplier's median);
- each finding qualified, plus a stated limit: no approval evidence in the register.

The investigator formulated its own checks.

**Wellbeing PDF (`document-006.pdf`, 90 pages):**
- **Count:** 18 logical tables in 124 s.
- **Methods:** the PDF skill; Poppler (`pdfinfo`, `pdftotext -layout`, `pdftoppm`); PDF structure tags (`pdfinfo
  -struct`: 45 `Table` tags); text extraction; page rendering; Python; a Swift/AppKit contact-sheet script; visual
  inspection of ambiguous pages.
- **What it distinguished:** structural tags, visible table regions, and logical tables spanning pages.
- **Other counts:** Donna counted 17, excluding the decision table labelled "Figure 5". Our inventory counts 14 data
  tables, plus 3 layout boxes not counted.
- **Not reconciled:** Codex gave no list of tables, so the counts can't be compared table by table.

**Limits of these observations:**
- one conversational session, one model (`gpt-6.1-sol`, high effort), with earlier turns in context;
- no budget, and a different model from YADA's runs;
- vendor skills, read at run time;
- not a benchmark. They motivate the direction; they establish nothing about YADA.

## 3. Research hypothesis

**[H]** An effective investigator needs the ability to **operate on evidence**, not only to retrieve it and reason
over it in context.

**Corollary [H]:** rather than a dedicated tool for every investigative operation, give YADA's investigator a
general-purpose computational environment in which it constructs its own methods.

Provisional name: **the Investigator's Laboratory.**

## 4. Conceptual direction (for discussion, not a design)

A local, isolated, investigation-scoped workspace offering:
- access to **authorised original source documents**;
- the ability to **bring selected source material** into the workspace;
- a **writable working directory**;
- **computational execution**: Python, possibly other controlled utilities;
- creation of **scripts, extracted datasets and intermediate representations**;
- **visual inspection** of documents and generated artefacts;
- **persistence of working artefacts** throughout an investigation, independent of model context and curation.

**The investigator decides** which operations a task calls for.

**What it does not replace:** the laboratory complements YADA's discovery, retrieval, navigation, reasoning,
notebook and curation capabilities. It is not a mandatory stage of every investigation.

**How it relates to parked work [I, untested]:**
- Artefacts that persist outside the context may bear on the curation problems: progress lost across curations, and
  evidence retrieved but not delivered.
- Notes and scripts may be a more natural carrier of investigative progress than curated history.
- Whether this holds is an open question, not a premise.

## 5. Open research questions [Q]

- Is Python execution sufficient, or would a more general execution environment give materially greater capability?
- How should authorised source documents be made available?
- Should the investigator operate on original documents, on YADA's extracted evidence, or both?
- How can computational findings keep reliable source provenance? Citations must still resolve to evidence (ADR
  0001).
- How should scripts, intermediate artefacts and results be persisted and retrieved?
- How can execution stay local, isolated, resource-bounded and reproducible?
- What role should investigative skills play alongside tools?
- Can smaller local models construct and execute investigative methods effectively?
- Does computational access improve investigations beyond structured tables?
- How does it complement semantic investigations, such as those over War and Peace?
- Can it reduce unnecessary context consumption without compromising evidence fidelity?

## 6. Existing table research: preserved, not superseded

The laboratory may offer another way to explore some of these. **None is resolved or made unnecessary by this
direction.**

| Question | Where it stands |
|---|---|
| DOCX XML against HTML representations | `docs/research/knowledge-description/TABLE-DISCOVERABILITY.md` §2.4, §2.7; Track B |
| Multi-page logical table identity | Track B (B-Q4, B4); `eval/experiments/table-access-b1/FINDINGS.md`; the wellbeing PDF's 10-page Annex 2 table |
| D and E representations | deferred (TABLE-DISCOVERABILITY §2.5, §7) |
| On-demand transformations | Track B |
| Selective cell retrieval | Track B (`TRACK-B-tabular-access.md`) |
| SQL-like querying | Track B |
| Table-specialised models | Track B; the TER literature review (`eval/experiments/table-semantics/research/`) |
| Outstanding questions (investigation effect of representations, Docling linkage, captions, analyser cost) | TABLE-DISCOVERABILITY §6 |

**Curation's open questions** stay as recorded in `eval/experiments/curation/STATUS.md` §10.

## 7. Decision and next step

- **Decided** (2026-12-19): explore computational investigation next. The table retrieval programme continues as
  its own line.
- **Next** (2026-12-20): discuss research objectives, hypotheses, experimental design and architectural options
  before any implementation decision.
- **Explicitly not started:** a sandbox, new dependencies, production architecture changes, further evaluations.
