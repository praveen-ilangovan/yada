# Tool review 12: read_coverage and content coverage

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003.

`reading_coverage` is renamed `read_coverage`. Reading coverage (read, glimpsed, unread) and retrieval coverage (FEUs
returned) are replaced by one measure: content coverage. `read_coverage` belongs to the investigation, with the notes.

## Content coverage

**Unit:** a content block, of every type: body, table, image, chart, code, furniture, contents. Section headings are
not counted.

| State | Definition |
|---|---|
| **Covered** | Its complete content has been presented. |
| **Partially covered** | Some of its content has been presented. |
| **Uncovered** | None of its content has been presented. |
| **Unavailable** | Reported apart: YADA cannot retrieve content of its type from its document's format (its parser does not declare the type retrievable, such as an image in Markdown or PDF), so it can never be presented. |

**A conservative approximation.** No character ranges are kept. Each tool records each block it presents as complete
or partial, and when it cannot tell that the complete content was presented, as partial. A block's extent only rises:
once complete, it stays so.

| Tool | Complete | Partial |
|---|---|---|
| `read_document`, `read_section`, `read_page` (either mode) | a block shown whole, or its last part (a read starts at a block's beginning and goes on in order) | a block whose parts are still to come |
| `search_collection`, `list_feus` | the blocks of an FEU made of whole blocks | every block of an FEU that splits a block |
| `navigate_document`, `list_blocks` | a block whose whole text fits the preview | a block whose preview is cut |
| `read_event`, showing a tool result again | as the result's call recorded them, when it shows all of the result | its blocks, when it shows part of it |
| a curated history, showing results again | as their calls recorded them, when not condensed | their blocks, when condensed |

(Until 2026-11-29; since ADR 0004 every result is shown whole.) A tool result too large for its share of the
context is shown in part (`results.fit`). Its blocks then count only as
far as the model was shown them: each item of the result, from its key (`[S#]`, at the start of a line) to the next
item, counts as its tool recorded it if shown whole, partially if cut, and not at all if past the cut. A block no item
names is not counted.

Content shown again counts toward the turn in which it is shown again (the session's is unchanged). A curated
history's is derived from the events it was drawn from, so it replays the same way.

Coverage does not depend on which tool presented the content.

**Periods:** coverage is kept for the session and for the current turn. Each turn's coverage starts empty.

**No content is read to measure it.** A document's totals come from its stored block counts by type, in one query for
every document asked about, and from the types of the blocks presented. A document's or section's breakdown, for
`read_coverage`, comes from its stored block tree.

**Recording:** the investigation memory records, with each tool call's result in the log, the blocks whose extent rose
in the session or the turn. Logs written before this change hold "examined" entries: a block read replays as
complete, a block glimpsed as partial.

## Decisions

- **One measure:** content coverage replaces reading coverage and retrieval coverage.
- **Unavailable** blocks, those whose type has no retrievable content in their format, are reported apart and never
  count as covered.
- **No character ranges:** a block is recorded as presented completely or partially, conservatively.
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

**Description:** Reports how much of the collection, a document or a section has been presented to you, in content
blocks (every block but section headings): covered (its complete content), partially covered, uncovered (none of it)
or unavailable (its type has no content that can be presented), whichever tool presented it, in this turn or this
session.

**Usage:** to see what has not been presented to you yet, and where it is.

**Parameters:**

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `scope` | string | no | the whole collection | a `D#` or `H#` key shown in this session | A document, or a section with its subsections. |
| `show` | string | no | `sections` | `sections` or `uncovered`; with a scope (ignored without one) | Its sections one level down, or its stretches of blocks not covered. |
| `period` | string | no | `turn` | `turn` or `session` | What was presented this turn, or this session. |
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
read_coverage, this session: 1 document(s) in all; part 1: 1 returned (1-1); no more
[D1] paper.pdf: 4 content block(s): 0 covered, 0 partially covered, 3 uncovered, 1 unavailable
```

Errors keep the common form `error: <what was wrong>`. For example:

```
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
[Content coverage for this turn, kept by YADA (not part of any tool result): how many of each document's content blocks have been presented to you completely (covered), in part (partially covered) or not at all (uncovered) this turn, whichever tool presented them; unavailable: their type has no content that can be presented]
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
