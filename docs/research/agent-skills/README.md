# Agent skills: a survey of existing reusable skills (2026-12-21)

A survey of existing agent skills: the Agent Skills `SKILL.md` format and its equivalents, from official
repositories, community collections, and the skills distributed with coding agents. It covers documents (PDF, DOCX,
spreadsheets, CSV, HTML, Markdown, presentations), long-document reading, search and retrieval, research and
evidence, and cross-document synthesis.

The survey is research only: nothing was installed, downloaded, adopted or evaluated, and production YADA and the
investigator laboratory are unchanged.

## Contents

| File | What it is |
|---|---|
| `REPORT.md` | The synthesised report: skills, sources, licences, overlaps and recommended reading sets. The text is preserved as written. Only absolute local paths were shortened to `~/`. |
| `notes/official_and_bundled_skills.md` | Anthropic's `pdf`, `docx`, `xlsx` and `pptx`; OpenAI's public and Codex-bundled skills, including the user-saved Codex "Spreadsheets" copy; other vendors; the Agent Skills specification |
| `notes/community_collections.md` | Curated lists, registries and large collections; forks of the official skills; quality concerns |
| `notes/research_retrieval_synthesis_skills.md` | Research, evidence, citation, retrieval, long-document, synthesis and audit-method skills |
| `notes/data_html_markdown_presentation_skills.md` | CSV, spreadsheet and structured-data analysis; HTML and Markdown; presentation reading |

**Sources and licences:**
- Every skill entry in the notes gives its repository, source URL, file path, token estimate and licence, as read
  from the skill files on 2026-12-21.
- Proprietary and unlicensed sources are marked as reference reading only.
- Quotations are kept short.

**Method:**
- Four researchers read the skill files directly, through web pages, `raw.githubusercontent.com` and read-only
  `gh api` calls, and a writer synthesised `REPORT.md` from their notes.
- No repository was cloned.
- GitHub code search was rate-limited, so community coverage is a sample, not a census.

**The reference example:** the Codex "Spreadsheets" skill. A copy saved by the user during the exploratory Codex
investigation was read in place, at `~/playground/spreadsheet_skill_codex.md`. It is proprietary and is not
reproduced here.

## Clarifications from the reviewers (2026-12-21)

These qualify how `REPORT.md` should be read. They do not change its findings.

1. **The objective was a survey.** It was to find existing skills and understand the capabilities they offer, not
   primarily to identify gaps against the current laboratory environment or to address the failures observed in the
   payments-register experiments. The report's framing around the local investigator, and its mapping to those
   failures (F1–F3), is one lens on the survey, not its purpose.
2. **The laboratory's dependencies are not permanent constraints.** The environment may be extended where an existing
   skill needs useful libraries or utilities. So statements of the form "nothing works in the container as written"
   describe today's environment, not a reason to set a skill aside.
3. **It is not established that procedure, rather than capability, is the primary bottleneck** for textual
   investigations. The report's conclusion ("capability was never the bottleneck; procedure was") is an
   interpretation drawn from a single register experiment. It is not a finding of this survey, and it is not
   adopted.

**Next step (reviewers):** review the existing skills and the Agent Skills specification before deciding how to
introduce skills into the experimental environment. No combined investigator skill is to be created yet.

## Reading the report: observations, interpretations and recommendations

**Observations** (what the skill files and repositories show, as of 2026-12-21):
- **The official families are mostly about creation.** They are Anthropic's `pdf`, `docx`, `xlsx` and `pptx`
  (Apache-2.0 since 2026-11-06, commit 2c5958e) and Codex's bundled `pdf`, `documents`, `spreadsheets` and
  `presentations` (proprietary, "All rights reserved"). Their reading content is a smaller layer of recipes and
  format facts.
- **Each skill's dependencies are recorded.** Examples are pypdf, pdfplumber, Poppler, pandas, openpyxl, markitdown,
  python-pptx, pandoc, LibreOffice, `@oai/artifact-tool`, and harness features such as subagents, MCP connectors and
  multimodal page viewing.
- **Method skills exist independently of any file format.** Data profiling and validation (Anthropic
  knowledge-work-plugins `explore-data` and `validate-data`; K-Dense `exploratory-data-analysis`), evidence and
  verification (`fact-check`, `verification-before-completion`, `fact-check-loop`, `deepread`), large-corpus method
  (`rlm`), hypothesis generation (`research-methodology`), and audit checklists (lm93129 `claude-for-audit`).
- **The community ecosystem is large and heavily duplicated.**
  - Many "document" skills are copies of the official ones, some still marked "Proprietary".
  - Several popular collections and skills have no licence.
  - Quality concerns are noted: auto-generated or auto-graded skills, invented examples, overfitted rules.
- **Coverage is uneven.**
  - CSV and tabular analysis is well represented.
  - PDF reading depends on third-party libraries.
  - Few skills address navigating within long documents, or reading presentations rather than creating them.
- **The Agent Skills specification** sets out a catalogue (about 100 tokens per skill), a body recommended under 5k
  tokens, and references loaded on demand. The Codex Spreadsheets skill is about 16k tokens plus required resources.

**Interpretations** (the report's judgements; open to review):
- That what is worth borrowing is "method, not machinery". This was written against the current container. Under
  clarification 2 it is not a constraint.
- The mapping of skills to the failures F1–F3, and the judgement of which failures are best or least covered.
- That widely copied skills teaching naive `awk -F,` CSV splitting may have shaped models' habits. This is plausible
  and not tested.
- That procedure, not capability, is the bottleneck. Under clarification 3 this is not established.

**Recommendations** (the report's proposals; not decided):
- **Examine the skills in four reading sets:** running checks correctly; considering the right checks; reporting
  accurately; formats and navigation.
- **Use them as source material for a short purpose-written skill.** This is deferred: no combined skill is to be
  created yet.
- **Treat answer verification as a second model call in the harness.** That is a harness design question, not yet
  considered.

**Licence guidance** (from the report, unchanged):
- Apache-2.0 and MIT sources may be adapted with attribution; MIT-0 needs no attribution.
- LGPL-3.0 is copyleft.
- Sources with no licence, and proprietary sources (including the Codex bundled skills), are reference reading
  only.

## Correction (2026-12-22)

`REPORT.md` and `notes/community_collections.md` describe alirezarezvani's `deepread` as derived from xiehuan123's
`dsh-deepread`, with the direction inferred from dates and textual similarity rather than stated attribution. A
follow-up found that the original author submitted it there (PR #965), and that the repository's `plugin.json` names
the author. The original text above is preserved; the correction and its evidence are in
`deepread-rlm/FINDINGS.md`.
