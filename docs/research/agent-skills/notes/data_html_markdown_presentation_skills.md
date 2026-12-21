# Agent skills for data, HTML/Markdown and presentation investigation

Scope: reusable agent skills (SKILL.md / Agent Skills format) for tabular/CSV/spreadsheet analysis and data-quality auditing, JSON exploration, HTML/Markdown reading, and presentation reading. Emphasis: investigative/analytical guidance usable by a local LLM with one bash tool in a read-only container (Python 3.12 stdlib + coreutils + `file`; no pandas, no network).

Method: individual files read on 2026-12-21 via `gh api repos/<repo>/contents/<path>` (default-branch HEAD) and GitHub code search (`filename:SKILL.md` + terms). Nothing cloned or installed. Token estimates are characters/4 (they understate Chinese-language files, where one character is often about one token). Commits recorded where I fetched them: anthropics/skills HEAD `c82f95b` (2026-12-04); anthropics/knowledge-work-plugins HEAD `cda82fc` (2026-12-18). Other repos: HEAD as of 2026-12-21, last-push date noted.

Baseline (from the coordinator): a local copy of the OpenAI Codex "Spreadsheets" skill at `~/playground/spreadsheet_skill_codex.md` (65,314 chars, ≈16.3k tokens). Cited below as [Codex Spreadsheets, local copy].

---

## Q1. Official baselines: Anthropic xlsx/pptx and Codex Spreadsheets. Which parts are analytical and which are about creation?

### Takeaway
All three official skills are mostly about creating and editing files. Their analytical content is thin. It amounts to how to read files (markitdown or a two-pass openpyxl load for xlsx; a `slide_text.py` extractor for pptx) plus some verification rules aimed at the skill's own formulas. Codex Spreadsheets is the exception: its verification and "missing inputs" rules say a lot about honest computation, and that carries over well to an investigator. None of them works in a stdlib-only container without changes.

