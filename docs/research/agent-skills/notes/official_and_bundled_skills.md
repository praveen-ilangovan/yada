# Official and vendor-bundled agent skills for reading, extracting and investigating documents and data

Research date: 2026-12-21. Every claim below comes from reading the skill files themselves: public GitHub files through `gh api` or raw.githubusercontent.com, or read-only local copies where noted. Nothing was cloned or installed. Token estimates use characters divided by 4 and are based on byte sizes from the GitHub tree API or `wc -c`.

Our target environment: a local LLM with one bash tool, in a read-only Docker container with Python 3.12 stdlib, coreutils and `file`, and no network access.

## Q1. Which official/vendor skills exist for documents and data, and what do they actually instruct?

### Takeaway
There are only two serious official families of document skills: Anthropic's `pdf`/`docx`/`xlsx`/`pptx` (Apache-2.0 since 2026-11-06) and OpenAI Codex's bundled `pdf`/`documents`/`spreadsheets`/`presentations`. OpenAI's bundled set is proprietary, and only a cut-down `pdf` skill is public. Both families are mostly about creating, editing and visually checking files. The investigative content is a thin layer: a few routing rows ("Read content → X"), extraction recipes, and short read-only Q&A rules. Codex's read-only Q&A and audit rules for spreadsheets are the only explicitly investigative procedure. Every skill assumes third-party libraries (pypdf, pdfplumber, pandas, openpyxl, markitdown, python-pptx, pandoc, LibreOffice, Poppler). None of them works as written in a stdlib-only container with no network.

### Cited Findings

