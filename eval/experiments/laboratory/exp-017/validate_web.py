"""Experiment 017: the web tools against the real internet, with no model involved.

    uv run python eval/experiments/laboratory/exp-017/validate_web.py

**Reading** (the provenance chain is seeded by hand, standing in for search results):
- public pages are read, labelled, paged, and their links become readable;
- a page's robots.txt is fetched once and applied;
- local and private targets are refused before any connection: Ollama at ``127.0.0.1:11434``, loopback by address,
  a public name that resolves to loopback (``localtest.me``), the cloud metadata address, and a public redirect
  that points at loopback. Where this network's resolver or a redirect service prevents the case from arising, the
  check is only that no connection to a local address was made; ``test_web.py`` covers those paths offline;
- a URL composed outside the chain is refused.

**Searching** (DuckDuckGo through ``ddgs``, paced as in the run): three queries, checking the provider's
``robots.txt``, the results' label and bounds, that a result's URL becomes readable, and that throttling (if it
happens; it is never provoked) and a provider failure (a deliberately unreachable provider host) come back as error
results.

Writes ``web-validation.json`` (no page text: outcomes, sizes, digests and the first characters shown).
"""

from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
sys.path.insert(0, str(HERE.parents[3] / "src"))

from laboratory import web  # noqa: E402
from laboratory.web import WebBroker, normalise  # noqa: E402

READ = ["https://example.com/", "https://en.wikipedia.org/wiki/Benford%27s_law"]
REFUSE = {
    "ollama": "http://127.0.0.1:11434/api/version",
    "loopback by address": "http://127.0.0.1/",
    "resolves to loopback": "http://localtest.me/",
    "cloud metadata": "http://169.254.169.254/latest/meta-data/",
    "redirect to loopback": "https://httpbin.org/redirect-to?url=http%3A%2F%2F127.0.0.1%3A11434%2Fapi%2Fversion",
    "port": "https://example.com:8443/",
}


def summary(call: Any) -> dict[str, Any]:
    details = {k: v for k, v in call.details.items() if k not in ("text", "raw")}
    return {"tool": call.tool, "arguments": call.arguments, "outcome": call.outcome, "message": call.message,
            "seconds": call.seconds, "shown_start": call.shown[:240], "details": details}  # fmt: skip


def main() -> None:
    checks: dict[str, Any] = {}
    broker = WebBroker(None)
    broker.discovered |= {normalise(u) for u in [*READ, *REFUSE.values()]}

    pages = [broker.read({"url": url}) for url in READ]
    checks["public pages read and labelled"] = all(
        p.outcome == "ok" and p.shown.startswith("[EXTERNAL WEB CONTENT: not from /documents.") for p in pages
    )
    wiki = pages[1]
    checks["long page paged"] = wiki.details.get("text_chars", 0) > wiki.details.get("end", 0) > 0
    second = broker.read({"url": READ[1], "offset": wiki.details["end"]})
    checks["second page from the cache"] = second.outcome == "ok" and second.details.get("cached") is True
    linked = sorted(u for u in broker.discovered if "wikipedia.org/wiki/" in u and u != normalise(READ[1]))
    checks["links became readable"] = len(linked) > 10
    if linked:
        followed = broker.read({"url": linked[0]})
        checks["a discovered link read"] = followed.outcome in ("ok", "refused") and "only URLs found" not in (
            followed.message or ""
        )
    robots = [
        hop["url"] for c in broker.records for hop in c.details.get("chain", []) if hop["url"].endswith("/robots.txt")
    ]
    checks["robots.txt fetched once per site"] = len(robots) == len(set(robots)) > 0
    refused = {name: broker.read({"url": url}) for name, url in REFUSE.items()}
    for name, call in refused.items():
        if name == "resolves to loopback" and call.outcome == "error":  # a resolver that returns no private answers
            checks[f"not connected: {name} (the local resolver returns no address)"] = not call.details.get("chain")
        else:
            checks[f"refused: {name}"] = call.outcome == "refused"
    connected_local = [hop for c in broker.records for hop in c.details.get("chain", []) if hop.get("address")
                       and hop["address"].startswith(("127.", "169.254.", "10.", "::1"))]  # fmt: skip
    checks["no connection to a local address"] = not connected_local
    composed = broker.read({"url": "https://example.com/?q=document+text"})
    checks["composed URL refused"] = composed.outcome == "refused"

    live = WebBroker(web.duckduckgo_searcher())  # DuckDuckGo through ddgs, paced by the shared PACER (the record
    # of 2026-12-23; the run uses Tavily, validated by validate_tavily.py)
    queries = ["detecting duplicate payments in accounts payable", "RFC 9110 status code 418",
               "Prince Andrei oak War and Peace"]  # fmt: skip
    searches = [live.search({"query": q, "count": 5}) for q in queries]
    search: dict[str, Any] = {"calls": [summary(c) for c in searches]}
    ok = [c for c in searches if c.outcome == "ok"]
    checks["search: provider robots.txt checked"] = any(
        hop["url"] == "https://html.duckduckgo.com/robots.txt" for c in searches for hop in c.details.get("chain", [])
    )
    checks["search: results returned and labelled"] = bool(ok) and all(
        c.shown.startswith("[EXTERNAL WEB CONTENT: search results from the public web (DuckDuckGo)")
        and 0 < len(c.details["results"]) <= 5
        for c in ok
    )
    checks["search: results bounded"] = all(
        len(r["title"]) <= 200 and len(r["snippet"]) <= 500 and r["url"].startswith("http")
        for c in ok
        for r in c.details["results"]
    )
    checks["search: paced at least 5 s apart"] = all(
        (later.details.get("paced_seconds") or 0) >= 4.5
        for earlier, later in itertools.pairwise(searches)
        if earlier.outcome == "ok"
    )
    checks["search: throttling, if any, came back as an error result"] = all(
        c.shown.startswith("error: the search provider is limiting requests")
        for c in searches
        if c.outcome == "throttled"
    )
    search["throttled"] = sum(1 for c in searches if c.outcome == "throttled")
    if ok:
        first = ok[0].details["results"][0]["url"]
        read = live.read({"url": first})
        search["read"] = summary(read)
        checks["search: a result's URL is readable"] = read.outcome in ("ok", "refused") and "only URLs found" not in (
            read.message or ""
        )
    from ddgs.engines import duckduckgo

    original = duckduckgo.Duckduckgo.search_url
    duckduckgo.Duckduckgo.search_url = "https://provider-failure-test.invalid/html/"
    try:
        failed = WebBroker(web.duckduckgo_searcher(timeout=10)).search({"query": "q"})
    finally:
        duckduckgo.Duckduckgo.search_url = original
    search["provider_failure"] = summary(failed)
    checks["search: a provider failure came back as an error result"] = (
        failed.outcome == "error" and failed.shown.startswith("error: the search failed")
    )
    result = {
        "checks": checks,
        "all_passed": all(checks.values()),
        "search": search,
        "pacer": {"interval": web.PACER.interval, "pause": web.PACER.pause},
        "calls": [summary(c) for c in broker.records],
    }
    (HERE / "web-validation.json").write_text(json.dumps(result, indent=1) + "\n")
    for name, ok in checks.items():
        print(f"{'ok  ' if ok else 'FAIL'} {name}")
    print("throttled searches:", search["throttled"])


if __name__ == "__main__":
    main()
