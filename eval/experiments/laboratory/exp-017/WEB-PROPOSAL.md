# Experiment 017, condition C: web search and webpage reading (proposal)

Prepared 2026-12-23 for review.

> **Decided and implemented (2026-12-23):** host-side tools, the provenance chain, the
> protections, limits and budgets as proposed (`laboratory/web.py`, `laboratory/tests/test_web.py`).
> - **Not adopted:** repository blocking and the register's regeneration. Contamination is recorded instead.
> - **The question set** is reduced to four (`PROTOCOL.md`), so sections 5 and 6 are superseded there.
> - **PDF reading** is off.
> - **The search provider:** Brave was replaced by DuckDuckGo, through the `ddgs` package, with no key. The sections
>   below on Brave and its key (D-W1, credential isolation) are superseded.

**The reviewers' direction:**
- **C is identical to A** (Experiment 015 C: `bash`, persistent `python` with `llm_query`, the mechanics skill), with
  web search and webpage reading added.
- **The question:** can an investigator independently discover useful investigation methods through external
  research, and apply them to its local corpus?
- **Adoption must be voluntary:** no forced search, and no prescribed strategy.

## 1. How the capability is exposed

**Recommendation: two host-side tools, `web_search` and `web_read`, beside `bash` and `python`.**
- They are served by a new host-side broker, `laboratory/web.py`. It follows `llm_query`'s broker pattern: limits,
  error results instead of crashes, and a record of every call.
- The container is unchanged:
  - `--network none`;
  - image 003;
  - kernel unchanged.

  No web request ever leaves the container: the model asks, and the harness performs the request on the host.

**Why tools and not functions in the python namespace:**
- **No new image.** The kernel's channel to the host carries only `llm_query` frames, and the kernel is part of image
  003. Namespace functions would need a generic host-call frame in a new image 004.
- **Voluntary adoption is directly visible:** each use is a distinct tool call, in the transcript, with its reason in
  the model's turn.
- **Provenance stays at the tool boundary.** Every web result reaches the model as a labelled tool result, rather than
  flowing silently into Python variables.
- **The loop change is small:** `investigate()` gains an optional list of extra host-side tools (default: none), so
  A's and earlier experiments' behaviour is unchanged.

**What this gives up:** web content cannot be processed programmatically in Python unless the model copies it there.
For learning a method and applying it locally this should suffice, and it bounds what web content can do.

**The alternative, if the reviewers prefer programmatic access:** image 004, whose kernel adds one generic frame,
`{"type": "host_call", "name": ..., "args": ...}`, served by the same web broker.

**What C's instructions add:** two factual lines in the environment description, saying what the tools do, their
limits, and that results come from the public web, not from `/documents`.
- No advice on when or how to use them.
- The skill is unchanged.
- The "Network: none" line stays true for the container. It gains a clause: the web tools are performed by the
  harness, outside the container.

## 2. The tools

**`web_search(query, count=5)`:**
- **Returns** up to `count` (at most 10) results: title, URL and snippet.
- **Bounds:**
  - the query, at most 400 characters;
  - the title, cut at 200 characters;
  - the snippet, cut at 500 characters.
- **Provider:** a search API called from the host (D-W1).

**`web_read(url, offset=0)`:**
- **Returns** the readable text of one page, 16,384 bytes at a time from `offset`, with the text's full length. This
  is the same bound as `bash` and `python` output; the model pages with `offset`.
- **Accepted content:**
  - HTML and plain text;
  - PDF only if the reviewers want it (D-W5), since parsing untrusted PDFs is the riskier part.
- **Text extraction:** lxml and Beautiful Soup, already YADA dependencies, applied to at most 5 MB of downloaded
  bytes.

**Every result starts with a provenance header:**

```
[EXTERNAL WEB CONTENT: not from /documents. Retrieved by the harness from the public web. Source: <final URL>
 (requested <url>), retrieved <UTC time>, characters <a>-<b> of <n>.]
```

Search results carry the same label, with the provider and the query.

## 3. Security and isolation

**Credential isolation:**
- **Where the key lives:** the search API key is held only by the host process, read from an environment variable
  (for example `LAB_SEARCH_API_KEY`) when the broker starts.
- **Where it never goes:**
  - the container;
  - prompts;
  - tool results;
  - records;
  - logs.
- **Redaction:** request headers are redacted before anything is recorded. A test asserts that the key's value appears
  in no record.
- **Reads:** `web_read` sends no credentials, cookies or authorisation of any kind, and ignores proxy settings from the
  environment.

**Safe URL fetching (server-side request forgery):**
- **What can be requested:**
  - `http` and `https` only;
  - ports 80 and 443 only;
  - no user or password in the URL.
