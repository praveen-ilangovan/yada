# Markdown evaluation corpus

A small set of real Markdown documents from public repositories. We use it to check that YADA's `MarkdownParser` extracts sensible section hierarchies from documents written by other people, not only from our own fixtures. It's a regression baseline for future parser changes, not a benchmark.

Copied from the `yada_research` repository (`eval/corpus/markdown/`), where its first evaluation (`eval/reports/markdown-m1-evaluation.md`) also lives.

## Contents

| ID | Source | Why it's here |
|---|---|---|
| document-001 | `psf/requests` README | Typical open-source README |
| document-002 | `kubernetes/enhancements` KEP-753 (sidecar containers) | Large technical design document; deep nesting with skipped heading levels |
| document-003 | `rust-lang/book`, chapter 8.2 | Tutorial with many code blocks and mdBook directives |
| document-004 | `nodejs/node` `doc/api/fs.md` | Large API reference (318 KB, 325 headings) |
| document-005 | `github/docs`, "Basic writing and formatting syntax" | YAML front matter, Liquid tags, tables, Markdown examples inside code fences |
| document-006 | `fastapi/fastapi`, "Request Body" tutorial | MkDocs extensions (heading attribute lists, admonitions, code includes) |
| document-007 | `tldr-pages/tldr` README | Title written as an HTML `<h1>` |
| document-008 | Rust blog post on safety-critical Rust | TOML (`+++`) front matter |

`manifest.json` holds the full provenance of every file.

## How documents were selected

- **Coverage:** we aimed for variety: READMEs, design documents, tutorials, an API reference, guides with front matter, and documents using Markdown extensions. Three documents (006–008) were chosen *because* they were likely to expose limitations.
- **Licences:** only documents under licences that clearly permit redistribution are included. We checked each licence at the pinned commit, not just GitHub's licence detection:
  - three repositories reported `NOASSERTION`, so their licence files were read directly;
  - `rust-lang/rfcs` was considered and **rejected**, because its README says the repository "is currently in the process of being licensed" and only "some parts" are licensed so far.
- **No alterations:** documents are stored exactly as downloaded.

## Provenance

Each `manifest.json` entry records:
- the repository, the original path and an immutable commit hash;
- a pinned `source_url` and `raw_url`;
- the retrieval date;
- the SHA-256 and size of the stored bytes;
- the licence, and why the document was selected.

At retrieval, each file's Git blob hash (`git hash-object`) was checked against the blob SHA GitHub reports for that path and commit. All eight matched, so the files are byte-identical to upstream.

`eval/corpus/.gitattributes` marks the files `-text -whitespace`, so Git never converts their line endings and its whitespace checks ignore upstream trailing spaces.

## Reproducing the downloads

```bash
cd eval/corpus/markdown
python3 - <<'PY'
import hashlib, json, urllib.request
for entry in json.load(open("manifest.json")):
    data = urllib.request.urlopen(entry["raw_url"]).read()
    assert hashlib.sha256(data).hexdigest() == entry["sha256"], entry["id"]
    print(entry["id"], "matches")
PY
```

To check the stored files without network access:

```bash
cd eval/corpus/markdown
python3 -c 'import hashlib, json; [print(e["id"], hashlib.sha256(open("files/" + e["filename"], "rb").read()).hexdigest() == e["sha256"]) for e in json.load(open("manifest.json"))]'
```

## Licences and attribution

The documents remain under their original licences. They aren't covered by YADA's own licence.

| ID | Licence | Attribution |
|---|---|---|
| document-001 | Apache-2.0 | Requests, Copyright 2019 Kenneth Reitz. See the upstream `LICENSE` and `NOTICE`. |
| document-002 | Apache-2.0 | The Kubernetes Authors, `kubernetes/enhancements` |
| document-003 | MIT OR Apache-2.0 | The Rust Project Developers. The repository root ships `LICENSE-MIT` and `LICENSE-APACHE`; there's no per-file notice. |
| document-004 | MIT | Node.js contributors. Node.js itself is MIT; GitHub shows `NOASSERTION` because `LICENSE` also lists bundled dependencies. |
| document-005 | CC-BY-4.0 | GitHub Docs, https://github.com/github/docs, CC BY 4.0. Unmodified. |
| document-006 | MIT | Sebastián Ramírez and FastAPI contributors |
| document-007 | CC-BY-4.0 | The tldr-pages team and contributors, https://github.com/tldr-pages/tldr, CC BY 4.0. Unmodified. |
| document-008 | MIT OR Apache-2.0 | The Rust Project, blog.rust-lang.org. The upstream README says the blog is "licensed MIT/Apache 2.0". |

## Known limitations

- **Not representative:** eight documents can't represent Markdown in general. The set leans towards English technical documentation hosted on GitHub.
- **Missing constructs:** no document uses setext headings, or headings inside lists or blockquotes. Those cases are covered only by YADA's unit, fixture and fuzz tests.
- **Size:** the largest document is 318 KB. Book-length Markdown (multi-megabyte) is not yet represented.
- **No ground truth:** the expected hierarchies come from manual review and comparison with whole-document markdown-it-py parsing, not from an independent reference.
- **Snapshots:** upstream documents keep changing. The stored copies are fixed snapshots at the recorded commits.
