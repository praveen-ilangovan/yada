# Retrieval benchmark corpus

Nine predominantly textual, born-digital PDFs (4,046 pages) for evaluating YADA's semantic retrieval on long
documents, chosen for selectable text, few tables or images, and a clear structure. They form two collections:

| Collection | Documents |
|---|---|
| `literature` | War and Peace (Tolstoy, Maude translation), The Problems of Philosophy (Russell), On Liberty (Mill), Meditations (Marcus Aurelius, Casaubon translation), On the Origin of Species (Darwin, 6th edition), The Federalist Papers |
| `reference` | The 9/11 Commission Report, RFC 9110 (HTTP Semantics), Loper Bright Enterprises v. Raimondo (2024) |

`manifest.json` records each file's ID, collection, category, SHA-256, size, pages, producer, known source and
licence notes. Scanned copies (Internet Archive) were rejected: their OCR text is unreliable.

**The PDFs are not in Git** (`files/` is ignored). The texts are public domain in the US (RFC 9110 under the IETF
Trust's terms), but several of these editions add their own typesetting or introductions and state no licence,
so redistribution is not established. Keep the files locally in `files/`, and verify them against the manifest:

```bash
python3 -c 'import hashlib, json; [print(e["id"], hashlib.sha256(open("files/" + e["filename"], "rb").read()).hexdigest() == e["sha256"]) for e in json.load(open("manifest.json"))]'
```

Set the benchmark up (ingest all nine into a dedicated data directory and create the collections) with
`make benchmark-setup` (see `eval/setup_benchmark.py`).

## Questions

`questions.json` holds the benchmark's 50 questions, kept exactly as written: 34 analytical questions on single
documents, 4 cross-document questions, 8 factual controls, and 4 unanswerable or false-premise controls. They're
grouped by document (then cross-document, then the controls), and each records its type, the documents and
collections it concerns, and the reasoning capabilities it is meant to test (the vocabulary is defined in the file).
They were written independently of YADA's implementation. Ten have ground truth (`ground_truth/`, below; the
file's `ground_truth` field stays `null`); the other forty have none yet.

## Results kept in the tree

`results/` holds the evidence behind the v0.1 baseline and its comparison: the evaluation of 2026-11-29
(`eval-20261129-*`, assessed in `evaluations/eval-2026-11-29/`), run-005 and run-006 (assessed in
`evaluations/hybrid-2026-11-26/`, closed out in `EVALUATION-PHASE-2026-11.md`), and the context workflow's
measurement (`ctx-workflow-*`, `evaluations/context-workflow-2026-11-29.md`). Earlier runs, aborted runs, smoke tests
and experiments were removed from the tree on 2026-11-30 for v0.1.0; they are in Git history at `389a2a7`.

The raw session logs (`session.json`) and the evaluation packages' answers are not distributed: they reproduce
passages of the benchmark editions (`EXCLUDED.md`).

## Ground truth

`ground_truth/<question id>.json` holds each question's ground truth, established from the original PDFs
independently of YADA. Each case keeps **evidence** (verbatim quotes, with the PDF page, the structural location,
and a neutral statement of what the passage says) separate from **interpretation**: scored components, each with
required claims citing evidence, plus acceptable alternative interpretations and common incorrect conclusions.
Questions are scored component by component (multi-part questions by their parts). `make benchmark-verify`
checks every quote against its stated page in the PDF text.