#### A. Anthropic — `anthropics/skills` (public)
Repository facts:
- Repository https://github.com/anthropics/skills. `main` HEAD seen: c82f95b (2026-12-04); last push 2026-12-17. Skill folders in `skills/`: academy-guide, algorithmic-art, brand-guidelines, canvas-design, claude-api, discernment-nudge, doc-coauthoring, docx, frontend-design, internal-comms, mcp-builder, pdf, pptx, skill-creator, slack-gif-creator, theme-factory, web-artifacts-builder, webapp-testing, xlsx — [tree](https://github.com/anthropics/skills/tree/main/skills)
- Licence. The README says the document skills (docx, pdf, pptx, xlsx) "are also open source (Apache 2.0)". The LICENSE.txt in each skill is the Apache License 2.0 text. Commit 2c5958e on 2026-11-06 is titled "Move Office skills to the Apache 2.0 license (#2146)", so the earlier source-available/proprietary status has been replaced. The README also carries a disclaimer: "provided for demonstration and educational purposes only" — [README](https://github.com/anthropics/skills/blob/main/README.md); [docx LICENSE](https://github.com/anthropics/skills/blob/main/skills/docx/LICENSE.txt); [pdf LICENSE](https://github.com/anthropics/skills/blob/main/skills/pdf/LICENSE.txt)
- `spec/agent-skills-spec.md` now only redirects to https://agentskills.io/specification — [spec](https://github.com/anthropics/skills/blob/main/spec/agent-skills-spec.md)
- Last commits touching each folder: pdf 1780c5e (2026-11-14); docx, xlsx and pptx e4bb5d9 (2026-11-16) — via `gh api repos/anthropics/skills/commits?path=…`
- Local cross-check. The synced local copies at `~/.claude/skills/synced/.../{docx,xlsx,pptx}` are newer, deployed variants of the public ones.
  - The local xlsx has an extra `scripts/symbol_rows.py` (6.6 KB) and a gotcha that Symbol/Wingdings text reads as the stored letter rather than the sign shown (e.g. "250 µg" reads as `250 mg`).
  - The local docx adds routing to Claude Docs and a "Fitting a page limit" section.
  - Public: xlsx SKILL.md 9,770 B, docx 7,488 B. Local: 10,637 B and 9,347 B. The pdf SKILL.md is identical in size (8,058 B). Cite the public URLs.

##### A1. `skills/pdf/SKILL.md`
- Source: https://github.com/anthropics/skills/blob/main/skills/pdf/SKILL.md (8,058 B ≈ 2.0k tokens). Seen at main as of 2026-12-21; folder last changed 1780c5e.
- Referenced files:
  - [REFERENCE.md](https://github.com/anthropics/skills/blob/main/skills/pdf/REFERENCE.md) (16,724 B ≈ 4.2k tokens)
  - [FORMS.md](https://github.com/anthropics/skills/blob/main/skills/pdf/FORMS.md) (11,857 B ≈ 3.0k tokens)
  - `scripts/`: check_fillable_fields.py, extract_form_field_info.py, extract_form_structure.py, fill_fillable_fields.py, fill_pdf_form_with_annotations.py, check_bounding_boxes.py, convert_pdf_to_images.py, create_validation_image.py
- Purpose: a catch-all "anything with PDF files" guide covering reading, extraction, merge/split, rotation, watermarks, creation, forms, encryption, images and OCR.
- What it instructs. It is a recipe catalogue, not a decision procedure:
  - Quick start: count pages and extract text with `pypdf.PdfReader`.
  - pypdf for merge, split, metadata (title/author/subject/creator) and rotation.
  - **pdfplumber for "Text and Table Extraction"**: `page.extract_text()` and `page.extract_tables()`, then load into pandas DataFrames and concatenate.
  - reportlab for creation, with a warning never to use Unicode sub/superscripts.
  - CLI tools: `pdftotext`, `pdftotext -layout`, and `-f/-l` page ranges; qpdf; pdftk.
  - OCR with pytesseract plus pdf2image; image extraction with `pdfimages -j`.
  - A Quick Reference table maps each task to the best tool: "Extract text | pdfplumber", "Extract tables | pdfplumber".
- REFERENCE.md investigative parts:
  - `pdftotext -bbox-layout` for coordinates, which the file calls "essential for structured data".
  - `pdfimages -list`.
  - pdfplumber `page.chars` coordinates, `within_bbox()` region text, and custom `table_settings` (lines strategies, snap/intersection tolerances).
  - `page.to_image()` for visual debugging of table detection.
  - pypdfium2 rendering and text; pdfjs-dist text with coordinates and annotations.
  - qpdf `--show-encryption` and repair.
  - A Troubleshooting section for encrypted PDFs.
- FORMS.md is a strictly ordered form-filling procedure ("You MUST complete these steps in order"). It checks for fillable fields first, then extracts field info to JSON (field_id, page, rect, type), and so on. Its investigative value is the structure discovery step, `extract_form_field_info.py`.
- Dependencies: pypdf, pdfplumber, pandas, reportlab, pypdfium2, pdf2image, pytesseract, poppler-utils, qpdf, pdftk, and node pdf-lib/pdfjs-dist. Script imports confirmed: check_fillable_fields uses pypdf; extract_form_structure uses pdfplumber; convert_pdf_to_images uses pdf2image. **Nothing works with stdlib only.**
- Harness assumptions: minimal. Generic file paths; "run from this file's directory".
- Classification: mixed. Investigative parts: text/table extraction, layout and bbox extraction, metadata, image listing, form-field discovery, and the encrypted-PDF troubleshooting.

##### A2. `skills/docx/SKILL.md`
- Source: https://github.com/anthropics/skills/blob/main/skills/docx/SKILL.md (7,488 B ≈ 1.9k tokens).
- No referenced markdown. The older ooxml.md/docx-js.md references are **no longer present** in the public tree. Scripts: accept_changes.py, comment.py, merge_runs.py, office/soffice.py, office/validate.py, validators/*, templates/*.xml.
- What it instructs:
  - Opening framing: ".docx is a ZIP archive of XML files".
  - A task table: Create → docx (npm); Edit → unpack → edit `word/document.xml` → zip; **Read → `pandoc -t markdown file.docx`**.
  - Unpack with Python `zipfile` rather than `unzip`, because `unzip` "restores symlinks — docx from external parties is untrusted".
  - Run `merge_runs.py` because Word splits text across many `<w:r>` runs, so a visible phrase "often doesn't exist as a contiguous string in the XML". This is the key investigative insight for grep-based search over raw XML.
  - Tracked changes: `<w:ins>`/`<w:del>`, with deleted text held in `<w:delText>`. `pandoc --track-changes=accept` never joins paragraphs whose runs are all deleted, so an empty bullet can be an artifact of the view.
  - Comments require six cross-linked files.
  - Legacy `.doc` must first be converted with soffice.
- Dependencies: docx (npm), pandoc, LibreOffice, Poppler `pdftoppm`; scripts need Python plus lxml/defusedxml (inferred from the shared office/ validators, not verified line by line). The unpack and XML-reading steps are **stdlib-feasible** (`zipfile` plus `xml.etree`/regex).
- Harness assumptions: "`docx` is preinstalled"; visual checks render to JPG and then "Read the images", which assumes a multimodal model with file-view ability.
- Classification: predominantly creation/editing. Investigative parts: the "Read" row, the ZIP/XML model, run fragmentation, tracked-change semantics, and the rule that comments do not render.

##### A3. `skills/xlsx/SKILL.md`
- Source: https://github.com/anthropics/skills/blob/main/skills/xlsx/SKILL.md (9,770 B ≈ 2.4k tokens). Script: `scripts/recalc.py` (34,340 B; stdlib imports plus `office.soffice`, i.e. LibreOffice).
- What it instructs:
  - Task table:
    - Bulk data → pandas.
    - **Quick look → `markitdown file.xlsx`**, one `## SheetName` per sheet. It has "No cell coordinates, so don't plan edits from it".
    - **Read a model (formulas and values) → two `load_workbook` passes.**
  - Investigative gotchas:
    - `data_only=True` gives cached values with the formulas gone; the default gives formula strings with no values.
    - Saving a `data_only` workbook destroys its formulas.
    - A file freshly written by openpyxl reads back `None` until recalculated.
    - Merged cells: only the top-left anchor holds the value.
    - Partly formatted text is flattened unless `rich_text=True`.
    - To show an error predates you, load the original with `data_only=True`.
    - "A green recalc proves your formulas *evaluate*, not that they are *right*."
  - `not_computed` lists formulas LibreOffice cannot evaluate (XLOOKUP, external links).
  - The rest covers output requirements: fonts, zero formula errors, "use formulas, never hardcoded results", financial-model colour and number conventions, and chart gotchas.
- Dependencies: openpyxl, pandas, markitdown (all "preinstalled"; pip only if an import fails); LibreOffice for recalc. Not stdlib. Values and formulas can be recovered by stdlib parsing of `xl/worksheets/*.xml` and `xl/sharedStrings.xml`, but the skill does not describe that.
- Harness assumptions: preinstalled packages; soffice auto-configured for sandboxes.
- Classification: mostly creation/editing/verification. Investigative parts: the quick-look and two-pass read, the formula-versus-cached-value semantics, and the merged-cell and rich-text caveats.

##### A4. `skills/pptx/SKILL.md`
- Source: https://github.com/anthropics/skills/blob/main/skills/pptx/SKILL.md (28,365 B ≈ 7.1k tokens).
- Scripts: slide_text.py (4,446 B), thumbnail.py, add_slide.py, clean.py, apply_theme.js, office/*.
- What it instructs:
  - **Read → `python scripts/slide_text.py deck.pptx`** prints one block per slide under `<!-- Slide number: N -->`. It covers title, text, tables, chart data (scatter/bubble charts give series names only), picture alt text and speaker notes, with shapes ordered top to bottom.
  - Visual grid: `thumbnail.py`.
  - Content QA greps `slide_text` output for placeholder text (`lorem|ipsum|TODO|[insert`).
  - Most of the file (≈80%) is pptxgenjs creation, design rules and visual QA.
- Dependencies: python-pptx (slide_text imports `pptx.package`), Pillow, lxml, defusedxml, pptxgenjs, LibreOffice, pdftoppm. Not stdlib, although slide XML (`ppt/slides/slideN.xml`, `ppt/notesSlides/`) could be parsed with zipfile and xml.etree.
- Classification: creation-dominant. Investigative parts: slide_text.py's extraction coverage (tables, chart data, alt text, notes) is a useful checklist of what to extract from slides.

##### A5. Other Anthropic skills checked
- `doc-coauthoring` (15,815 B) is a co-writing workflow, not investigation.
- The `claude-api` skill includes Managed Agents quickstart configs such as "data-analyst", "structured-extractor" and "deep-researcher" (1.5–2.4 KB each). These configure API agents rather than giving document procedure — [tree](https://github.com/anthropics/skills/tree/main/skills/claude-api/shared/managed-agents-quickstarts)
- No dedicated "research", "data analysis" or "long document" skill exists in the public repo.

#### B. OpenAI / Codex

##### B1. Public `openai/skills` ("Skills Catalog for Codex")
- Repository https://github.com/openai/skills. `main` HEAD seen: 49f948f; last push 2026-10-28. It holds 783 files in `skills/.curated/` and `skills/.system/`.
- Curated skills with any document or data angle: `pdf`, `jupyter-notebook`, `notion-research-documentation` (Notion MCP-specific), `transcribe`.
- **There is no public `documents`, `spreadsheets`/xlsx or `presentations` skill** (tree grep for spreadsheet/docx/document found only Figma and Notion files) — [tree](https://github.com/openai/skills/tree/main/skills/.curated)
- `skills/.curated/pdf/SKILL.md`:
  - Source: https://github.com/openai/skills/blob/main/skills/.curated/pdf/SKILL.md (2,517 B ≈ 0.6k tokens). Last changed 7796342 (2026-02-02). Licence: Apache-2.0 LICENSE.txt in the folder.
  - Workflow: (1) "Prefer visual review": render pages to PNG with `pdftoppm`; (2) generate with reportlab; (3) use pdfplumber or pypdf for text extraction and quick checks, "do not rely on it for layout fidelity"; (4) re-render after each change.
  - It covers `uv pip install` / `brew install poppler` / `apt-get install poppler-utils` installation, temp and output conventions (`tmp/pdfs/`, `output/pdf/`), and quality expectations.
  - Classification: creation and visual QA; extraction is mentioned in a single line.

##### B2. Codex primary-runtime bundled plugins (local install, not public)
Provenance:
- These live at `~/.codex/plugins/cache/openai-primary-runtime/{documents,pdf,spreadsheets,presentations,template-creator}/26.1218.11356/` (only version 26.1218.11356 remains in the cache).
- Codex session logs show runtime reads of `.../documents/26.1020.11127/skills/documents/SKILL.md`, `.../pdf/26.1020.11127/skills/pdf/SKILL.md` and `.../spreadsheets/26.1020.11127/skills/spreadsheets/SKILL.md`. **The exploratory session used version 26.1020.11127, which is no longer cached.**
- The plugin READMEs say each package "is generated from `lib/artifacts/artifacts_skills`" and that the plugin is "bundled into the Codex primary runtime". Each `plugin.json` gives `"repository": "https://github.com/openai/openai"` (a private repo).

Licence conflict:
- Each `plugin.json` declares `"license": "MIT"`.
- `skills/documents/LICENSE.txt`, however, says "Copyright 2026 OpenAI. All rights reserved." Its additional restrictions forbid users to "Extract these materials from the Services or retain copies", reproduce, distribute, create derivative works or reverse engineer.
- The pdf and spreadsheets packages have no LICENSE.txt.
- **Treat all of them as proprietary/non-reusable.** Summarise behaviour; do not copy text into our prompts. No public copy was found for documents, spreadsheets or presentations.

**Codex `pdf` skill** (`skills/pdf/SKILL.md`, 8,576 B ≈ 2.1k tokens; self-contained):
- A superset of the public pdf skill above. Additions:
  - CJK font-subsetting guidance (`retain_gids=True`).
  - A long AcroForm fill-and-verify procedure: inspect both `get_fields()` and the page `/Widget` annotations, then `reattach_fields()`; confirm `/V` and `/AP` after reopening; "Visual review alone is not a correctness check".
  - Codex-specific citation rules.
- Investigative bits:
  - "For PDF Q&A, inspect complete relevant pages and preserve material headings, table/figure labels, footnotes, sources, and sample sizes."
  - Every file used to support an answer must be cited with `:codex-file-citation{... purpose="source"}`.
  - PDF citations support no page locators.
- Dependencies: reportlab, pdfplumber, pypdf, Poppler (`pdftoppm`, `pdfinfo`), PyMuPDF/fontTools for the CJK path.
- Harness: Codex bundled runtime, a `:codex-file-citation` directive, `tmp/` and `output/` conventions.

**Codex `documents` skill** (`skills/documents/SKILL.md`, 15,143 B ≈ 3.8k tokens):
- Scope: "Read, create, edit, redline, and comment on Word (.docx)". The SKILL.md body is almost entirely about creation:
  - python-docx plus bundled OOXML helpers.
  - Default styles (Times New Roman 12 pt, US Letter).
  - Citation style inside documents.
  - A writing guide and render-every-page delivery.
  - A table of task guides.
- The read path is the row "Extract or inspect document content → tasks/read_review.md".
- `tasks/read_review.md` (2,633 B ≈ 0.7k tokens) is a *visual review* procedure rather than a content-investigation one:
  - Render DOCX → PDF → PNG with `render_docx.py` (LibreOffice), with paths in the `/mnt/data/...` style.
  - "Visually inspect every page."
  - "Comments frequently do NOT show up in PDF/image renders", so verify them structurally or with `pandoc --track-changes=all`.
  - For huge documents doing a read-only review, "inspect the pages needed to answer the request, including the surrounding context".
- Investigative helper scripts exist in `scripts/`: comments_extract.py, footnotes_report.py, fields_report.py, images_audit.py, heading_audit.py, table_geometry.py, a11y_audit.py, compare_diff (task). Not read line by line; their dependencies are unverified (likely python-docx/lxml).
- Citation rule for Q&A: page_number locators only, "verified against the latest render"; "Do not invent paragraph, table, cell, or other object IDs."
- Harness: `load_workspace_dependencies`, bundled LibreOffice, `:codex-file-citation`, a multimodal page view.
- Classification: creation-dominant. Investigative parts: read_review.md and the audit scripts.

**Codex `spreadsheets` skill (current cache 26.1218.11356)**: `skills/spreadsheets/SKILL.md`, 29,550 B ≈ 7.4k tokens.
- Referenced files:
  - routing/{xlsx,google_sheets,space_sheets}.md
  - style_guidelines.md (21,210 B)
  - formula_guidelines.md (24,542 B)
  - writing_quality_instructions.md
  - workflows/{create,edit}_workflows.md
  - domain_guidance/{financial_models,healthcare,marketing_advertising,scientific_research}.md
  - features/charts.md
  - references/*.md
- Its section "Read-only Q&A and audits" says: use the route's read tools; skip authoring guides; "Do not create, edit, repair, or export a workbook". It then gives three rules:
  1. Find the result by label and period, check its value and formula, and trace precedents to source inputs. "Rank actual drivers, not nearby labels."
  2. Reconcile from underlying values and formulas; keep units, rounding and periods; cite workbook evidence; report issues without fixing them.
  3. For sensitive reviews, inspect only authorized evidence.
- "Correcting a figure": trace formulas, subtotals and pasted values back to their inputs.
- Bundled Python for extraction: pandas, numpy, pypdf, python-docx, reportlab. Bundled JS: docx, pdf-lib, pdfjs-dist.
- The sibling skill `excel-live-control/references/read_only_qna.md` (1,095 B ≈ 0.3k tokens) states the same rules at more length. "Use displayed values only for presentation" and the answer should trace "to labeled assumptions or raw inputs instead of stopping at an intermediate total."
- Harness: `functions.exec`, `notify(fileText)`, `load_workspace_dependencies`, `@oai/artifact-tool` and `workbook.inspect()`, ChatGPT Spaces/Google Drive plugin routing, `:codex-file-citation` with `sheet`/`range` locators.

**Reference example: user-saved Codex "Spreadsheets" skill.** Local copy: `~/playground/spreadsheet_skill_codex.md` (467 lines, 65,314 B ≈ 16.3k tokens; file saved 2026-12-21 10:02).
- Provenance:
  - It is a user-saved copy of a vendor-bundled, proprietary skill.
  - Its frontmatter name "Spreadsheets" and its description differ from the current 26.1218 SKILL.md. Its sections also differ: Decision Boundary, Tools + Contract Requirements, Formulas, and Completion Criteria in place of "Read-only Q&A and audits".
  - It is very likely the 26.1020.11127 version Codex read during the exploratory session. Inferred, not verified, because that version is gone from the cache.
  - **No public source exists** (not in openai/skills).
  - Licence: not stated in the copy. Same proprietary caveat as B2.
- Purpose/scope: create, modify, analyze, visualize, or work with `.xlsx/.xls/.csv/.tsv` or Google Sheets. Not for live control of Excel.
- What it instructs:
  - **Decision Boundary**: Google Sheets outputs need `routing/google_sheets.md`; otherwise author local files with the artifact tool.
  - **Important Instructions**: plan the simplest correct workbook. Precedence is user request > reference/template > domain defaults > general defaults.
  - **Tools + Contract Requirements**:
    - Author with `@oai/artifact-tool` JS, using only `load_workspace_dependencies` executables (fallback `~/.cache/codex-runtimes/codex-primary-runtime/dependencies/`). Symlink `node_modules` and patch or rerun a single `.mjs` builder.
    - No openpyxl/xlsxwriter/pandas.ExcelWriter authoring unless asked.
    - "Analyze with JS/formulas, else bundled Python (libraries) and JSON/CSV intermediates".
    - At most one `workbook.help()` query when blocked.
    - Use `update_plan`.
    - Run `container_tools/mark_artifact_operation_started.mjs` before the first create/edit, but "Do not run it for read-only work".
  - Workbook Structure (tab types, names, order, checks and audit tabs, formula flow, examples): creation.
  - Formulas (construction, anchoring, dates, choosing functions, missing inputs/errors/overrides, circular references, examples): creation.
  - Writing Quality: creation.
  - Workflows: `workflows/edit_workflows.md` and `create_workflows.md` are required.
  - Resources:
    - Required: `artifact_tool_docs/API_QUICK_START.md` (read entirely) and `style_guidelines.md`.
    - As applicable: `references/template-elicitation.md`, `references/image-references.md`, **`references/read_only_qna.md` "for Q&/audits"**, `features/charts.md`.
    - Domain guidance files.
  - Create and Edits: data formatting rules.
  - Verification Rules: `workbook.recalculate()`, then `workbook.inspect({kind:"table", range, include:"values,formulas"})` and error scans.
  - Citation Requirements.
  - **Completion Criteria — "Criteria for Question / Read only requests"**: "Answer from the available workbook context." Do not edit or overwrite unless asked. Create/edit criteria add: saved to `outputs/<unique_thread_id>/`, visual verification passed.
  - Error Recovery: read the error, consult targeted help, retry with a minimal patch, continue from the existing state, and "Do not loop indefinitely".
  - Final response citations: every source file used must be cited with `:codex-file-citation{...}`, using the narrowest reliable `sheet` + `range`. "Never cite a sheet alone or guess locators."
  - **Source, PDF, and Attachment Processing**: include only the file/section/table details needed to locate supporting data; "Do not paste large PDF excerpts unless requested". Bundled Python: pandas, numpy, pypdf, python-docx, reportlab. JS: docx, pdf-lib, pdfjs-dist.
- Dependencies: Node with `@oai/artifact-tool` (proprietary), a bundled Python runtime, the Codex tools (`load_workspace_dependencies`, `update_plan`) and a container_tools script. **Nothing works in our stdlib-only container.**
- Investigative/read-only versus creation:
  - Investigative or read-only (perhaps 5% of the text): the read-only completion criterion, `references/read_only_qna.md` (not included in the saved copy), the citation-locator discipline, "Analyze with JS/formulas … JSON/CSV intermediates", the minimal-excerpt rule for attachments, and the error-recovery loop limit.
  - Everything else is creation and formatting.

#### C. Other vendors and agents
- **GitHub `github/awesome-copilot`** (MIT; 497 SKILL.md; community-contributed under GitHub's org). Three sibling skills are directly about *reading* documents: `convert-pdf-to-md`, `convert-word-to-md` and `convert-excel-to-md`. They were added by contributor Willie Yao; the last pdf change was e4a1f57 on 2026-07-15 — [convert-pdf-to-md/SKILL.md](https://github.com/github/awesome-copilot/blob/main/skills/convert-pdf-to-md/SKILL.md)
  - convert-pdf-to-md SKILL.md is 6,890 B ≈ 1.7k tokens, plus `references/setup.md` (≈0.7k) and `scripts/convert_pdf_to_md.py` (11.5 KB).
  - Instructions:
    - Trigger on any `.pdf` question ("read", "summarize", "extract data from", "compare", "analyze").
    - "Always run the bundled conversion script … do not attempt to parse PDF content directly or write ad-hoc extraction code."
    - For mixed folders, invoke all three sibling skills so no file type is "silently skipped".
    - Batch mode with `--recursive`.
    - Output goes next to the source file: a `<name>/<name>.md` plus an `img/` folder of PyMuPDF-extracted images, appended under `## Extracted Images` / `### Page N` because markitdown has no reliable page markers.
    - A troubleshooting table: an empty body means a scanned PDF, and the skill gives a fixed answer that OCR is not supported. Failed files in a batch are reported per file.
  - Dependencies (requirements.txt): `markitdown[pdf]>=0.1.0`, `pymupdf>=1.24.0`; `markitdown[xlsx]` and `markitdown[docx]` for the siblings.
  - Harness assumptions: Windows paths and PowerShell examples, an `ask_user` tool, and writes next to the source, which conflicts with a read-only mount.
  - Classification: **purely investigative and preprocessing**. It is the closest in spirit to our use, but requires pip packages.
  - Related: `pdftk-server` (4.7 KB) covers PDF manipulation; `sql-server-table-reconciliation` and `autoresearch` were not read.
- **Hugging Face `huggingface/skills`** (Apache-2.0; 28 skills): the only data skill is `skills/huggingface-datasets/SKILL.md` (4.7 KB). It is Hub-specific and needs network access, so it is not relevant (file not read in depth) — [tree](https://github.com/huggingface/skills/tree/main/skills)
- **Microsoft `microsoft/skills`** (MIT; 216 SKILL.md): mostly Azure SDK skills. `deep-wiki/skills/wiki-researcher` is for codebase research and `microsoft-docs` is for docs lookup. No document-file reading skills were found (filename grep) — [repo](https://github.com/microsoft/skills)
- **Google `google-gemini/gemini-cli`** (Apache-2.0): 25 in-repo skills; the doc-related ones (`docs-writer`, `docs-changelog`) are for writing the project's own docs, so they are not relevant — [repo](https://github.com/google-gemini/gemini-cli)
- **Vercel `vercel-labs/agent-skills`**: 9 skills, none about documents or data (filename grep) — [repo](https://github.com/vercel-labs/agent-skills)
- Cursor: no official skills repository was located (not searched exhaustively).

### Inferences
- What official skills provide for investigation is a mapping from format to tool (pdfplumber/pdftotext for PDF, pandoc or unzip-and-XML for DOCX, markitdown or two-pass openpyxl for XLSX, a slide_text-style extractor for PPTX), plus a handful of format pitfalls. They do not give a method for answering questions over collections.
- The reusable, licence-safe investigative content comes almost entirely from Anthropic (Apache-2.0) and awesome-copilot (MIT). OpenAI's bundled skills are behavioural inspiration only.
- Format facts that transfer directly to a stdlib-only investigator:
  - DOCX, XLSX and PPTX are ZIPs; extract with `zipfile`, not `unzip`, because of the symlink risk.
  - Word text is fragmented across `<w:r>` runs, so grep the joined `<w:t>` text rather than raw XML.
  - Deleted tracked text sits in `<w:delText>`.
  - Comments live in separate parts and do not render.
  - XLSX formulas and cached values are separate (`<f>` versus `<v>` in sheet XML), with strings in sharedStrings.xml. Merged ranges hold the value only in the anchor cell. A rendered view (markitdown) loses coordinates.
  - In PPTX, tables, chart data, alt text and notes are separate parts (`ppt/notesSlides`, `ppt/charts`).
  - Text extraction is not layout fidelity; preserve labels, footnotes, sources and sample sizes when answering (Codex pdf Q&A rule).
- Procedural rules worth porting from Codex, to be rewritten in our own words:
  - Locate by label and period.
  - Trace precedents to inputs.
  - Rank actual drivers, not nearby labels.
  - Reconcile from underlying values and keep units and periods.
  - Cite the narrowest locator and never guess it.
  - Report issues rather than repair them in read-only mode.
  - Retry minimally and do not loop.
- PDF is the hard case for us. Every official skill relies on pypdf, pdfplumber or Poppler, and none offers a stdlib approach to PDF text (content-stream and FlateDecode parsing). This is a gap we would have to fill ourselves.
- Size: official SKILL.md bodies range from 2k to 7k tokens. Bundled Codex skills with required resources run to 15k–30k or more, which is too heavy for a local 27B model's context. That favours short, task-specific skills under the spec's 5k-token guidance.

### Gaps
- The Codex 26.1020.11127 versions of `documents` and `pdf` that the exploratory session actually read are no longer in the local cache. Only 26.1218.11356 could be inspected; the user-saved Spreadsheets copy is presumed to be 26.1020.
- Dependencies of the Codex documents audit scripts (comments_extract.py, heading_audit.py, etc.) and of Anthropic's office validators were not verified line by line.
- The awesome-copilot sibling skills convert-word-to-md and convert-excel-to-md were inspected only via file listing and requirements.txt (markitdown[docx] and markitdown[xlsx]), not read in full. `autoresearch` and `sql-server-table-reconciliation` were not read.
- I did not verify whether the Codex presentations skill has a read-only Q&A section; its SKILL.md (40.6 KB) was not read.
- I found no official Cursor or Microsoft (markitdown team) skill for document reading. That is absence of evidence from filename greps, not a proof.
- Older history (e.g. whether openai/skills once had a public spreadsheet skill) was not checked.

## Q2. What does the Agent Skills specification assume about format, progressive disclosure and harness?

### Takeaway
The open spec (agentskills.io, maintained at `agentskills/agentskills`, Apache-2.0) is deliberately thin. It defines a folder with `SKILL.md` (YAML `name` plus `description`, plus optional license/compatibility/metadata/allowed-tools) and three-tier progressive disclosure: catalog of about 100 tokens, body under 5,000 tokens, resources on demand. It assumes only that the model can read files or call an activation tool, so it fits a bash-only local harness.

### Cited Findings
- Required frontmatter: `name` (1–64 characters, lowercase/digits/hyphens, must match the directory) and `description` (≤1024 characters, saying both what the skill does and when to use it). Optional: `license`, `compatibility` (≤500 characters, e.g. required packages or network access), `metadata`, and experimental `allowed-tools` — [specification.mdx](https://github.com/agentskills/agentskills/blob/main/docs/specification.mdx) (also published at https://agentskills.io/specification)
- Progressive disclosure: metadata of about 100 tokens is loaded at startup for all skills; the SKILL.md body (recommended under 5,000 tokens) is loaded on activation; scripts/references/assets are loaded only when required. "Keep your main `SKILL.md` under 500 lines"; keep file references "one level deep" — [specification.mdx](https://github.com/agentskills/agentskills/blob/main/docs/specification.mdx)
- Optional directories: `scripts/` (self-contained or with documented dependencies), `references/` (e.g. REFERENCE.md, FORMS.md, domain files) and `assets/` — [specification.mdx](https://github.com/agentskills/agentskills/blob/main/docs/specification.mdx)
- Client guide:
  - Three tiers costed at "~50-100 tokens per skill" for the catalog.
  - Catalog placed either in the system prompt or in an activation tool's description.
  - Activation either by the model reading SKILL.md with its file-read tool or through a dedicated `activate_skill` tool.
  - Most implementations rely on "the model's own judgment" rather than keyword triggers.
  - Gate project-level skills on trust, because untrusted repositories can inject instructions.
  - Omit the catalog entirely when no skills exist.
  - [adding-skills-support.mdx](https://github.com/agentskills/agentskills/blob/main/docs/client-implementation/adding-skills-support.mdx)
- Anthropic's repository template requires only `name` and `description` — [README](https://github.com/anthropics/skills/blob/main/README.md)
- Codex adds non-spec extensions: an `agents/openai.yaml` per skill and a `.codex-plugin/plugin.json` wrapper (seen in openai/skills and the local plugin cache) — [openai/skills tree](https://github.com/openai/skills/tree/main/skills/.curated/pdf)

### Inferences
- Our harness can adopt the spec directly:
  - Put a name/description catalog in the system prompt and let the model `cat` the SKILL.md through bash, which is file-read activation.
  - Mount skills read-only inside the container.
  - Use `compatibility` to state "Python 3.12 stdlib only; no network".
- The spec's 5k-token body budget and one-level references matter even more for a local 27B model than for Claude.

### Gaps
- How agentskills.io-compliant clients behave with non-Claude local models (Ollama) is not documented in the spec. The clients list was not examined.
