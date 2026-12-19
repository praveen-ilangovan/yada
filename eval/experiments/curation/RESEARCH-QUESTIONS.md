# Curation: open research questions

Recorded 2026-12-19, at the reviewers' request. Each is separate from the deterministic-assembly experiment and is
not to be investigated or changed as part of it.

## RQ-C1: curator retrieval efficiency

**Question:** how does the curator discover the relevant events of an investigation's history today, and would
semantic or lexical retrieval over that history make selection more efficient or better?

**What is known (from `FINDINGS.md` and run-002's `curator-calls.jsonl`):**
- The curator reaches the history only through `list_events`, `read_event` and `search_events` (literal word match),
  within 8 model calls; it is not given the history directly.
- Six of Luna's selections in run-002 ended without a submission: 8 steps of listing and reading.
- Luna selected mostly tool results and almost no investigator messages.

**Not yet known:**
- how many of the curator's calls are spent finding events, against judging them;
- whether the events it misses are ones its tools could have surfaced;
- whether ranked retrieval (lexical or embedding) over event text would change what is selected, or how fast.

**Out of scope here:** any change to selection, its prompts or its tools.