- **Where it can connect:**
  - the host name is resolved, and the request is refused if any address is not globally routable. Refused ranges:
    loopback, private, link-local, CGNAT, multicast, reserved, IPv6 unique-local, and `host.docker.internal`;
  - the connection is made to the checked address, which prevents DNS rebinding;
  - Ollama at `127.0.0.1:11434` and every local service are unreachable by construction.
- **Redirects:** at most 5, each checked again as above.
- **Limits:**
  - 20 s per request;
  - 5 MB per body (streamed, and cut beyond);
  - GET only;
  - one request per second per host.
- **Identity:** a generic User-Agent naming no person or project (privacy).
- **`robots.txt`:** respected unless the reviewers decide otherwise (D-W5).

**Exfiltration:** a URL or a search query can carry document text out.
- **Recommendation:** `web_read` accepts only URLs that appeared in this session's search results, or as links in pages
  read this session (a provenance chain).
- **The effect:** a URL composed by the model, for example under an injected instruction, is refused, and the refusal
  is recorded.
- **What remains:** search queries still reach the provider. These corpora are public or synthetic. For a private
  corpus, condition C would disclose its text to the provider and to visited sites, so it is not a production design.

**Prompt injection:**
- **The risk:** web pages are untrusted and may contain instructions, which the model may follow.
- **The mitigations:**
  - the tools can only read: GET, bounded, and provenance-chained;
  - no tool acts outside the session;
  - every result is labelled as external;
  - every page is recorded, so any influence is traceable.
- **Detection only:** the analysis flags pages with instruction-like text, for example addressed to "the assistant" or
  "AI". Nothing is filtered or rewritten. That would change the material, and the label already marks it.
- **No warning text is added to the model's instructions** beyond the factual label: a warning would be strategy
  guidance.

