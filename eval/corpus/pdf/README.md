# PDF evaluation corpus

Real-world PDF documents for evaluating YADA's PDF block extraction against how documents are actually published, not only against hand-made fixtures. They were chosen before YADA parsed PDFs.

These are six of the eight PDFs studied in the `yada_research` repository (`docs/research/pdf-structure-and-provenance.md`, §5). Research kept them outside its repository and recorded each file's source URL, licence and SHA-256. On 2026-11-18 they were downloaded again from the recorded URLs; **every file is byte-identical to the research copy** (same SHA-256 and size).

## Contents

| ID | Document | Publisher | Licence | Pages | Research file |
|---|---|---|---|---:|---|
| document-001 | *BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding* | ACL Anthology (NAACL 2019) | CC BY 4.0 | 16 | `acl-bert-n19-1423.pdf` |
| document-002 | *Acts Interpretation Act 1901* (Compilation No. 38) | Federal Register of Legislation (Australia) | CC BY 4.0 | 98 | `acts1901.pdf` |
| document-003 | *seaborn: statistical data visualization* | Journal of Open Source Software (2021) | CC BY 4.0 | 4 | `joss-seaborn-03021.pdf` |
| document-004 | *Privacy Act 1988* (Compilation No. 104) | Federal Register of Legislation (Australia) | CC BY 4.0 | 472 | `privacy1988.pdf` |
| document-005 | *Surveillance Camera Code of Practice* (accessible PDF) | Biometrics and Surveillance Camera Commissioner, on GOV.UK | OGL v3.0 | 24 | `sccop2021.pdf` |
| document-006 | *Wellbeing guidance for appraisal: supplementary Green Book guidance* | HM Treasury, on GOV.UK | OGL v3.0 | 90 | `wellbeing2021.pdf` |

Page counts, PDF versions and producers are the research measurements; YADA has not re-measured them.

`manifest.json` holds each file's provenance: the exact download URL, a revision identifier (Anthology ID, DOI, Register compilation or GOV.UK asset ID), both retrieval dates, SHA-256 and size, licence and attribution, the research filename, and notes from the research.

## Selection

The research chose documents for structural variety, by the explicit structure a PDF may carry:

| ID | Outline (bookmarks) | Structure tree (tags) | Kind |
|---|---|---|---|
| 001 | no | no | academic, two-column: structure must be inferred from layout |
| 002 | no | no | legislation; twin of DOCX document-003 |
| 003 | yes (6) | no | short academic paper |
| 004 | yes (462) | yes (462 heading tags) | book-length legislation, PDF 2.0; twin of DOCX document-004 |
| 005 | yes (11, 3 pointing at no matching text) | yes (25 heading tags) | government code labelled accessible |
| 006 | no | yes (53 heading tags, 9 empty) | government report |

Documents 002 and 004 come from the same Register compilations as DOCX corpus documents 003 and 004, so the same content can be compared across formats.

**Kept out of this corpus** (redistribution not established from an explicit statement):

- `nist80053r5.pdf`: NIST SP 800-53 Rev. 5 (492 pages). No licence statement was found in the PDF; as a US Government work it is probably free of copyright in the US, but this has not been verified.
- `ia-drawings1861.pdf`: an 1861 Christie, Manson & Woods sale catalogue scanned for the Getty Research Institute (Internet Archive). It has no rights statement in the Internet Archive metadata; the scan's status is unverified.

Both are listed, with their sources, in the research document. Verified local copies (same SHA-256 as the research) can be kept in `eval/corpus/pdf-local/`, which Git ignores.

## Licences and attribution

The licences are as the research recorded them at retrieval; they were not re-checked for this copy.

- **document-001:** Devlin, J., Chang, M.-W., Lee, K. and Toutanova, K. (2019), ACL Anthology N19-1423, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (the Anthology's statement for material from 2016 onwards). Unmodified.
- **document-002 and document-004:** from the Federal Register of Legislation (www.legislation.gov.au), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The Commonwealth Coat of Arms and any third-party material are excluded. Unmodified.
- **document-003:** Waskom, M. L. (2021), *Journal of Open Source Software*, doi:10.21105/joss.03021, CC BY 4.0 (stated in the PDF). Unmodified.
- **document-005 and document-006:** Crown copyright, used under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) (stated in each PDF). *Contains public sector information licensed under the Open Government Licence v3.0.* Unmodified.

The documents keep their original licences; they are not covered by YADA's licence. `eval/corpus/.gitattributes` marks the files `binary`.

## Safety

The files are untrusted. They were downloaded straight into empty folders and only hashed; they were not opened or rendered before YADA's PDF parser was evaluated on them (`make eval*`).

## Reproducing the downloads

```bash
cd eval/corpus/pdf
python3 -c 'import hashlib, json, urllib.request
for e in json.load(open("manifest.json")):
    data = urllib.request.urlopen(urllib.request.Request(e["source_url"], headers={"User-Agent": "yada-corpus-fetch"})).read()
    print(e["id"], hashlib.sha256(data).hexdigest() == e["sha256"])'
```

GOV.UK and Register files may be replaced upstream; the stored copies are the snapshots recorded in the manifest. To verify the stored files without network access:

```bash
python3 -c 'import hashlib, json; [print(e["id"], hashlib.sha256(open("files/" + e["filename"], "rb").read()).hexdigest() == e["sha256"]) for e in json.load(open("manifest.json"))]'
```

## Known limitations

- **Six documents,** mostly government, English-language and produced in Western countries.
- **No scanned or image-only document,** now that the 1861 scan is excluded, and no OCR layer.
- **No rotated pages and no encrypted PDF.** The research tested those only on synthetic files.
- **One book-length document** (472 pages); NIST, the other, is excluded.