### Cited Findings
**Anthropic `xlsx`.** File: `skills/xlsx/SKILL.md`, 9,770 chars (≈2.4k tokens), plus `scripts/` (recalc.py, office helpers). Seen at commit `c82f95b`.
- The opening task table routes work four ways: create/edit → `openpyxl`; bulk data → `pandas`; quick look → `markitdown file.xlsx` ("No cell coordinates, so don't plan edits from it"); reading a model → "two `load_workbook` passes". [xlsx SKILL.md](https://github.com/anthropics/skills/blob/main/skills/xlsx/SKILL.md)
- Reading guidance: `data_only=True` gives cached values with the formulas gone, and the default load gives formulas with no values, so one pass cannot give both. Saving a `data_only` workbook destroys its formulas. A formula openpyxl has just written reads back as `None` until it is recalculated. [xlsx SKILL.md](https://github.com/anthropics/skills/blob/main/skills/xlsx/SKILL.md)
- One verification principle carries over to analysis: "A green recalc proves your formulas evaluate, not that they are right". Off-by-one ranges give clean files with wrong numbers, so write 2–3 formulas and check them before building out. [xlsx SKILL.md](https://github.com/anthropics/skills/blob/main/skills/xlsx/SKILL.md)
- To check whether an error predates you, load the original with `data_only=True` and look at that cell. [xlsx SKILL.md](https://github.com/anthropics/skills/blob/main/skills/xlsx/SKILL.md)
- Everything else (fonts, colour conventions for financial models, LibreOffice formula compatibility, chart gotchas) is creation. Dependencies: openpyxl, pandas, markitdown, LibreOffice. Classification: creation-dominant, with a small reading section. [xlsx SKILL.md](https://github.com/anthropics/skills/blob/main/skills/xlsx/SKILL.md)
- Licence: `skills/xlsx/LICENSE.txt` at this commit is the Apache License 2.0 text. The same holds for pptx. Earlier versions of these document skills were described as source-available/proprietary; that history is from memory and I did not re-verify it. [xlsx LICENSE.txt](https://github.com/anthropics/skills/blob/main/skills/xlsx/LICENSE.txt)

**Anthropic `pptx`.** File: `skills/pptx/SKILL.md`, 28,365 chars (≈7.1k tokens).
- Reading is one row of the task table: `python scripts/slide_text.py deck.pptx`, which outputs one block per slide under `<!-- Slide number: N -->` markers. `thumbnail.py` gives a visual grid. [pptx SKILL.md](https://github.com/anthropics/skills/blob/main/skills/pptx/SKILL.md)
- `slide_text.py` returns "every slide's title, text, tables, chart data (scatter and bubble charts: series names only), picture alt text and speaker notes, as markdown". The script is 4,446 chars and imports `os, re, sys, zipfile` plus `from pptx.package import Package`, so it depends on python-pptx and is not stdlib-only. [pptx SKILL.md](https://github.com/anthropics/skills/blob/main/skills/pptx/SKILL.md); [slide_text.py](https://github.com/anthropics/skills/blob/main/skills/pptx/scripts/slide_text.py)
- The skill notes that a `.pptx` is a ZIP of XML and shows a stdlib unzip: `python3 -c "import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall('unpacked')"`. Slides live in `ppt/slides/slideN.xml`. [pptx SKILL.md](https://github.com/anthropics/skills/blob/main/skills/pptx/SKILL.md)
- Classification: over 90% creation (pptxgenjs, themes, design rules, validation).

**OpenAI Codex "Spreadsheets"** [Codex Spreadsheets, local copy].
- Its scope covers "create, modify, analyze, visualize" for xlsx/xls/csv/tsv/Google Sheets. Authoring uses `@oai/artifact-tool` (JS). For analysis it says "Analyze with JS/formulas, else bundled Python (libraries) and JSON/CSV intermediates". Bundled Python includes pandas, numpy, pypdf and python-docx (section "Source, PDF, and Attachment Processing").
- "Criteria for Question / Read only requests" is a single rule: answer from the available workbook context and do not edit unless asked. Q&A and audits are routed to a separate `references/read_only_qna.md`, which is not in the local copy (unverified).
- "Verification Rules" is the richest investigative content of the three official skills. It says to check what each source row represents, units, reporting periods, and the numerators and denominators of rates. Spot-check representative metrics against source data or an independent calculation. Trace headline results back to their inputs. Check copied formulas at first, middle and later rows. Reconcile key totals to independent source controls with suitable tolerances. Test boundaries: blank versus zero, missing or duplicate keys, period cutoffs, rounding. And "a failed detail calculation must not disappear into a healthy zero".
- "Missing Inputs, Errors and Overrides" says: do not invent missing data or swap in a different metric or denominator. Distinguish a real zero from missing, unavailable and not-applicable. Never blanket-wrap formulas in `IFERROR(...,0)`. And "A SUMIFS result of zero does not prove matching records exist", so keep a source-coverage test. A matched lookup key does not prove its value is populated.
- Citation requirements for Q&A: every file used to support an answer must be cited, at the "narrowest reliable `sheet` + `range`, including the exact cell for a discrete value", and you must "never … guess locators" (section "Additional citation guidance"). The citation syntax `:codex-file-citation{...}` is specific to the Codex harness.
- Harness assumptions throughout: artifact-tool JS API, `mark_artifact_operation_started.mjs`, `workbook.inspect/render/recalculate`, and the output directory `outputs/<thread_id>/`. No licence is stated in the local copy (unverified).
- No public copy: `openai/skills` `skills/.curated` currently lists `pdf` and `jupyter-notebook` but has no `spreadsheet` or `slides` directory (404). A JetBrains repo carries a "slides" skill (pptxgenjs, creation) whose frontmatter says `author: OpenAI` and points to `openai/skills` commit `e6afb0d…/skills/.curated/slides`, Apache-2.0. [openai/skills curated listing](https://github.com/openai/skills/tree/main/skills/.curated); [JetBrains/skills slides/SKILL.md](https://github.com/JetBrains/skills/blob/main/slides/SKILL.md)

### Inferences
- For our investigator, the Codex verification and missing-input rules can be lifted almost verbatim once the formula and workbook terms are made generic ("a zero sum does not prove matching records exist"; "check the denominator and population"; "reconcile to an independent control"). They are the closest official text to the uniqueness-versus-continuity confusion and silent-zero failures we have seen.
- Anthropic's "green ≠ right" plus "check 2–3 before scaling" principle generalises to "compute the answer two ways before reporting".

### Gaps
- Codex `references/read_only_qna.md` (the audit/Q&A reference) was not available, so its contents are unknown.
- No official Codex document or presentation-reading skill was found publicly.

---

## Q2. Community skills for CSV/tabular analysis, data quality, statistics and forensic accounting

### Takeaway
The most useful investigative text is in Anthropic's `knowledge-work-plugins/data` skills (`explore-data`, `validate-data`, `statistical-analysis`, `analyze`; Apache-2.0). They give profiling checklists, a pitfall catalogue and cross-validation methods, but they assume a SQL warehouse or pandas. The only stdlib-only CSV implementation I found is K-Dense's `exploratory-data-analysis`, whose scripts use `csv.reader(strict=True)` and reject non-rectangular rows (MIT). Forensic content on Benford's law and amounts just below approval thresholds is in `lm93129/claude-for-audit` (Chinese, Apache-2.0 file) and `asgard-ai-platform` (MIT). Several popular community CSV skills teach the exact anti-pattern we observed: `awk -F','` with no warning about quoted fields.

### Cited Findings
**anthropics/knowledge-work-plugins, `data/skills/explore-data/SKILL.md`** (11,520 chars, ≈2.9k tokens; self-contained apart from a CONNECTORS.md pointer; Apache-2.0; commit `cda82fc`). [explore-data](https://github.com/anthropics/knowledge-work-plugins/blob/main/data/skills/explore-data/SKILL.md)
- Workflow: access the data (warehouse MCP, a file, or ask the user) → understand structure → profile → flag quality issues → find relationships → suggest dimensions and metrics → recommend follow-up analyses.
- Table-level questions: row and column counts; "What is the grain (one row per what)?"; "What is the primary key? Is it unique?"; date coverage.
- Classify each column as identifier, dimension, metric, temporal, text, boolean or structural.
- Profile for all columns: null rate, distinct count, cardinality ratio, the top 5–10 values, and the bottom 5 values "to spot anomalies". Numeric columns: min/max/mean/median, SD, p1–p99, zero count, negative count. Strings: length range, empty count, pattern/format, case consistency, leading/trailing whitespace. Dates: range, future dates, "gaps in time series".
- Quality flags: nulls above 5% warn and above 20% alert. Watch for low- or high-cardinality surprises; placeholders ("N/A", "TBD", "999999"); duplicates on the natural key; skew; encoding and format inconsistency; cross-column rules (status "completed" with a null completion date); "Round number bias". Includes a Benford-free distribution taxonomy, segmentation advice, and correlations with |r|>0.7 flagged for investigation.
- Classification: investigative. Tools: SQL or pandas are implied, but the checks are easy to express with `csv` + `statistics` + `collections.Counter`.

**`data/skills/validate-data/SKILL.md`** (14,916 chars, ≈3.7k tokens). [validate-data](https://github.com/anthropics/knowledge-work-plugins/blob/main/data/skills/validate-data/SKILL.md)
- QA an analysis before reporting: framing, population definition, metric definitions, then a checklist covering data quality, calculation, reasonableness and presentation. The pitfall catalogue covers join explosion, survivorship bias, incomplete periods, denominator shifting, the average of averages, timezones, selection bias, Simpson's paradox and multiple testing.
- Cross-validation techniques: "Calculate the same metric two different ways"; spot-check individual records by tracing them manually; compare against benchmarks; reverse-engineer totals; run boundary checks on a single day, a single entity or a single category.
- Red flags: round-number results, rates at exactly 0% or 100%, "Results that perfectly confirm the hypothesis", and identical values across segments.
- Ends with a confidence rating: ready / share with caveats / needs revision. Classification: investigative (self-review).

**`data/skills/statistical-analysis/SKILL.md`** (10,434 chars, ≈2.6k tokens) and **`analyze/SKILL.md`** (4,432 chars, ≈1.1k tokens). [statistical-analysis](https://github.com/anthropics/knowledge-work-plugins/blob/main/data/skills/statistical-analysis/SKILL.md); [analyze](https://github.com/anthropics/knowledge-work-plugins/blob/main/data/skills/analyze/SKILL.md)
- statistical-analysis: when to use mean or median; IQR; outliers by z>3, IQR×1.5 or percentiles (pandas code); "Do NOT automatically remove outliers"; time-series residual anomalies; the basics of hypothesis testing; cautions on multiple comparisons and Simpson's paradox.
- analyze: sort the question into quick answer, full analysis or formal report. Then "Validate Before Presenting": row-count sanity, nulls, magnitude, trend gaps, and "subtotals sum to totals".

**K-Dense-AI/claude-scientific-skills, `skills/exploratory-data-analysis/SKILL.md`** (14,722 chars, ≈3.7k tokens; 6 reference files; 12 scripts of which `_tabular.py` is 32,782 chars; MIT; 61k stars; pushed 2026-12-21). [EDA SKILL.md](https://github.com/K-Dense-AI/claude-scientific-skills/blob/main/skills/exploratory-data-analysis/SKILL.md)
- States that "The bundled core CSV/TSV/strict-JSON tools use only the Python standard library", with no network calls. Optional NumPy, h5py and similar cover scientific formats. [EDA SKILL.md](https://github.com/K-Dense-AI/claude-scientific-skills/blob/main/skills/exploratory-data-analysis/SKILL.md)
- I verified the code: `_tabular.py` imports only `csv, hashlib, heapq, math, statistics, collections, dataclasses, datetime, pathlib`. It opens files with `encoding="utf-8-sig", newline=""` and `csv.reader(..., strict=True)`. It raises an error on an empty header or a duplicate or empty column name and "the table contains a non-rectangular row". It caps field size, counts duplicate rows, and reports truncation. [_tabular.py](https://github.com/K-Dense-AI/claude-scientific-skills/blob/main/skills/exploratory-data-analysis/scripts/_tabular.py)
- Workflow: confirm the approved root → run a manifest (`capability_manifest.py`) → run the narrowest tool (`eda_analyzer.py`, `tabular_profile.py --missing-token NA`, `missingness_leakage_audit.py`, `distribution_sensitivity.py --column`) → add context from a single reference file.
- Reasoning rules: keep raw data read-only. "Report scanned scope and truncation. Never extrapolate counts silently." Keep missing, non-detect and true zero distinct. "Compare mean/SD with median/IQR/MAD". Flags are not deletion rules. Label post-hoc patterns as exploratory. No causal claims.
- Harness assumptions: a `--root` path sandbox and scientific-data framing (leakage, splits, LOD/LOQ). Classification: investigative. This is the most directly reusable implementation for our container.

**coffeefuelbump/csv-data-summarizer-claude-skill, `SKILL.md`** (5,692 chars, ≈1.4k tokens; no licence file; 496 stars; pushed 2025-10-16). [SKILL.md](https://github.com/coffeefuelbump/csv-data-summarizer-claude-skill/blob/main/SKILL.md)
- Uses pandas, matplotlib and seaborn. The core instruction is behavioural ("DO NOT ASK THE USER WHAT THEY WANT TO DO WITH THE DATA"): run a full automatic analysis, adapt it to the domain type (sales, finance and so on), produce every relevant chart. It has no verification, no parsing robustness and no quality checks beyond "missing data analysis". Classification: mixed, report generation. Low relevance apart from being an example of what to avoid.

**zeroclaw-labs/zeroclaw-skills, `skills/data-analyst/SKILL.md`** (5,885 chars, ≈1.5k tokens; frontmatter says MIT but the repo has no LICENSE file; pushed 2026-09-24). [data-analyst](https://github.com/zeroclaw-labs/zeroclaw-skills/blob/main/skills/data-analyst/SKILL.md)
- "Profile first": shape, types, nulls, the first 5 rows, mixed types, duplicates. When reporting aggregates, state the column and filters. Give percentages "with the absolute count alongside".
- Anomalies: IQR by default; rolling-mean ±2SD for time series; "Always state the method and threshold used"; "Don't over-flag" (if more than 10% of rows are flagged, the threshold is probably too aggressive). "Never silently drop or modify rows." For over 100k rows, sample for exploration but use the full data for final aggregates.
- Libraries are not specified. Classification: investigative with some visualisation.

**aAAaqwq/AGI-Super-Team, `skills/csv-pipeline/SKILL.md`** (12,575 chars, ≈3.1k tokens; repo MIT; also copied in modbender/skill-library-mcp, SenseTime-FVG/sensenova-claw and Kernel8901). [csv-pipeline](https://github.com/aAAaqwq/AGI-Super-Team/blob/main/skills/csv-pipeline/SKILL.md)
- "Quick Operations with Standard Tools" recommends `awk -F',' 'NR>1 {sum += $4} END {print sum}' data.csv`, `awk -F',' '!seen[$2]++'` for de-duplication, and `sort -u` over raw lines. A grep for "quote" finds no warning about quoted fields containing commas.
- Its Python section correctly uses `csv.DictReader` and includes group/aggregate, join and dedupe helpers, CSV↔JSON/JSONL conversion, type validation and large-file handling. Classification: mixed, transformation-oriented. Its widely copied awk section is a likely origin of the naive-split habit in models' priors (inference).

**x-cmd/x-cmd, `mod/skill0/lib/skill0/it/csv/SKILL.md`** (1,694 chars; Apache-2.0). It suggests `x csv` or `python3 -c "import csv…csv.DictReader(sys.stdin)"`, or mlr/xsv/csvkit. Minimal, with no investigative content. [x-cmd csv](https://github.com/x-cmd/x-cmd/blob/main/mod/skill0/lib/skill0/it/csv/SKILL.md)

**DuckDB skills** (SQL over CSV; not usable without the duckdb binary):
- PovertyAction/ipa-research-data-science-hub `.claude/skills/duckdb/SKILL.md` (15,663 chars; CC-BY-4.0): a DuckDB CLI reference covering `read_csv('data.csv')`, globbing, dedupe and export. A reference rather than an investigative skill. [link](https://github.com/PovertyAction/ipa-research-data-science-hub/blob/main/.claude/skills/duckdb/SKILL.md)
- yharby/duckdb-skill `SKILL.md` (31,903 chars; MIT): spatial focus, but it has a reusable "Discovery → Understanding → Analysis" stance. Run `DESCRIBE` and `SUMMARIZE FROM 'data.csv'` first ("SUMMARIZE reveals data quality issues"), "Start narrow, expand" with WHERE + LIMIT, and SUMMARIZE intermediate results to verify transformations. [link](https://github.com/yharby/duckdb-skill/blob/main/SKILL.md)

**Forensic accounting / Benford**
- lm93129/claude-for-audit `forensic-audit/skills/benford-analysis/SKILL.md` (8,233 chars, in Chinese; the repo's LICENSE file is Apache 2.0 although GitHub reports NOASSERTION; 9 stars; pushed 2026-05-18). Applicability: more than 500 records, naturally generated multi-digit values, not IDs or invoice numbers, not capped ranges. Steps: drop zeros, negatives and single-digit values → first-digit table with Z per digit (|Z|>1.96/2.58/3.29) → χ² with 8 degrees of freedom (critical values 15.51 and 20.09) → MAD (≤0.004 / 0.008 / 0.015) → first-two-digit test when deviant. An excess of leading digits 10–19 "may indicate amounts held under ¥100/¥1,000 thresholds". Then pull the transactions behind the deviant digits. It warns that deviation ≠ fraud. Classification: investigative. Computable with the stdlib (`math.log10`, `collections.Counter`). [benford-analysis](https://github.com/lm93129/claude-for-audit/blob/main/forensic-audit/skills/benford-analysis/SKILL.md)
- Same repo, `forensic-audit/skills/transaction-analysis/SKILL.md` (8,665 chars, Chinese). A six-dimension anomaly scan. Time: weekend or after-hours postings, period-end clustering, back-dated entries. Amount: round amounts, "略低于审批权限阈值" (just below the approval-authority threshold; the example is 19 items between ¥950k and ¥990k against a ¥1m limit), reversal followed by re-entry, repeated identical amounts, outliers per counterparty. Also counterparty (new vendors, related parties, circular A→B→C→A flows), account pairings, fund flows and network. Loads a "Practice Profile" first and assumes ERP/bank MCP servers. Sibling skills: `red-flags` (9,284 chars), `data-forensics` (10,100 chars), `whistleblower-triage`, `cold-start-interview`. This is the only skill found that explicitly names the below-threshold check. [transaction-analysis](https://github.com/lm93129/claude-for-audit/blob/main/forensic-audit/skills/transaction-analysis/SKILL.md)
- asgard-ai-platform/skills `algo-risk-benford/SKILL.md` (4,510 chars, ≈1.1k tokens; MIT; 253 stars). Its "IRON LAW": the data must be naturally occurring and span orders of magnitude. Phase gates: at least 500 records and at least 2 orders of magnitude → chi-squared/MAD/KS → MAD conformity bands (<0.006, 0.006–0.012, 0.012–0.015, >0.015). Edge cases include "Round number spike … threshold manipulation". It outputs JSON. Note that its MAD bands differ from claude-for-audit's (0.004/0.008/0.015); both are presented as conventions. [algo-risk-benford](https://github.com/asgard-ai-platform/skills/blob/main/algo-risk-benford/SKILL.md)
- Felpix-Studios/social-science-research-codex `skills/data-analysis/SKILL.md` (15,635 chars; MIT): an end-to-end R or Python empirical workflow with an ingestion phase for non-tabular inputs. Research-project oriented; only skimmed (headings). [link](https://github.com/Felpix-Studios/social-science-research-codex/blob/main/skills/data-analysis/SKILL.md)

### Inferences
- **Compared with Codex Spreadsheets:** Codex has the strongest rules on verification and honest gaps (denominators, a zero sum not proving coverage, reconciling to controls, boundary tests, precise citation of cells). Community skills mostly lack these. The exceptions are `validate-data` (two-way calculation, record tracing, boundary checks) and K-Dense EDA (report scope and truncation). Going the other way, community skills supply what Codex lacks: systematic column profiling and placeholder/anomaly heuristics (`explore-data`), statistical caution (`statistical-analysis`), forensic patterns such as Benford, below-threshold amounts, round amounts and duplicate amounts (claude-for-audit), and an actual stdlib CSV parser contract (K-Dense).
- **Uniqueness versus continuity:** no skill found explicitly separates "is the ID unique?" from "is the sequence gap-free?". `explore-data` asks "Is it unique?" and separately mentions "gaps in time series". claude-for-audit `red-flags` and `data-forensics` did not match a grep for sequence-gap terms (断号/连续 used in that sense). This distinction would need to be written ourselves.
- **Just below a threshold:** only claude-for-audit `transaction-analysis` names it. The Benford two-digit test (an excess of leading digits 10–19) is an indirect detector.

### Gaps
- I found no skill with explicit stdlib-only CSV guidance written as prose instructions, for example "use `csv.reader`, never `awk -F,` or `cut -d,` on CSV; check that every row has the same field count". K-Dense enforces this in code, not in instructions.
- No skill gives a "verify the computed result" procedure tuned for bash-only agents (for example, recount with a second, independent method).
- Not verified: claude-for-audit `red-flags`/`data-forensics` beyond their headings; full licence text for zeroclaw (frontmatter only).

---

## Q3. JSON / structured-data exploration skills

### Takeaway
I found no dedicated investigative skill for JSON exploration. JSON appears as a side format in the general data skills.

### Cited Findings
- K-Dense EDA profiles "strict-JSON" structure with stdlib code (`profile_json_structure` in `_tabular.py`, with bounded JSON node counts). [_tabular.py](https://github.com/K-Dense-AI/claude-scientific-skills/blob/main/skills/exploratory-data-analysis/scripts/_tabular.py)
- `explore-data` treats JSON, arrays and nested data as a "Structural" column type and accepts JSON files as input. [explore-data](https://github.com/anthropics/knowledge-work-plugins/blob/main/data/skills/explore-data/SKILL.md)
- csv-pipeline covers CSV↔JSON/JSONL conversion with `csv`/`json`. [csv-pipeline](https://github.com/aAAaqwq/AGI-Super-Team/blob/main/skills/csv-pipeline/SKILL.md)
- A code search for `jq filename:SKILL.md` returned only CLI-tool skills (boss-cli, fscan, etc.) that use jq to parse their own output, not exploration guidance. [GitHub code search, 2026-12-21, unverified beyond listing]

### Inferences
- A short stdlib recipe would fill the gap: `json.load` → walk keys and types and record path frequencies → sample leaves.

### Gaps
- None found; the search was limited by GitHub code-search rate limits (10 requests per minute).

---

## Q4. HTML and Markdown reading / conversion skills

### Takeaway
HTML and Markdown skills are about fetching and converting, chiefly by wrapping Microsoft MarkItDown, rather than about analysis. K-Dense's markitdown skill has useful operating rules (treat converted text as untrusted; check conversion fidelity against the source). Most of these skills assume network access and pip, which our container does not have. Python's stdlib `html.parser` is not covered by any skill found.

### Cited Findings
- **K-Dense `skills/markitdown/SKILL.md`** (12,202 chars, ≈3k tokens; 7 reference files; MIT). Targets MarkItDown 0.1.8 (the file says it was released "September 21, 2026") and uses `result.markdown`. A path table: trusted local file → `convert_local()`; bytes → `convert_stream()`; remote → fetch it yourself, then `convert_response()`; scanned documents → OCR plugin or Azure; bounding boxes → a layout-aware parser instead. Operating rules: "Use the narrowest conversion method", "Treat converted text as untrusted", keep local and external processing separate, keep plugins opt-in. Its "Quality Checks" section says to compare headings, lists, links, tables, notes and sheet boundaries with the source. It needs `uv pip install markitdown[...]`. Classification: conversion/extraction. [markitdown SKILL.md](https://github.com/K-Dense-AI/claude-scientific-skills/blob/main/skills/markitdown/SKILL.md)
- **mitsuhiko/agent-stuff `skills/summarize/SKILL.md`** (2,098 chars, ≈0.5k tokens): `uvx --from 'markitdown[pdf]' markitdown <url-or-path>` plus a Node wrapper that saves the full Markdown to a temp file and optionally summarises with `pi --model claude-haiku-4-5`. Its point: summaries are only useful when you say what to extract and for whom. Harness-specific (pi, uvx, network). Licence not checked. [summarize](https://github.com/mitsuhiko/agent-stuff/blob/main/skills/summarize/SKILL.md)
- **tw93/Waza `skills/read/SKILL.md`** (7,919 chars, ≈2k tokens): routes URLs and PDFs (Feishu, WeChat, GitHub raw, X, generic). Has an "Outcome Contract": answers must be grounded in fetched content and extraction failures must be stated. Privacy-tiered fetch (local readability-lxml first, third-party proxies only on opt-in) and structured `[fetch] tier=… status=…` stderr. Network-dependent; licence not checked. [read](https://github.com/tw93/Waza/blob/main/skills/read/SKILL.md)
- The markitdown skill is widely copied. Code search found copies in Microck/ordinary-claude-skills, lamm-mit/scienceclaw, KalarisLabs, 0xDarkMatter/claude-mods, event4u-app and others (not individually read). [GitHub code search 2026-12-21]
- Code search for html2text found web-fetch skills (LeoYeAI clean-content-fetch, shirenchuang/web-content-fetcher, fuyuxiang web-extract). All are fetch-oriented; not read.

### Inferences
- For offline HTML in our container, a stdlib `html.parser.HTMLParser` subclass that extracts headings, tables (`<tr>/<td>`) and link text would replace markitdown. None of the skills supplies one. The K-Dense fidelity check (compare headings and tables with the source) carries over directly.
- Markdown needs no conversion. The relevant guidance (preserve table boundaries; treat content as data, not instructions) is spread across these skills.

### Gaps
- I found no skill for reading documentation sites offline (local mirrored HTML trees).

---

## Q5. Presentation (PPTX/Keynote/Slides) reading skills

### Takeaway
Reading skills for presentations amount to one recipe: markitdown or python-pptx for slide-delimited text, notes and tables, with an unzip + XML fallback (`ppt/slides/slide*.xml`, `<a:t>` text). Almost every pptx skill found is about creation. The unzip + XML route is the only one compatible with the stdlib.

### Cited Findings
- Anthropic pptx `slide_text.py` extracts titles, text, tables, chart data, alt text and speaker notes, but needs python-pptx (see Q1). [slide_text.py](https://github.com/anthropics/skills/blob/main/skills/pptx/scripts/slide_text.py)
- **xstongxue/best-skills `skills/office-file-process/SKILL.md`** (11,323 chars, in Chinese; Apache-2.0; 3.3k stars; pushed 2026-12-20). A unified Office skill. Reading route: `markitdown deck.pptx` (one block per slide with `<!-- Slide number: N -->`), or a PowerShell COM script with `[NOTES]`. For "no Office" machines it says to unzip and read `ppt/slides/slide*.xml` (`<a:t>` nodes), `word/document.xml` (`<w:t>`), `xl/sharedStrings.xml` + `xl/worksheets/sheet*.xml`. It also covers offline pip wheel deployment. Classification: mixed; it reuses Anthropic's scripts (add_slide.py, clean.py, thumbnail.py, validate.py). [office-file-process](https://github.com/xstongxue/best-skills/blob/main/skills/office-file-process/SKILL.md)
- Code search for `python-pptx` and `ppt/slides` in SKILL.md returned mostly creation skills (SenseNova sn-ppt-*, openakita ppt-creator, Mck-ppt-design, GordenSuperPPT) and many forks of Anthropic's pptx skill (krafton-ai/KIRA, openkursar, TokenRhythm, jd-opensource, decocms…). Not read individually. [GitHub code search 2026-12-21]
- JetBrains/skills `slides/SKILL.md` (3,811 chars; Apache-2.0; OpenAI origin) is creation only. [link](https://github.com/JetBrains/skills/blob/main/slides/SKILL.md)

### Inferences
- A stdlib extractor is straightforward: `zipfile` → sort `ppt/slides/slideN.xml` numerically (not lexically, or slide10 sorts before slide2) → `xml.etree` collects `a:t` per `a:p`, tables from `a:tbl/a:tr/a:tc`, and notes from `ppt/notesSlides/`. No skill spells out the numeric-sort or notes-mapping pitfalls (notes map through `_rels`). That part is my inference and has not been verified against a skill.

### Gaps
- No skills found for Keynote or Google Slides reading (Google Slides appears only via MCP connectors, which were out of scope).

---

## Q6. Overlaps, gaps and relevance to the local computational investigator

### Takeaway
The pieces exist but are scattered. Profiling checklists come from `explore-data`, self-verification from `validate-data` and Codex, a stdlib CSV contract from K-Dense code, and forensic heuristics from claude-for-audit. None of them combines robust stdlib CSV parsing, systematic profiling, independent verification and threshold or sequence anomaly checks in a form suited to a bash-only local model. A purpose-written skill drawing on these (respecting their licences: Apache-2.0/MIT allow reuse with attribution; coffeefuelbump has no licence and cannot be reused) appears necessary.

### Cited Findings
- Overlap: Anthropic xlsx, xstongxue and mitsuhiko all route "quick look" reads through markitdown. [xlsx](https://github.com/anthropics/skills/blob/main/skills/xlsx/SKILL.md); [office-file-process](https://github.com/xstongxue/best-skills/blob/main/skills/office-file-process/SKILL.md); [summarize](https://github.com/mitsuhiko/agent-stuff/blob/main/skills/summarize/SKILL.md)
- Overlap: IQR×1.5 as the default outlier rule appears in statistical-analysis and zeroclaw data-analyst. [statistical-analysis](https://github.com/anthropics/knowledge-work-plugins/blob/main/data/skills/statistical-analysis/SKILL.md); [data-analyst](https://github.com/zeroclaw-labs/zeroclaw-skills/blob/main/skills/data-analyst/SKILL.md)
- Overlap: both Benford skills share the 500-record minimum and the "not IDs or capped ranges" exclusions but differ in their MAD bands. [benford-analysis](https://github.com/lm93129/claude-for-audit/blob/main/forensic-audit/skills/benford-analysis/SKILL.md); [algo-risk-benford](https://github.com/asgard-ai-platform/skills/blob/main/algo-risk-benford/SKILL.md)
- Conflict: csv-pipeline teaches `awk -F','` on CSV, while K-Dense code rejects anything not parsed by `csv.reader(strict=True)` as rectangular. [csv-pipeline](https://github.com/aAAaqwq/AGI-Super-Team/blob/main/skills/csv-pipeline/SKILL.md); [_tabular.py](https://github.com/K-Dense-AI/claude-scientific-skills/blob/main/skills/exploratory-data-analysis/scripts/_tabular.py)

### Inferences (relevance, ranked)
1. **validate-data + Codex "Verification Rules"/"Missing Inputs"**: highest value for self-verification (two-way calculation, record tracing, a zero not proving coverage, denominator and population checks). Pure prose, so it ports to any harness.
2. **K-Dense EDA**: the only stdlib, offline, CSV-correct implementation. Its scripts could be adapted (MIT) or its contract restated as instructions (utf-8-sig, `newline=""`, strict parsing, rectangularity, report truncation).
3. **explore-data**: the profiling checklist (grain, key uniqueness, the bottom-5 values, placeholders, round-number bias). It needs translating from SQL/pandas to `csv`/`statistics`.
4. **claude-for-audit transaction-analysis + Benford skills**: domain checks for payment registers (just below threshold, round amounts, duplicate amounts, period-end clustering, Benford's first two digits). Translation from Chinese is needed; the ERP/MCP assumptions should be dropped.
5. HTML/markdown/pptx skills: low direct relevance. The stdlib unzip + XML route and the "compare converted structure with the source" check are the reusable ideas.
- Missing everywhere and worth writing ourselves: (a) a "never split CSV with awk/cut/IFS" rule with a ready `python3 -c 'import csv…'` idiom; (b) uniqueness versus continuity as two named checks (duplicate IDs; gaps in sorted numeric IDs or dates); (c) a threshold-proximity check (count values in the band [T−δ, T) and compare it with the band [T, T+δ)); (d) "verify by an independent second method before answering". Instruction size for comparison: the most useful individual skills run 1–4k tokens each, so a combined investigator skill of roughly 2–3k tokens is in line with existing practice.

### Gaps
- GitHub code search was rate-limited (10 per minute). Searches for "SKILL.md html extraction", "skills pandas" and "data validation" were not run in every phrasing, so the community coverage is a sample, not a census.
- I did not read the many forks and copies; licences for tw93/Waza and mitsuhiko/agent-stuff were not checked.
