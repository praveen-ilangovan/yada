# ADR 0015: Document-authored metadata is stored, best-effort

**Date:** 2026-12-05
**Status:** accepted. Agreed by Praveen (with Harvey and Donna) and Mike after the ingestion retention audit;
implemented.

## Context

The ingestion retention audit (4 December 2026) found one channel for a document's own metadata,
`ParsedDocument.metadata`, and nothing that read it:

- **PDF:** the extractor read the document information (`PdfSource.metadata`), and the parser then returned `{}`.
- **DOCX:** the document properties (`docProps/core.xml`, `app.xml`, `custom.xml`) were never read.
- **Markdown:** the parser loaded the YAML front matter, and nothing stored it.

This is knowledge the document states about itself: its title, authors, dates, the application that wrote it, and the
author's own properties. Once a run had discarded it, it could be had again only by reading the original. The audit's
principle applies: *ingestion acquires knowledge about a document; what is persisted should not be dictated only by
what today's consumers read.*

## Decision

- **A document's own metadata is stored with it** (`documents.source_metadata`, JSON): what the document says about
  itself, kept apart from YADA's own properties of the document (its name, type, page count, status), which are the
  other fields. **No common schema, no normalisation, nothing inferred**: no title is taken from a first heading or a
  file name, and the formats' names are not mapped to each other.
- **What each format gives** (`ParsedDocument.metadata`: native names, values and structure):
  - **PDF:** the document information **as PyMuPDF reads it**, exactly as the extractor already acquired it. Nothing
    more is extracted (see *Known limitations*).
  - **DOCX:** the core, extended and custom document properties (`docx/properties.py`), each set under `core`,
    `extended` and `custom`, found through the package's relationships (`_rels/.rels`), not by part name:
    - **Names** are qualified with the specification's prefixes (`dc:title`, `dcterms:created`, `cp:revision`,
      `vt:lpwstr`), whatever prefixes the part declares. Extended properties are unprefixed, as the part's default
      namespace makes them. An element in any other namespace keeps Clark notation.
    - **Values** are the text exactly as written, never converted: `"3"`, not `3`.
    - **Custom properties** are keyed by name, each with its variant type: `{"Client": {"vt:lpwstr": "Acme"}}`.
    - **Vectors and arrays** are lists, one `{type: value}` per item, in order.
    - **Attributes are not kept:**
      - `xsi:type` on dates is always W3CDTF;
      - a vector's `size` and `baseType` follow from its items;
      - `fmtid` and `pid` identify a custom property only within its part.
  - **Markdown:** the YAML front matter the parser already loads (a leading `---`-fenced mapping, loaded safely). The
    supported front matter formats are unchanged. The raw front matter text is not stored.
- **Stored as JSON, best-effort** (`document_metadata.retained`). What can be represented safely is kept, and the rest
  is dropped, property by property:
  - **YAML values JSON has no type for** are written in their YAML text form:
    - dates and datetimes as ISO 8601, with the offset if they have one (a naive datetime stays naive);
    - bytes as base64;
    - infinite and NaN floats as `.inf`, `-.inf` and `.nan`;
    - sets as lists, in a fixed order.
  - **Keys that aren't text** are written the same way (`1` as `"1"`).
  - **Dropped** (in every format):
    - keys written the same as another key (`1` and `"1"` in one mapping): which is meant is ambiguous, so both go;
    - sibling DOCX elements with the same name, and custom properties sharing a name or without one;
    - values that cannot be represented;
    - lists with any such item (dropping the item would shift the others);
    - values nested more than 64 deep, or containing themselves (recursive YAML aliases).
- **At most 64 KiB per document**, as `json.dumps` writes it. The cap is enforced while converting, so YAML aliases
  (a few hundred bytes naming 10¹⁰ values) can't be expanded first. An entry that would go past the cap is dropped, and
  later, smaller entries are still kept. Converting also has a work budget that is never given back; once it is spent,
  what has been converted is kept.
- **Metadata never fails ingestion.** Each of the following leaves the document parsed, with the metadata that could
  be kept (`{}` if none):
  - front matter that isn't valid YAML or isn't a mapping (before this decision, a parse error);
  - a DOCX property part that is unsafe, malformed, related twice, missing, or beyond the package's small-part limit
    (it is read last, after the document);
  - metadata that is malformed, oversized or cannot be converted.

  The document's own integrity and safety checks are unchanged: a DOCX package is validated as before, and Markdown
  that isn't UTF-8 still fails. There is no warning channel and no partial-success status.
- **`NULL` and `{}` differ.** `{}` means the document was parsed and none was found or could be kept. `NULL` means not
  recorded: the document isn't parsed yet, or was parsed before this decision. The column's JSON type stores `None` as
  SQL `NULL` (`none_as_null`), never as JSON `null`.
- **Stored atomically with the parse** (`DocumentRepository.record_parse`): with the page count and the blocks, all
  together or not at all. A restart (ADR 0011) parses again and replaces it.
- **Not read by anything yet.** The documents API (`DocumentOut`), the UI, the agent's tools, FEUs, embeddings and
  retrieval are unchanged. Exposing or using metadata is its own decision.

## Measured (scratch copies of the audit corpus)

| Format | Documents | Kept per document | Notes |
|---|---:|---|---|
| PDF | 6 | 53–948 bytes | 4–9 keys; one encrypted PDF gives `encryption` |
| DOCX | 7 | 737–2,275 bytes | every core, extended and custom property in each part kept; 0.5–1 ms to read |
| Markdown | 9 | 2–595 bytes | 2 with front matter; no value needed converting |

## Known limitations

- **PDF: PyMuPDF's view, not the information dictionary.**
  - Its keys are a fixed, lower-cased set (`creationDate`, not `CreationDate`).
  - It adds `format` (the PDF version, e.g. `"PDF 1.7"`), which is not an Info entry. It also adds `encryption`, but
    only for an encrypted PDF: the extractor keeps only non-empty values, so an unencrypted PDF has no `encryption`
    key, and a PDF with an empty information dictionary gives `{"format": "PDF 1.7"}`.
  - Custom Info entries are not read, and neither is XMP metadata.
  - Dates are kept as the PDF writes them (`D:20240105100000+02'00'`).

  Reading the dictionary itself, or XMP, would be new extraction and wasn't agreed.
- **YAML text forms lose type.** The date `2024-01-05` and the string `"2024-01-05"` are stored alike, and a
  space-separated datetime is written with a `T`. Storing the raw front matter as well would keep both, and wasn't
  agreed.
- **DOCX values are text.** A consumer converts `vt:i4`, `vt:bool` and the like itself.
- **Best-effort means silent.** Nothing records that metadata was dropped or that a part couldn't be read. A document
  whose metadata failed entirely stores `{}`, the same as one with none.
- **Existing documents stay `NULL`** until they are filled from their sources. That is deferred to the backfill planned
  with T6.6; the migration (`b3f8d1e6a2c9`) adds the column empty and reads no documents.

## Consequences

- A document's own metadata survives ingestion and needs no further read of the original.
- The stored metadata is the formats' own vocabulary. Any common view (a title across formats) is a later decision,
  made over stored data.
- Markdown with invalid front matter is now ingested. Its blocks were already parsed the same way, since front matter
  was never content.
