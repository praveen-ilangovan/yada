# DeepRead and RLM: a closer look (2026-12-22)

A follow-up to the agent-skills survey (`../`). It looks at the two approaches the survey identified, **DeepRead**
and **Recursive Language Models (RLM)**, on their own merits, and proposes how each could be evaluated by itself in
the investigator laboratory.

Research and experimental design only: nothing was implemented, adapted, installed or run, and production YADA and
the laboratory are unchanged.

**Status (2026-12-22):**
- Skill evaluation is deferred until a document-access baseline exists, by decision of the reviewers.
- The research here remains relevant and is preserved.
- The evaluation design is not scheduled.
- The baseline is proposed as Experiment 010 (`eval/experiments/laboratory/exp-010/PROPOSAL.md`).

## Contents

| File | What it is |
|---|---|
| `FINDINGS.md` | The synthesised findings. For each approach: methodology, instructions, dependencies, evidence and transferability, with the original research, its implementation and later skill adaptations kept apart. Documented findings carry source references; interpretations are labelled. |
| `EVALUATION-DESIGN.md` | A proposed design to measure each skill's own contribution in the laboratory, with the minimum changes it would need and the decisions it leaves open. Not started. |
| `notes/rlm_original_research.md` | The RLM paper (arXiv:2512.24601, v1–v3), the authors' blog, both official implementations, the evidence and one independent replication |
| `notes/rlm_skill_adaptations.md` | Community RLM skills, plugins and MCP servers (brainqub3, vladcioaba and others): what each keeps or drops of the method, dependencies, and the authors' own evaluations |
| `notes/deepread.md` | DeepRead's origin, lineage, methodology, the three texts, dependencies and evidence; unrelated works with the same name, including arXiv 2602.05014 |
| `sources/` | Preserved source files (see below) |

## Preserved sources

**Copied verbatim** only where the licence is permissive (MIT or Apache-2.0).
- Each copied file carries a header with its source URL, commit SHA, retrieval date and licence.
- Each repository's `LICENSE` is kept alongside.
- `SOURCES.txt` files list SHA-256 hashes of the original bytes (JSON files have no comment syntax, so their
  provenance is only in `SOURCES.txt`).

**Not copied** where a repository has no licence: these are recorded by URL, commit and hash in
`sources/rlm-skills/_unlicensed_hashes.txt` (BowTiedSwan/rlm-skill, Tenobrus/claude-rlm).

**Not copied:** papers, which are recorded by arXiv ID and version.

| Folder | Contents |
|---|---|
| `sources/rlm-original/` | alexzhang13/rlm at `11bca9a` and alexzhang13/rlm-minimal at `973f8d4` (MIT): prompts, loop, parsing, the environments |
| `sources/rlm-skills/` | brainqub3/RLM, vladcioaba/rlm-skill, Lets7512/rlm-skill, Whamp/pi-rlm, OCWC22/rlm-mcp-server, XiaoConstantine/rlm-go, intertwine/dspy-agent-skills (MIT); wandb/senpai, NVlabs/Skill2Env (Apache-2.0) |
| `sources/deepread/` | xiehuan123/dsh-deepread at `9462f1e` (with the earlier `17b265a` text), alirezarezvani/claude-skills at `40b19f3` (with the PR #965 text as submitted), sickn33/agentic-awesome-skills at `c6b2f14` (all MIT) |

These are third-party files kept as evidence. They are not YADA code and are not run.

## Findings and interpretations

`FINDINGS.md` states documented findings with their sources, and puts interpretations in passages labelled
*Interpretation*. Its transferability section is interpretation throughout.

`EVALUATION-DESIGN.md` is a proposal, with its expectations stated in advance, not results.

## Correction to the survey of 2026-12-21

The survey said alirezarezvani's `deepread` was "derived from" xiehuan123's `dsh-deepread`, with the direction
"inferred from dates and textual similarity, not from an explicit attribution" (`../REPORT.md` line 54;
`../notes/community_collections.md` lines 233 and 257).

**The evidence now shows otherwise:**
- The original author submitted the English text there (PR #965, 2026-08-17).
- That repository's `plugin.json` names the author.
- The academic citations in that version were added afterwards by its maintainer.

See `FINDINGS.md`, "Correcting the 2026-12-21 survey".
