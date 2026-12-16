# Tool review 1: search_collection

**Status:** agreed and implemented in harness-dev (2026-11-28). The conventions are in ADR 0003.

**Amended 2026-12-16** (Workstream A, `docs/investigator-interface-plan.md`): Each FEU's line now carries its content type (Text, Table, Image or Code) after its pages, e.g. `· p.9 · Table · score 0.72`, and the description says an FEU is a unit of discovery, read with `read_document` or `read_section`.

`search_passages` (semantic) and `search_text` (lexical) are merged into one tool, `search_collection`.

## Decisions

- The two searches are merged into `search_collection`.
- `method` is required and has no default.
- **Scope:** `document` and `section` are replaced by one optional `scope`, which takes a `D#` or an `H#` key. Without
  `scope`, the whole collection is searched.
- **Pagination:** both methods are paged, with `limit` and `part`, at any offset. The default and maximum `limit` are
  Settings (`agent_search_results`, `agent_search_results_max`); a `limit` above the maximum is clamped to it (ADR
  0003).
- **Lexical options:** `mode` is renamed `match`. `match`, `stem`, `fuzzy` and `order` apply to `lexical` only; a
  semantic search ignores them (since 2026-11-28, ADR 0003: irrelevant optional parameters are ignored, not refused).
- **Behaviour:**
  - Ranking and ordering are unchanged.
  - Part 2 of a semantic search gives the next-ranked FEUs.
- **Terminology:**
  - No "passage": FEU.
  - `S#` keys are unchanged.
  - Investigation state is described in terms of the "turn".
- **Usage and Returns** are distinct in the definition, and are combined into the description for providers.
- **Zero-result responses** state facts only, with no instructions or suggestions.
- **Nothing searchable:** a search over a scope with no embedded FEUs returns an informative response; it does not end the investigation (correction).
- **The response structure is the same for both methods (correction):**
  - the total available, meaning the size of the paged result set: the ranked candidates for `semantic`, the matches
    for `lexical`;
  - the number returned;
  - the number of FEUs new to this turn;
  - the current part;
  - whether more follow.

## Definition

**Name:** `search_collection`

**Description:** Searches the collection, or one document or section, for the FEUs that match a query, by meaning or by
the words they contain.

**Usage:**
- `semantic`: when you know what you are looking for but not its wording, such as a scene, an idea or an argument.
- `lexical`: for exact words, such as names, terms, quotations and references. Also to find every FEU that contains
  them.

**Parameters:**

| Name | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `query` | string | yes | — | not empty | What to find. |
| `method` | string | yes | — | `semantic` or `lexical` | Search by meaning, or by the words as written. |
| `scope` | string | no | the whole collection | a `D#` or `H#` key shown in this session | A document, or a section with its subsections, to search instead. |
| `limit` | integer | no | 5 | ≥ 1; above 20 is taken as 20 | FEUs per part. |
| `part` | integer | no | 1 | ≥ 1 | Which part of the results. |
| `match` | string | no | `all` | `lexical` only: `all`, `any` or `phrase` | FEUs with all the words, any of them, or the exact phrase. |
| `stem` | boolean | no | false | `lexical` only | Also match grammatical variants: connect, connected, connection. |
| `fuzzy` | boolean | no | false | `lexical` only | Also match spelling variants and typos. |
| `order` | string | no | `relevance` | `lexical` only: `relevance` or `document` | Best match first, or reading order. |

A `lexical`-only parameter given with `method: semantic` is ignored (it was an error until 2026-11-28).

**Returns:** the same structure for both methods.
- **A header**, giving:
  - the query and how it was searched;
  - the scope;
  - **the total available:** the size of the result set the parts are taken from. For `semantic`, that is the ranked
    candidates: every embedded FEU in scope. For `lexical`, it is the matching FEUs. It is not a count of relevant
    FEUs;
  - **the part**, how many it **returns** and their positions;
  - how many of them **no earlier search or listing in this turn returned**;
  - **whether more follow**.
- **The terms matched**, for `lexical` with `stem` or `fuzzy`.
- **Each FEU:** its key `[S#]`, document `[D#]`, section path `[H#]…`, pages, score (and, for `lexical`, how often the
  words occur) and full text.
- **The call for the next part**, when more follow.
- **Unsearched documents:** any document that could not be searched is named.

**Examples:**

```
search_collection "lofty sky" (lexical, match all, stem, relevance) in [D1] tolstoy-war-and-peace-maude.pdf: 12 FEU(s) in all; part 1: 5 returned (1-5), 2 not returned before in this turn; more follow
(matching terms: lofty: lofty, loftier; sky: sky, skies)

[S9] [D1] tolstoy-war-and-peace-maude.pdf > [H11] Chapter XIX · p.483 · score 9.10 · 3 occurrence(s)
<the FEU's text>
…
(more: search_collection with the same arguments and part 2)
```

```
search_collection "Prince Andrew looking at the sky" (semantic) in [D1] tolstoy-war-and-peace-maude.pdf: 2217 FEU(s) in all; part 1: 5 returned (1-5), 3 not returned before in this turn; more follow
```

A zero-result response states the facts only:

```
search_collection "Austerlitz sky" (lexical, match all, relevance) in [D1] tolstoy-war-and-peace-maude.pdf: 0 FEU(s) in all (no FEU contains all of: austerlitz sky); part 1: 0 returned, 0 not returned before in this turn; no more
search_collection "bert" (lexical, match all, relevance): 3 FEU(s) in all; part 9: 0 returned, 0 not returned before in this turn; no more
search_collection "x" (semantic) in [D3] paper.pdf: 0 FEU(s) in all; part 1: 0 returned, 0 not returned before in this turn; no more (1 document(s) not searched, not embedded: paper.pdf)
```

If nothing in scope can be searched (no embedded FEUs), the search returns that response. The investigation is not ended.

Errors keep the common form `error: <what was wrong>`. For example:

```
error: 'method' must be one of semantic, lexical
error: 'S1' is not a D# or H# key shown in this session
```

**As the provider receives it:** the description, then "Use it: …", then "Returns: …". The parameter descriptions go
in the schema.

## Previous definitions

### search_passages

> Search the collection's documents for the passages most relevant to a query (semantic search), optionally within one
> document [D#] or one section [H#] (with its subsections). Returns passages [S#] with their document [D#], section
> path [H#] and pages.

Its parameters were `query` (required), `limit` (1–20, default 5), `document` (D#) and `section` (H#). It had no
paging.

### search_text

> Find the passages [S#] that contain given words, exactly as written (lexical search): all the words (mode words), any
> of them (any), or the exact phrase (phrase). Unlike search_passages, which ranks passages by meaning and shows only the
> closest few, this finds every passage with the words and says how many there are, in parts: use it for names, terms,
> quotations, citations and references ("Federalist No. 78"), and to find every mention of something. stem also matches
> grammatical variants (connect, connected, connection); fuzzy also matches spelling variants and typos. Results look
> like search_passages': passage, document [D#], section path [H#], pages, and how often the words occur in it.

Its parameters were:
- `query` (required);
- `mode` (`words`, `any` or `phrase`; default `words`);
- `stem` and `fuzzy`;
- `document` and `section`;
- `order` (`relevance` or `document`);
- `limit` (1–20, default 5);
- `part`.