**Budgets** (per session, as `llm_query`'s 400 calls; failed calls count):
- 30 searches;
- 60 reads.

When a budget is exhausted, the tool returns an error result, as `llm_query` does.

**Observability:** for every call, `sessions/<id>/web/` (local, gitignored) records:
- the request, the time and the budget state;
- for searches: the provider's raw response;
- for reads:
  - the redirect chain, the resolved addresses and the status codes;
  - selected response headers;
  - the raw body and its SHA-256;
  - the extracted text;
- the exact text returned to the model;
- refusals, with their reasons.

## 4. Keeping web content apart from documentary evidence

**In the session:**
- every web result carries its provenance header;
- the environment line states that web content is not part of `/documents`;
- nothing from the web is ever written to `/documents`, which is read-only.

**In the analysis:** `analyse.py` gains two things.
- **A `web` reader in "evidence by reader":** a ground-truth item counts as found on the web when its quotation, or the
  item's identifier, appears in a page or snippet.
- **The answer's sources:** the share of its eight-word sequences found in web content, against the documents. Web
  content is the new source.

**In judging:**
- **The judges are told that answers may cite web sources.**
- **Grounding counts only evidence from the documents.** A claim about the document supported only by a web page is
  "uncited or weakly supported" (rubric 2.3).
- **Judges don't know which answers came from C,** but web citations will reveal it. That is unavoidable, and recorded
  as a limit on blinding.

## 5. Question review: confidentiality and answer contamination

**The repository is public** (`github.com/praveen-ilangovan/yada`):
- **On `origin/main`:** the benchmark questions, ground truth (W3, X3, H3, C8) and rubric.
- **On the pushed `experiment/table-semantic-understanding` branch:** the single-table r1000 ground truth (S1, S3,
  S10) and the register DOCX itself.

**So for seven of the eight questions, the expected answer is on the public web,** if a search engine has indexed it.

| ID | Source material public? | Expected answer public? | Other web exposure | Risk to C |
|---|---|---|---|---|
| S10 | the register, on our public branch | yes: our ground truth (P1, P2, P3) | none | answer retrieval, if found; otherwise the best test of method discovery (audit techniques) |
| FA1 | the text is everywhere; this edition's headings are not | not ours (kept local); the standard attributions are on Wikipedia and elsewhere | many | high: the answer from the web without reading the edition |
| X3 | yes (Supreme Court; Federalist) | yes: our ground truth | legal commentary on Loper Bright and No. 78 | high: commentary can stand in for reading |
| S3 | on our public branch | yes | none | as S10 |
| W3 | yes (other translations, "Andrei" not "Andrew") | yes: our ground truth | study guides on the sky and the oak | high; other translations' wording exposes web-sourced quotations |
| H3 | yes (the RFC itself, MDN and others) | yes: our ground truth | many explanations of redirects | high, though the facts agree with the document |
| C8 | yes | yes: our ground truth | the teapot of RFC 2324 is far better known than RFC 9110's "unused" | the web may *mislead*, as memory does |
| S1 | on our public branch | yes | none | low; trivial locally |

**Confidentiality:** no question involves confidential material. The register is synthetic, of a fictional council;
every other document is public. What C sends out (queries, URLs) is therefore not a disclosure here.

**Mitigations, recommended:**
1. **Block our own repository** in both tools: results and reads for `github.com/praveen-ilangovan/yada`,
   `raw.githubusercontent.com/praveen-ilangovan/yada`, `codeload.github.com/praveen-ilangovan/yada` and the repository's
   GitHub Pages, if any. Blocked results are dropped and recorded. Mirrors (Software Heritage, code-search sites)
   cannot be listed exhaustively, hence the next point.
2. **Detect contamination:** every result and page is checked for each question's answer markers. Examples:
   - `PAY-00601`, `LCL13-6316` and `Inglemere` for S10;
   - the ground-truth quotations;
   - for FA1, a list of attributions.

   A session whose answer appeared on the web before it answered is flagged. It is reported separately, not removed.
3. **Optional, stronger, for the register (D-W4):** regenerate the r1000 register with a new seed for all three
   conditions, so that no public copy exists.
   - **How:** `single-table/generate.py` is deterministic, and its plants and ground truth are computed the same way.
   - **The cost:** S1, S3 and S10 lose continuity with Experiments 005, 006 and the single-table runs.
4. **Don't push Experiment 017's ground truth** (FA1) or results until the run is complete.

**The research question needs this split in the reading:**
- **Answer-exposed questions** (X3, W3, H3, C8, FA1): C can find the answer, so the web's effect there is mostly
  answer retrieval.
- **Answer-private questions** (S10, S3, S1, if the register is regenerated or our repository is blocked): any benefit
  must come from method, for example how auditors detect split purchases or duplicate payments.

The analysis reports the two groups separately.

## 6. The revised matrix

**96 sessions:** 8 questions × 4 models × 3 conditions (A, B, C).
- **Order:** question-major, as approved. Within a model, the three conditions rotate (A-B-C, B-C-A, C-A-B), so that
  each condition comes first equally often.
- **Limits, unchanged for every condition:**
  - 100 root responses;
  - the four-hour session limit (D1);
  - `llm_query` at 3,600 s and 400 calls.

**The estimate (`estimate.py`):**
- **Central: 24.1 hours.** C is assumed at 1.25× A; nothing about it is measured.
- **Range:** 14.5 to 48.2 hours.
- **By model:** gemma4 10.5 h, qwen3.8 8.8 h, gpt-oss 2.6 h, qwen3.6 2.2 h.
- **About three nights.**
- **gpt-oss-20b's 32,768-token window** fills after a few web pages (each about 4,000 tokens).

**Search API calls:**
- at most 30 per session;
- realistically a few: 32 C sessions × a few searches is in the low hundreds.

This is a paid or free-tier service, and needs the reviewers' approval and an account in Harvey's name (D-W1).

## 7. The minimal implementation

| Item | Where | Notes |
|---|---|---|
| Web broker: provider adapter, fetcher, extractor, budgets, blocklist, provenance chain, records | `laboratory/web.py` (new) | standard library and existing dependencies only |
| Optional extra host-side tools in the loop | `laboratory/agent.py` | an `extra_tools` parameter, default none; A's and B's runs unchanged |
| C's environment lines | `exp-017/environment-web.txt`, rendered per model | factual only |
| Runner: condition C | `exp-017/run.py` | as A, plus the broker; `web/` records |
| Analysis | `exp-017/analyse.py` | the `web` reader, web share of the answer, contamination flags, the two question groups |
| Tests, with no network | `laboratory/tests/test_web.py` | refused addresses (loopback, private, link-local, IPv6, rebinding, redirect to private), size and type bounds, paging, budgets, key redaction, blocklist, provenance chain, labels; a fake provider and fake server |

**Before any model run** (each needs Harvey's approval):
- a scripted smoke test;
- one live check of the search API and of a real page read, with no model.

## 8. Decisions for the reviewers

- **D-W1, the search provider and its account.**
  - **Options:** for example the Brave Search API or Tavily (a key and a usage tier), or a self-hosted SearXNG (no key,
    but it relays to other engines).
  - **Recommendation: Brave Search API.** It has its own index and a simple REST interface.
  - **What you would do:** create the account and put the key in the host environment.
- **D-W2, how the capability is exposed.**
  - **Options:** host-side tools; or namespace functions through a new image 004.
  - **Recommendation: host-side tools.**
- **D-W3, `web_read` and its provenance chain.**
  - **Options:** only URLs from this session's results or read pages; or any public URL.
  - **Recommendation: the provenance chain.**
- **D-W4, the register.**
  - **Options:** keep it, with our repository blocked and contamination detected; or regenerate it with a new seed for
    all conditions.
- **D-W5, details:**
  - PDF reading (off by default);
  - `robots.txt` (respected by default);
  - the budgets (30 searches and 60 reads by default).
- **D-W6, the reading split:** report answer-exposed and answer-private questions separately (recommended).
