# Tool review 12: read_coverage and content coverage

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003.

`reading_coverage` is renamed `read_coverage`. Reading coverage (read, glimpsed, unread) and retrieval coverage (FEUs
returned) are replaced by one measure: content coverage. `read_coverage` belongs to the investigation, with the notes.

## Content coverage

**Unit:** a content block, of every type: body, table, image, chart, code, furniture, contents. Section headings are
not counted.

**Measure:** the characters of the block's content as a `text` read shows it. Every tool that shows content adds the
character ranges it showed. A block keeps the union of its ranges.

| State | Definition |
|---|---|
| **Covered** | The ranges span all of the block's content. |
| **Partially covered** | Some of its content was shown, not all. |
| **Uncovered** | None of its content was shown. |
| **Unavailable** | It has no content that can be shown: YADA cannot retrieve it, it is empty, or it cannot be made readable. It is never covered. |

**What each tool adds:**

| Tool | Ranges |
|---|---|
| `read_document`, `read_section`, `read_page`, `text` mode | the characters of each block shown; for a split block, those of each part |
| the same, `source` mode | the whole block once its last part is shown, and an unspecified part before (source characters are not the text's) |
| `search_collection`, `list_feus` | each FEU's spans: whole blocks, or a split block's range |
| `navigate_document`, `list_blocks` | the preview: the whole text when it fits, otherwise its first `agent_preview_chars` − 1 characters |

Coverage does not depend on which tool showed the content. A block can be covered by a search hit, or by an FEU and
a read of the rest together.

**Periods:** coverage is kept for the session and for the current turn. Each turn's coverage starts empty.

**Recording:** the investigation memory records the spans of each tool call that show something new to the session or
the turn, with the call's result in the log. Logs written before this change hold "examined" entries. A read block
replays as covered, and a glimpsed block as partially covered.

## Decisions

- **One measure:** content coverage replaces reading coverage and retrieval coverage.
- **Unavailable** blocks are reported apart and never count as covered.
- **Turn and session:** both are kept. The automatic summary shows the turn; `read_coverage` shows either, with the
  turn by default.
- **New FEUs:** `search_collection` and `list_feus` still say how many of the FEUs they return were not returned before
  in the turn. That count is kept separately (`TurnRetrieval`) and no longer feeds any coverage.
- **`scope`** replaces `document` and `section`, and is optional (the whole collection).
- **`show`** chooses one list per call: `sections` (the default) or `uncovered`. Both lists page.
- **Limits:** `agent_coverage_listed` (120) and `agent_coverage_listed_max` (240), for whichever list is shown.
  `agent_outline_sections` and the hardcoded `MAX_STRETCHES` (10) are removed.
- **Responses:** the list tools' header; a part past the end gives zero results; no "(end of the list)" and no
  suggestions. Stretches give their first and last keys, without "read on from".
- **Collapsed rows:** consecutive sections with nothing covered or partially covered stay one row.

## Definition

**Name:** `read_coverage`

**Description:** Reports how much of the collection, a document or a section has reached you, in content blocks
(every block but section headings): covered (all its content shown), partially covered, uncovered (none shown) or
unavailable (no content that can be shown), whichever tool showed it, in this turn or this session.

**Usage:** to see what has not reached you yet, and where it is.

**Parameters:**

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `scope` | string | no | the whole collection | a `D#` or `H#` key shown in this session | A document, or a section with its subsections. |
| `show` | string | no | `sections` | `sections` or `uncovered`; with a scope only | Its sections one level down, or its stretches of blocks not covered. |
| `period` | string | no | `turn` | `turn` or `session` | What reached the model this turn, or this session. |
| `limit` | integer | no | 120 | ≥ 1; above the maximum (240) is taken as the maximum | Rows per part. |
| `part` | integer | no | 1 | ≥ 1 | Which part of the list. |

**Returns:**
- **A header:** the scope, what is listed and the period; how many there are in all; the part, how many it returns and
  their positions; whether more follow.
- **With a scope, its totals:** content blocks covered, partially covered and uncovered, and unavailable when there are
  any.
- **The rows:**
  - with no scope, each document with its totals;
  - with `sections`, each section one level down, with its position in the document's outline, key `[H#]`, heading,
    pages and totals; consecutive sections with nothing covered or partially covered in one row;
  - with `uncovered`, each stretch of consecutive content blocks, in reading order, partially covered or uncovered,
    with its first and last keys `[S#]`, pages and totals. Unavailable blocks and section headings neither belong to
    a stretch nor end one.
- **The call for the next part,** when more follow.

**Examples:**

```
read_coverage, this turn: 2 document(s) in all; part 1: 2 returned (1-2); no more
[D1] bert.md: 5 content block(s): 2 covered, 0 partially covered, 3 uncovered
[D2] privacy.md: 1 content block(s): 0 covered, 0 partially covered, 1 uncovered
```

```
read_coverage [H1] BERT, sections, this turn: 2 section(s) in all; part 1: 2 returned (1-2); no more
(in all: 5 content block(s): 2 covered, 0 partially covered, 3 uncovered)
2. [H2] Results: 3 content block(s): 2 covered, 0 partially covered, 1 uncovered
4. [H4] Limits: 1 content block(s): 0 covered, 0 partially covered, 1 uncovered
```

```
read_coverage [H1] BERT, sections, this turn: 2 section(s) in all; part 1: 2 returned (1-2); no more
(in all: 5 content block(s): 0 covered, 0 partially covered, 5 uncovered)
2-4. 2 sections, from [H2] Results to [H4] Limits: 4 content block(s): 0 covered, 0 partially covered, 4 uncovered
```

```
read_coverage [D1] bert.md, uncovered, this turn: 2 stretch(es) in all; part 1: 2 returned (1-2); no more
(in all: 5 content block(s): 2 covered, 0 partially covered, 3 uncovered)
[S3] to [S4]: 2 content block(s): 0 covered, 0 partially covered, 2 uncovered
[S5]: 1 content block(s): 0 covered, 0 partially covered, 1 uncovered
```

```
read_coverage [D3] paper.pdf, uncovered, this session: 0 stretch(es) in all; part 1: 0 returned; no more
(in all: 4 content block(s): 0 covered, 0 partially covered, 0 uncovered, 4 unavailable)
```

Errors keep the common form `error: <what was wrong>`. For example:

```
error: 'show' applies to a D# or H# scope only
error: 'show' must be one of sections, uncovered
error: 'period' must be one of turn, session
error: 'S1' is not a D# or H# key shown in this session
```

**As the provider receives it:** the description, then "Use it: …", then "Returns: …". The parameter descriptions go
in the schema.

## The automatic coverage summary

The harness ends each call's context with the investigation state: the run's steps, then the turn's content coverage
once something has been shown this turn. It is never part of a tool result.

```
[Content coverage for this turn, kept by YADA (not part of any tool result): how many of each document's content blocks have reached you in full (covered), in part (partially covered) or not at all (uncovered) this turn, whichever tool showed them; unavailable: no content that can be shown]
[D1] bert.md: 5 content block(s): 0 covered, 1 partially covered, 4 uncovered
[D2] privacy.md: 1 content block(s): 1 covered, 0 partially covered, 0 uncovered
```

It replaces the retrieval coverage summary, which counted the FEUs returned this turn out of each document's FEUs.

## Other tools

- **Notes:** `read_note` gives each passage's session coverage: covered, partially covered, uncovered or unavailable.
  `create_note` and `update_note` list the passages not covered, as facts: `(note: S2 is partially covered)`. The
  suggestion to read them with `read_section` or `read_document` is gone.

## Previous definition

### reading_coverage

> Show what you have read in full, only glimpsed (search results, previews) and not read: for every document; or for
> one document [D#] or section [H#], section by section, with the unread stretches and a passage [S#] to read each
> from (with read_document).

Its parameters were `document`, `section` (with `document` only) and `part`.
- Read: shown whole by `read_section`, `read_document` or `read_page`.
- Glimpsed: a search hit, a listed FEU, a preview, or a block not yet read to its end.
- Unread: not read, glimpsed blocks included.

It was kept for the session only. The collection overview did not page, and ended with a suggestion. Section rows came
in parts of `agent_outline_sections` (120). On part 1 only, up to 10 unread stretches followed, each with "read on
from [S#]"; the rest could not be reached. It ended with `(more: …)` or `(end of the list)`, and said "passages" for
content blocks.

### Retrieval coverage

The investigation state counted, for each document, the FEUs the searches and listings returned this turn out of the
document's stored FEUs, or said "no stored FEUs (not searchable)". It ignored reading, and covered only section and
body blocks.
