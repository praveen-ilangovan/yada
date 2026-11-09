# YADA — Agent Guidelines

This file is the single source of truth for project-wide instructions to coding agents working on YADA (Yet Another Document Analyser). Agent-specific entry points (`AGENTS.md`, `CLAUDE.md`) only point here; add new guidance to this file, not to them.

Current scope: documentation workflow, testing and evaluation conventions. Coding conventions and architectural principles will be added as the project evolves.

---

## 1. Documentation structure

```text
docs/
├── decisions/   # Architecture Decision Records (ADRs)
└── journal/     # Chronological engineering journal
```

## 2. Architecture Decision Records (`docs/decisions/`)

Use ADRs to record significant architectural decisions.

### Naming

- Numbered sequentially, four digits, with a short descriptive kebab-case title:
  `0001-short-decision-title.md`
- Never reuse or renumber an existing ADR.

### Required sections

```markdown
# NNNN. Decision title

**Status:** Proposed | Accepted | Superseded

## Context
The problem or constraint motivating the decision.

## Decision
What we chose.

## Alternatives considered
Other reasonable approaches.

## Rationale
Why we made this choice.

## Consequences
Benefits, limitations and trade-offs.
```

### Superseding

- Never delete or rewrite a superseded ADR. Keep the original content intact.
- Set its status to `Superseded` and link to the replacement, e.g.
  `**Status:** Superseded by [0007](0007-new-title.md)`.
- The replacement ADR should link back to the ADR it supersedes.

## 3. Development journal (`docs/journal/`)

A chronological engineering journal, one file per day: `YYYY-MM-DD.md`.

### What belongs in it

- Important engineering discussions and discoveries
- Experiments and their outcomes
- Unexpected technical challenges
- Failed approaches and lessons learned
- Significant implementation milestones
- Changes in our understanding of the problem
- Interesting trade-offs that might eventually make good engineering blog material

### Style

- Concise, factual and conversational.
- Clearly distinguish between:
  - **Decisions** we have made
  - **Hypotheses** we are investigating
  - **Experiments** we have completed
  - **Results** we have actually observed
- Never present assumptions or planned work as completed results.

## 4. Agent behaviour regarding documentation

1. Proactively identify developments worth documenting.
2. When appropriate, briefly suggest an ADR (new or updated) or a journal entry. Suggest an ADR whenever an architectural decision is made or an existing one is challenged.
3. Explain what should be captured and why.
4. **Wait for explicit approval before creating or modifying any ADR or journal entry.**
5. Don't interrupt every small implementation step with documentation suggestions.
6. Don't invent motivations, discussions, experiments or outcomes.
7. When asked to document something, use only the actual discussion and implementation evidence available.

The human may also explicitly request journal entries or ADRs at any time.

## 5. Testing

- Run `make check` (lockfile check plus the normal test suite) before completing any implementation task.
- Run `make fuzz` (the extended differential suite, a few minutes) whenever Markdown windowing logic or its reference-definition handling changes, including performance optimisations that could affect parsing behaviour.
- Scratchpad experiments are not regression coverage. Preserve every discovered parsing edge case as a repository test: a fixture, a regression test or a fuzz fragment.
- Mutation experiments must never modify production source in the active working tree. Run them against an isolated copy or Git worktree, give each experiment a timeout, clean up temporary processes and files, and afterwards verify that the working tree is unchanged. Preserve valuable findings as ordinary repository tests.

## 6. Evaluation

- Run `make eval-markdown` when a change affects Markdown section extraction, heading interpretation, provenance or canonical section output.
- Never regenerate or overwrite an evaluation baseline silently. Investigate every structural difference, and update the baseline (`--update-baseline`) only after the difference has been reviewed and accepted.
- Keep corpus files byte-identical to their recorded upstream revisions, and preserve useful real-world regression cases in the repository, with full provenance in the manifest.
