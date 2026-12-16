# Known issues

Problems we know about and have not fixed yet. Agent-specific limitations are in
[agent-limitations.md](agent-limitations.md); the sessions lifecycle's accepted limitations, and work deferred from
it, are in [ADR 0013](adr/0013-sessions-and-investigation-lifecycle.md).

## Library: accepted limitations (2026-12-02)

Accepted when the Library view was approved; to be revisited with a concrete need.

- A reopened membership popover (a document's collections) can briefly show cached data before it is read again.
- Failed expands by itself on a new failure only among the documents loaded: a document still processing beyond the
  loaded pages that fails does not expand it.
- Documents uploaded from outside the tab while its polling is idle appear when the tab regains focus, or on reload.

## Sessions: logs recorded before keys had entities (compatibility, 2026-12-10)

A session whose log was recorded before citation keys recorded their entities (before about 2026-11-28) cannot be read
by this version: its conversation, progress and details answer `409` ([ADR 0013](adr/0013-sessions-and-investigation-lifecycle.md),
"Reading a conversation"). Such logs are kept as they are, never rewritten or decoded. In the library the
2026-12-10 audit read, 113 of 128 sessions are of this kind
([analysis-details-contract-audit.md](analysis-details-contract-audit.md)). Outside the structured-activity work of
2026-12-10; any fix is a separate decision.

## Ingestion: a PDF heading with an emoji the layout model calls an image is lost (2026-12-10)

In the stage 1 interview-preparation PDF (document `wt8fbl55f5u1v9xah0evn`, a Google Docs export), the heading
"🚀 Welcome & Mission" never became a section, so the paragraph under it is attributed to "📅 Meeting Details" (seen
as citation S1 of Session 1, question 1: the highlight is right, the section path is not).

- **Root cause, PDF reconciliation** (`providers/parsers/pdf/reconciliation/tagging.py`, rule 3). In this export each
  heading is the last line of the native block before it, so it is separated only by splitting that block line by
  line. The layout model classed the 🚀 emoji as an `image` region; the heading line then had spans in two region sets
  (the emoji in the image, the words outside it), was judged "mixed", and the block was kept whole: the heading stayed
  body text at the end of the Meeting Details list.
- **Heading recovery did not rescue it** (`sections/discovery.py`): the PDF's outline lists the heading, but outline
  recovery requires one font family per line, and the emoji's font (Type3) differs from the words' (GoogleSans).
- **Reach**: the only such heading in this library (1 of 21 outline entries across its 4 PDFs). Any PDF whose heading
  line carries an emoji or icon classed as an image is at risk, Google Docs exports especially.
- **Remediation options** (not implemented): let reconciliation ignore visual regions when deciding a text line's
  region (the root cause; a departure from the research rules, so a rules-version bump and a corpus check); let outline
  recovery ignore emoji and symbol fonts (a safety net, for PDFs with outlines); or, first, only record the
  "unsplittable" and "unmatched" cases so affected documents are visible.
- **Existing citations and re-ingestion**: any fix applies only to documents parsed again. There is no re-parse
  command and block IDs are new on each parse, so it means re-ingesting (new blocks, units and embeddings), after which
  existing citations to the old blocks and units (S1 and H2 here) no longer resolve.

The investigation: [pdf-section-attribution-2026-12-10.md](pdf-section-attribution-2026-12-10.md). To be fixed in a
dedicated ingestion workstream, with regression fixtures.

## Evaluation: the benchmark's spending ledger under-counts OpenAI's bill (2026-12-16)

`eval/run_benchmark.py` prices each model call as uncached input × input rate + cached input × cached rate + output ×
output rate (`usage_cost`, with `eval/corpus/benchmark/results/run-006-prices.json`). OpenAI bills uncached input to
models from GPT-5.6 on as **cache writes**, at 1.25× the input rate (30-minute retention, the default); the price
file has no cache-write rate and the harness does not read `cache_write_tokens`. So the ledger, and the `--spend-limit`
checked against it, are low by about a fifth.

- **Observed**: 2026-11-29 ledger $4.74, billed $5.89; 2026-12-16 ledger $4.05, billed $4.92 (ratio 1.21–1.24; OpenAI's
  spend dashboard). A $15 ledger cap stops at roughly $19 billed.
- **Reach**: every paid benchmark run's recorded cost and spend limit since cache-write billing applied (both
  frontier evaluations); local models are unaffected.
- **Remediation options** (not implemented): a cache-write rate in the price file, and the harness counting cache
  writes separately where the provider reports them; meanwhile, read billed cost from OpenAI's dashboard
  ([regression-2026-12-16/REPORT.md](../eval/corpus/benchmark/evaluations/regression-2026-12-16/REPORT.md)).

## Reading: positions in byte sources are labelled characters (2026-12-16)

A block whose stored content is bytes and has no readable-text projection (a DOCX table's Word XML) is read as those
bytes. A read's part line, `(part: characters a-b of N, continues)`, then counts bytes, not characters. Two things
follow:
- **Mislabelled positions:** non-ASCII text (em dashes, "µ") makes the byte positions run ahead of the characters.
- **Entry offsets differ from spans:** since Workstream A, `read_document` from a split DOCX table FEU enters at the
  FEU's position. The FEU's span counts the decoded text's characters, so the entry is converted to bytes
  (`CollectionToolbox._entry`). The position the read shows (e.g. 219517) then differs from the span (219325).

- **Reach:** reads of byte sources, which means DOCX tables only (sections and body blocks are projected to text).
- **Remediation options** (not implemented): label byte positions as bytes; or read byte sources as decoded text, so
  positions are characters throughout. This touches the representation question of Workstream B.

## Resolved

Conversations failing when a cited document's source was missing from storage
(2026-12-04): section names are stored now ([ADR 0014](adr/0014-structural-metadata-is-stored.md)), so reading a
conversation does not read the source.
