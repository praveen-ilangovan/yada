# ADR 0016: Ingestion provenance is recorded: content identity and parse provenance

**Date:** 2026-12-05
**Status:** accepted. Agreed by Praveen (with Harvey and Donna) and Mike after the ingestion retention audit;
implemented.

## Context

The ingestion retention audit (4 December 2026) found that nothing recorded what produced a document's blocks:

- **PDF:** the layout model's identity (name, revision, settings, runtime versions) reached the layout result, and the
  parser dropped it.
- **Markdown and DOCX:** no parser or library version was recorded.
- **YADA:** no version was recorded for any run.
- **Recorded already:** only PyMuPDF and MuPDF, repeated on every PDF block, plus the unit rules version and the
  embedding model.

Stored locations are only valid under the rules that wrote them: DOCX raw paragraph indexes under the reader's counting
rules, PDF fragments under the PyMuPDF that extracted them. Provenance can't be recovered after the fact, because
parsing again records only the current versions.

Nor was the stored original's identity recorded. Its SHA-256 was computed twice while parsing a PDF, then dropped, and
never computed for Markdown or DOCX. Its size wasn't recorded at all.

## Decision

- **Content identity is recorded when the original is stored** (`documents.sha256`, `documents.byte_size`).
  `DocumentService.store` computes both from the bytes as storage reads them, in the same pass, so there's no second
  read. Ingesting a file and uploading one both go through it. These are YADA's own properties of the stored file.
  They are **not used to find duplicates**: every upload is still a new document (ADR 0006). The size can't be negative
  (`byte_size_not_negative`).
- **Parse provenance is recorded when a document is parsed** (`documents.parse_provenance`, JSON). It is written in the
  same transaction as the blocks, page count and metadata, and describes the current parse: a restart (ADR 0011)
  parses again and replaces it. It holds:
  - `yada` and `python`: the versions running the parse (`DocumentService`);
  - from the parser (`ParsedDocument.provenance`):
    - `parser`: `pdf`, `docx` or `markdown`;
    - `rules`: the parser's rules version;
    - `libraries`: by distribution name, as installed. PDF: `pymupdf`, `mupdf`. Markdown: `markdown-it-py`,
      `mdit-py-plugins`, `PyYAML`. DOCX: `expat` (YADA's reader is its own code; Expat is the only library);
    - PDF only, `layout_model`: the layout model's `LayoutModelInfo` as it is (name, revision, settings, runtime
      versions).

  For example, a Markdown document gives `{"yada": "0.1.0", "python": "3.12.12", "parser": "markdown", "rules": "0.1",
  "libraries": {"markdown-it-py": "4.3.0", "mdit-py-plugins": "0.7.0", "PyYAML": "6.0.2"}}`. That's about 110–170
  bytes for Markdown and DOCX, and about 800 for a PDF, most of it the layout model's settings.
- **Each parser has a rules version** (`RULES_VERSION`, `"0.1"` to start), like `units.RULES_VERSION`. It is bumped
  whenever what the parser writes to blocks or locations changes. It is the record that ties stored locations to the
  rules that wrote them, so keeping it current is part of reviewing any parser change.
- **YADA's identity is its package version only.** That version is the same for every build between releases, so the
  rules versions are what distinguish parsers. A git commit could be resolved only in a source checkout and is not
  recorded.
- **Best-effort**, like metadata (ADR 0015). A library version that can't be looked up is left out. The record is
  serialised by the same conversion as metadata (`document_metadata.retained`); the layout settings' integer keys are
  written as text. Provenance never fails ingestion.
- **`NULL` and the rest.** For a document parsed before this decision, `parse_provenance` is `NULL` and stays unknown
  for good, because past parses can't be reconstructed. A document stored before it has a `NULL` `sha256` and
  `byte_size`; both can be filled from the stored original, with the backfill deferred to T6.6. The migration
  (`d5a9e2c7f4b1`) adds the columns empty and reads no documents.
- **Not exposed:** the documents API, the UI, the agent's tools, FEUs, embeddings and retrieval are unchanged.

### The PDF parser hashes once

The extractor and the layout detector each hashed the PDF. Their hashes check, in `tag_blocks`, that the extraction
and the layout came from the same bytes. The eval tools also rely on them, pairing saved layouts with PDFs by hash.
`PdfParser` reads the bytes once and gives the same bytes to both, so it now hashes once and passes the hash to both
(`extract(stream, sha256)`, `detect(stream, progress, sha256)`). Called alone, as the eval tools call them, each still
hashes what it reads. A PDF is now hashed twice in all, once at storage and once in the parser, where it used to be
hashed three times. Hashing costs about 0.3 ms per MB, so this is tidiness more than speed.

## Considered and declined

- **Document-level PyMuPDF and MuPDF versions in place of the per-block ones.** The PDF content reader checks each
  block's versions before reading it (`pdf/content.py`). Using document-level provenance would change the shared
  `ContentReader` interface (all three readers, their callers and the test readers), and the parse-time heading read
  would have to pass the provenance not yet stored. Because existing documents have no parse provenance, the reader
  would also need to fall back to the block versions until every PDF is parsed again. The saving is about 37 bytes per
  block, only for PDFs parsed from now on: 1.05 MB of the benchmark library's 116 MB. The per-block versions stay. If
  revisited, the natural moment is the T6.6 backfill, which rewrites PDF blocks' locations anyway.
- **The parser reusing the stored hash.** The parser would have to receive it through `DocumentParser.parse`, a
  contract change for every format, and would trust a stored value instead of checking the bytes it actually read. The
  storage hash records identity at ingest, for every format, even when parsing later fails. The parser's hash pairs
  extraction with layout within one parse. Both stay.
- **Out of scope:** the upload's declared content type, a CLI file's modification time and failure tracebacks. These
  are upload and operational context, not ingestion provenance. Per-run history across restarts (an append-only record
  in job events) was not chosen: the current parse is what stored locations depend on.

## Consequences

- Each document says which YADA, parser rules, libraries and, for a PDF, layout model produced its current blocks. It
  also says which bytes were stored, and how many.
- A parser change that alters what it writes now comes with a rules-version bump. Without the bump, the record is
  wrong, and nothing enforces it except review.
- Measured at storage, 7.6 MB stored in 6.8 ms with hashing and counting, against 2.8 ms without.
