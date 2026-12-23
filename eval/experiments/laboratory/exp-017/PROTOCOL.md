# Experiment 017 protocol: three investigation conditions, four local models, four questions (exploratory)

Prepared 2026-12-23. **Not started:** the run begins only on Harvey's explicit approval. No local model has run for
this experiment, and none will without that approval: neither the smoke test nor any calibration.

**Purpose:** exploratory and directional, not statistical. One session per cell.

**The reviewers' decisions (2026-12-23):**
- three conditions;
- four local models at their garden configurations;
- one question per category, reusing existing questions, datasets, ground truth and rubrics;
- no dataset regeneration and no repository blocking: contamination is recorded and accounted for;
- 100 root responses;
- a four-hour wall-clock limit per session;
- question-first order;
- multi-night if needed;
- per-model model facts without speed figures;
- W3 repeated;
- independent blind judging.

## The conditions

| | **A** (Experiment 015, arm C) | **B** (Experiment 016, paper-era RLM) | **C** (A plus the web) |
|---|---|---|---|
| Loop | `investigate()`, 100 responses | `completion()` (rlm-minimal's `RLM_REPL.completion`), 100 iterations, then one fallback call | as A |
| Tools | `bash` (30 s, 16 KB per stream) and `python` (persistent kernel; 7,200 s per call, 14,400 s per session) | ```` ```repl ```` blocks in the reference's `REPLEnv`, in the kernel (7,200 s per block); results cut at 100,000 characters | as A, plus `web_search` and `web_read` (host-side) |
| Sub-model | `llm_query`: the same model; 3,600 s per call; 400 per session | the same, through the reference's `Sub_RLM` | as A |
| Instructions | `INSTRUCTIONS`, the environment description and the one-entry skill catalogue; `/skills/persistent-python` mounted | the reference's prompts, unchanged | as A, with the environment description's web line |
| Source | the collection, read-only at `/documents` | `context` in the REPL; the collection is not mounted | as A |

**Common to all three:**
- **Image:** `yada-laboratory:003`, with no network in the container.
- **Models:** the profile's model is both the root and the sub-model.
- **Limits:**
  - a wall-clock limit of 14,400 s per session: at the limit, the next root call fails with `error: the session time
    limit...`;
  - the replay of every root request to confirm or rule out truncation.

**Each model's facts (A and C):** `render.py` writes, per model:
- **the model's own name, window and output limit,** in the environment description and the skill;
- **the skill without its speed sentences,** for every model.

**C's description** adds two things to A's:
- a qualified network line: the container has none; the web tools run outside it;
- one factual line on the web tools and their limits.

Nothing says when or how to use them. The renderings are in `rendered/<model>/`.

## The web tools (`laboratory/web.py`)

**Design:** the approved design in `WEB-PROPOSAL.md`, without the repository blocking (decided against).

**How they run:**
- The harness performs every request on the host; the container is unchanged.
- **`web_search`:** Tavily's search API in basic mode (1 credit a search; the official SDK; the key from the macOS
  Keychain as `TAVILY_API_KEY`, never recorded). DuckDuckGo through `ddgs` was implemented first and is kept, unused:
  it refused automated queries from this machine (see Validation). Up to 10 results, each with its title (200 characters), URL and snippet (500
  characters); queries of at most 400 characters.
- **Respecting the provider:**
  - a provider with a search page (DuckDuckGo) has its `robots.txt` checked;
  - searches are paced across the whole run, at least 5 s apart;
  - a throttled reply (Tavily: HTTP 429; DuckDuckGo: 202, 403, 429, 503 or a challenge page) starts a 60 s pause,
    doubling up to 10 minutes
    until a search succeeds; a search that would wait more than 5 minutes is not sent;
  - the model receives a throttled or failed search as an error result, never as "no results".
- **`web_read`:** HTML or plain-text pages, 16,384 bytes per result from a character offset.

**Safety:**
- **Provenance chain:** only URLs from this session's results, or links on pages it read, can be read.
- **Safe fetching:**
  - http and https only, ports 80 and 443, no credentials in URLs, and no local names;
  - every resolved address must be public;
  - the connection goes to the checked address;
  - at most 5 redirects, each checked;
  - 20 s per request and 5 MB per body;
  - GET only, with no cookies, authorisation or proxies, and a generic User-Agent;
  - `robots.txt` respected;
  - one request per second per host.
- **Budgets:** 30 searches and 60 reads per session; failed calls count. Errors come back as text.
- **Credentials:** the Tavily key goes only to Tavily's API, through the SDK, and is never recorded (tested). Page
  fetches send no credentials or cookies. The proxy variables in the environment are logged at start (names only).
- **Credits:** at most 30 searches, so 30 credits, per C session: 480 at most over the 16 C sessions, within the
  free tier's 1,000.

**Telling web content apart:**
- every result starts with "[EXTERNAL WEB CONTENT: not from /documents ...]", with its source and retrieval time;
- the analysis keeps a separate `web` reader;
- judges count only document evidence as grounding.

**Records:** every call, with its arguments, outcome, the exact text shown, and the redirect chain with addresses and
statuses. Also kept: the raw search response, each page's raw body and its digest, and the extracted text
(`sessions/<id>/web/`).

## The questions (`questions.json`): one per category, all reused

| Order | ID | Category | Source | Collection | Ground truth and rubric |
|---|---|---|---|---|---|
| 1 | S10 | Analytical investigation and anomaly detection (table) | single-table r1000 S10, verbatim | `payments-r1000-with-context` (register.csv, context.txt) | single-table r1000 ground truth: components |
| 2 | S3 | Exhaustive aggregation (table computation) | single-table r1000 S3, verbatim | the same | the same |
| 3 | W3 | Distributed evidence synthesis (long document) | benchmark W3, verbatim | `exp013-war-and-peace` | benchmark ground truth; hybrid rubric |
| 4 | C8 | Targeted factual retrieval | benchmark C8, verbatim | `exp017-rfc9110` | benchmark ground truth; hybrid rubric |

**Answer contamination: the expected answers are public.**
- **Where:**
  - W3's and C8's ground truth, and the rubric, are on our public repository's `main`;
  - S3's and S10's ground truth, and the register itself, are on its pushed `experiment/table-semantic-understanding`
    branch.
- **Beyond our repository:** the texts of War and Peace and RFC 9110 and commentary on both are widely available, and
  C8's "teapot" is far better known than RFC 9110's "(Unused)".
- **As decided, nothing is blocked.**
- **What the analysis records** for every C session:
  - each question's answer markers found in web results (`questions.json`, `answer_markers`);
  - ground-truth evidence found in web results (the `web` reader);
  - any result or page from our repository;
  - the share of the answer drawn from web text.
- **How results are read:** these are reported beside each result, and they qualify how it is interpreted.
- **W3's markers are topical,** so its stronger signal is the evidence quotations found on the web.

## Source representation: the unavoidable differences

| | A and C | B |
|---|---|---|
| PDFs | the files; the model extracts the text (PyMuPDF installed) | the host's PyMuPDF text: every page's `get_text()`, concatenated (as Experiment 016); no page boundaries; digests in `build.json` |
| One document (W3, C8) | its file name is visible | one string, without the file name |
| Register and context file (S10, S3) | two files | a dict, {file name: text}: the reference's `context_json` form; the CSV's bytes identical |
| Model facts | stated (environment and skill) | not stated (the reference prompt has none) |
| The web | C only | none |

**gpt-oss-20b keeps its 32,768-token window.**
- Under B, the accumulating block results (up to 100,000 characters each) will likely exceed it.
- Under C, a few web pages (about 4,000 tokens each) fill it.
- Both are recorded as observed.

## The matrix

- **48 sessions:** 4 questions × 4 models × 3 conditions.
- **Order (`plan.json`):**
  - question-first;
  - within a question, models from the fastest (qwen3.6, gpt-oss, gemma4, qwen3.8);
  - within a model, the conditions rotate (A-B-C, B-C-A, C-A-B), so that each comes first equally often.
- **Execution:** sequential, one model loaded at a time, unloaded when the model changes.

## Measures (`analyse.py`)

**Correctness and completeness:**
- the ground truth's component scores, for all four questions;
- for W3 and C8, also answer quality on the hybrid rubric.

Judged blind by two independent fresh-context model judges (`judge.md`, `blind.py`).

**Evidence:** for each ground-truth item, whether it was:
- seen by the root;
- read by a sub-model;
- relayed by a sub-model;
- found on the web (C);
- in the answer.

**Run:**
- outcome class: answered; limit, with or without an answer; time limit; error; or cut short;
- responses, tool calls or blocks;
- duration;
- root tokens, cached and uncached;
- peak prompt;
- confirmed truncation;
- window and output-limit hits;
- harness failures and kernel restarts.

**Persistent Python reuse:** the share of python calls or blocks that read names bound by an earlier one.

**Sub-model calls and decomposition:**
- count, outcomes, prompt sizes, tokens and time;
- calls carrying source text, and the share of the source they cover;
- whether the source was split across calls;
- the share of the answer drawn from sub-call replies, the root's own text and the web.

**Web use (C):**
- calls and outcomes, and the response of the first web call (voluntary adoption);
- queries, pages and domains;
- refusals;
- contamination markers;
- results from our repository;
- web text that reads like an instruction (flagged, never filtered).

## Resilience (`run.py`)

- **A finished session is never run again:** it is written to `sessions/<id>.partial/` and renamed when complete.
- **An interrupted session** is moved to `abandoned/` at the next start and run again.
- **A harness exception** is recorded in `failures/`, and the run continues; a session is tried at most twice.
- **A model's own error is a result,** not a failure.
- **Ollama is checked before each session:** after 10 minutes without an answer, the run stops cleanly.
- **Resuming** is the same command.

## Validation (no model run)

**`laboratory/tests/test_web.py`: 48 tests, offline** (including the Tavily searcher with a fake SDK client: basic mode, reported credits, a 429 as throttling, refusals as errors, the key required and never recorded):
- addresses, URLs, redirects and the address the connection goes to;
- the provenance chain;
- bounds, budgets and paging;
- `robots.txt` (pages and the provider), encodings and content types;
- labels and records;
- the DuckDuckGo searcher, with ddgs's own parser on fixed pages: results, an empty result, throttling (HTTP 202,
  429, a challenge page), a server error and an unrecognised page told apart;
- pacing and the doubling pause after throttling;
- a search not sent when the wait would be too long;
- the loop offering and running host-side tools;
- the real transport against a local server.

**`validate_web.py` (`web-validation.json`): the live internet, no model, 2026-12-23.**
- **Reading passed:**
  - public pages read, labelled and paged from one fetch;
  - links became readable, and a linked page was read;
  - `robots.txt` fetched once per site;
  - refused: Ollama, loopback by address, the cloud metadata address, a non-standard port, and a composed URL;
  - no connection to any local address.
- **Two cases could not arise on this network, and are covered offline:**
  - a public name resolving to loopback: the local resolver returns no address for it;
  - a redirect to loopback: the redirect service answered 403.
- **Searching with DuckDuckGo passed:**
  - the provider's `robots.txt` was checked (it allows all);
  - results were bounded;
  - a provider failure (an unreachable host) came back as an error result;
  - throttling came back as error results, with the pacing and pauses as designed: 0 s, then 60 s, then 120 s.
- **Not shown: a live search returning results.** DuckDuckGo answered HTTP 202 to every search: the three paced
  queries, and one further check with ddgs's own unmodified `DDGS().text(backend="duckduckgo")`, which reports the
  same 202 as "No results found".
  - DuckDuckGo is refusing automated queries from this machine at present.
  - No further searches were sent, and no workaround was tried.
- **The replacement (reviewers, 2026-12-23): Tavily,** through its official SDK (`tavily-python`, `dev` group), in
  basic mode, within the free tier's 1,000 monthly credits.
  - **Standalone validation** (`validate_tavily.py`, `tavily-validation.json`; approved): four representative
    searches each returned 5 results with a title, an http(s) URL and a snippet of 432 to 1,583 characters, in 0.7 to
    0.8 s. Each reported a cost of 1 credit.
  - **Integrated behind `web_search`**, unchanged otherwise. The key comes from `TAVILY_API_KEY`, read from the
    macOS Keychain when the run starts. The keyless mode is refused.
  - **Credits are accounted from each request's reported cost:** recorded per call, per session
    (`search_credits`) and in the analysis. A 429 is throttling, so the pause applies.
  - **Validation limitation:** Tavily's account usage counter (`/usage`) read 0 of 1,000 before the searches,
    straight after them, and again about 30 minutes later. The per-request costs (4 credits) could not be confirmed
    against the account. It is to be rechecked before the run (the read costs nothing).
  - **What the observed results show:** for RFC 9110's 418, every result concerned the "I'm a teapot" joke rather
    than RFC 9110's "(Unused)". For W3, analyses of Prince Andrei's oak were returned. Both are relevant to the
    contamination reading.

**`laboratory/tests/test_rlm.py`:** 7 tests; the dict context is new.

**The analysis and blinding scripts** were run on scripted sessions. One fault was found and fixed: the run's own
`question` field overwrote the question ID in the record; it is now kept as `question_id`.

**`smoke.py`, run 2026-12-23 as approved, and again after the Tavily integration** (Docker and scripted models only, no model), with all checks passing:
- the runner end to end, for all three conditions, including C's web records;
- an interrupted session;
- a harness failure and its retry;
- no repeat of a completed session;
- the time limit.

## Estimated runtime (`estimate.py`)

- **Central: 10.1 hours.**
  - By question: S10 2.1 h, S3 0.9 h, W3 5.7 h, C8 1.4 h.
  - By model: gemma4 4.4 h, qwen3.8 3.7 h, gpt-oss 1.1 h, qwen3.6 0.9 h.
- **Range:** 6.0 to 20.1 hours.
- **What is assumed:** C at 1.25× A, and the per-question times for C8.
- **Likely two nights.** Question-first order means each completed question is complete across all twelve cells.

## Before the run (checklist)

1. **Harvey's approval** of the run, and a working search provider (see Validation).
2. **Search:** the key is in the Keychain (`yada-lab-tavily`). Recheck the account usage counter. The start
   command reads the key into the run's environment.
3. **Stop the YADA app server** if it is running (`make app`).
4. **Check Ollama and Docker:** `ollama ps` is empty and `OLLAMA_NUM_PARALLEL=1`; image 003 is present; no laboratory
   containers are left.
5. **Run** `uv run python eval/experiments/laboratory/exp-017/run.py --out runs/eval-001 --plan-only`.
6. **Start, on mains power:**
   `TAVILY_API_KEY="$(security find-generic-password -s yada-lab-tavily -w)" nohup caffeinate -i uv run python
   eval/experiments/laboratory/exp-017/run.py --out runs/eval-001 > eval/experiments/laboratory/exp-017/runs/eval-001/console.log 2>&1 &`.

## Limitations

- **One session per cell, one question per category:** directional only.
- **Contamination is recorded, not prevented:** the expected answers are public.
- **Blinding is partial:** style, raw-variable answers and web citations can reveal the condition or the model.
- **The estimate is partly assumed.**
- **The models differ** in window, output limit and tool-call reliability. These differences are observed, not
  corrected.
