# DOCX evaluation corpus

Real-world DOCX documents used to evaluate YADA's DOCX block extraction against how people actually author Word documents, not only against hand-written fixtures.

Copied from the `yada_research` repository (`eval/corpus/docx/`). Its first evaluation there (`eval/reports/docx-m1-evaluation.md`) assessed an earlier, heading-only research parser; the current implementation is described below.

## Current use

`DocxParser` (`src/yada/providers/parsers/docx/`) turns a DOCX package into YADA's canonical blocks, held in memory:

- headings (paragraphs with an outline level, including custom styles that inherit one) become nested `section` blocks;
- paragraphs become `body` blocks, consecutive numbered paragraphs one `body` block, picture-only paragraphs `image` blocks, chart drawings `chart` blocks, and each top-level table one `table` block;
- tables of contents become `contents` blocks; footnotes, endnotes, headers and footers become `furniture` blocks.

Source locations are raw paragraph indexes within a part (`{"part": "word/document.xml", "start_paragraph": 12, "end_paragraph": 14}`). Nothing maps to `code`. `create_parser` selects `DocxParser` for `.docx` documents, so `DocumentService.parse` stores their blocks.

Run the inspection with `uv run python eval/inspect_docx_blocks.py`. It checks each file against the manifest, parses it, and writes `eval/reports/docx-blocks-inspection.md` (summary, paragraph coverage and representation gaps) plus a block tree per document in `eval/reports/docx-blocks/`.

## Contents

| ID | Document | Publisher | Licence |
|---|---|---|---|
| document-001 | *Guide to Preparing an Assurance Review Report* (v1.1, 2025) | NISTA, on GOV.UK | OGL v3.0 |
| document-002 | *Surveillance camera code of practice: self assessment tool* | Biometrics and Surveillance Camera Commissioner, on GOV.UK | OGL v3.0 |
| document-003 | *Acts Interpretation Act 1901* (Compilation No. 38) | Federal Register of Legislation (Australia) | CC BY 4.0 |
| document-004 | *Privacy Act 1988* (Compilation No. 104) | Federal Register of Legislation (Australia) | CC BY 4.0 |
| document-005 | AIDAinnova Deliverable D6.2 | AIDAinnova project (Macchiolo, Gemme), on Zenodo | CC BY 4.0 |
| document-006 | *Appendices* (concrete mix-design supplementary data) | S. Getachew, on Zenodo | CC BY 4.0 |

`manifest.json` holds full provenance for each file:
- the source page and exact download URL;
- an immutable revision identifier: the GOV.UK asset media ID, the Register compilation, or the Zenodo record, DOI and MD5;
- the retrieval date, SHA-256 and size;
- the licence, redistribution status and attribution;
- the authoring application.

## Selection

We aimed for publications made for real use, from several kinds of organisation: UK government guidance, an assessment tool, two Australian Acts, an EU research deliverable and academic appendices. Three documents (002, 005, 006) were chosen because they were likely to be challenging.

**Candidates rejected or unavailable on 2026-11-09:**
- **KS2 2025 maths test modified materials (GOV.UK):** the page refers readers to a separate copyright ownership report for reuse terms, so redistribution rights are unclear.
- **NEFI "Risk Report" (Zenodo, CC BY 4.0):** a blank form, not a document.
- **A meta-analysis R script pasted into Word (Zenodo):** no document structure to evaluate.
- **DEWR Australian Core Skills Framework review report:** the server could not be reached reliably (HTTP/2 resets, then a timeout).
- **US Department of Education significant-guidance list:** the page returned HTTP 403.
- **Several Zenodo records** that were test uploads.

## Licences and attribution

- **document-001 and document-002:** Crown copyright, used under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). *Contains public sector information licensed under the Open Government Licence v3.0.*
- **document-003 and document-004:** from the Federal Register of Legislation (www.legislation.gov.au), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The Commonwealth Coat of Arms and any third-party material are excluded. The files are unmodified.
- **document-005:** Macchiolo, A. and Gemme, C., AIDAinnova D6.2, doi:10.5281/zenodo.17726102, CC BY 4.0. Unmodified.
- **document-006:** Getachew, S., *Appendices*, doi:10.5281/zenodo.19726109, CC BY 4.0. Unmodified.

The documents keep their original licences; they are not covered by YADA's licence. Every file is stored **unmodified**: the bytes are identical to the download and match the manifest's SHA-256. document-005 also matches the published Zenodo MD5 recorded in the manifest; document-006's MD5 is not recorded. `eval/corpus/.gitattributes` marks them `binary`.

## Safety

The files are untrusted. YADA reads them only through `DocxPackage` (`src/yada/providers/parsers/docx/package.py`, adapted from the research package reader): nothing is extracted to disk, decompression is bounded by bytes actually decompressed, unsafe entry names and relationship targets are rejected, and XML with DTDs or entities is refused. Macro-enabled documents are rejected; none of these files contains a macro project. In research they were never opened in Word.

## Reproducing the downloads

```bash
cd eval/corpus/docx
python3 -c 'import hashlib, json, urllib.request
for e in json.load(open("manifest.json")):
    data = urllib.request.urlopen(urllib.request.Request(e["source_url"], headers={"User-Agent": "yada-research"})).read()
    print(e["id"], hashlib.sha256(data).hexdigest() == e["sha256"])'
```

GOV.UK and Register files may be replaced upstream; the stored copies are the snapshots recorded in the manifest. To verify the stored files without network access:

```bash
python3 -c 'import hashlib, json; [print(e["id"], hashlib.sha256(open("files/" + e["filename"], "rb").read()).hexdigest() == e["sha256"]) for e in json.load(open("manifest.json"))]'
```

## Known limitations

- **Six documents, all authored in Microsoft Word.** There are no LibreOffice, Google Docs or other generators.
- **Not representative of DOCX documents in general.** The corpus is English-language government, legal and academic material.
- **Features absent from the corpus:** charts, equations, comments, tracked insertions and deletions, headings inside text boxes, numbering defined through styles, and `w:sym` symbols. The `chart` mapping and equation handling are therefore tested only on synthetic documents.
