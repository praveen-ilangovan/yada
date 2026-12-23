"""Experiment 017: Tavily, validated on its own before it replaces the search provider (no model involved).

    TAVILY_API_KEY="$(security find-generic-password -s yada-lab-tavily -w)" \
        uv run python eval/experiments/laboratory/exp-017/validate_tavily.py

Through the official SDK (``tavily-python``), in basic search mode, four searches representative of the
experiment's questions. For each:
- the request: ``search_depth="basic"``, ``max_results=5``, with no answer, raw content or images, and
  ``include_usage=True``, so that the reply states its own credit cost;
- the checks: every result has a title, an http(s) URL and a non-empty snippet (``content``), and the reply costs 1
  credit.

**Credits:** the account's usage is read before and after from Tavily's ``/usage`` endpoint, which costs no credit.
The difference must equal the searches made (4), within the free tier's 1,000 a month.

**The key** is read from ``TAVILY_API_KEY`` and is required: the SDK's keyless mode is refused, so that every search
is on the account and counted. The key is never printed or written; the output is checked for it.

Writes ``tavily-validation.json``: queries, result titles, URLs and snippet lengths, costs and usage.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import requests
from tavily import TavilyClient

HERE = Path(__file__).resolve().parent
QUERIES = [
    "how auditors detect split purchases just below an approval threshold",  # S10: method
    "sum payments by supplier from a CSV file in Python",  # S3: method
    "Prince Andrei oak tree War and Peace meaning",  # W3: an answer-exposed question
    "RFC 9110 status code 418",  # C8: an answer-exposed question
]


def usage(key: str) -> dict[str, Any] | None:
    """The account's usage from Tavily's /usage endpoint, or None if it cannot be read."""
    try:
        response = requests.get("https://api.tavily.com/usage", headers={"Authorization": f"Bearer {key}"}, timeout=20)
    except requests.RequestException as error:
        return {"error": type(error).__name__}
    if response.status_code != 200:
        return {"error": f"HTTP {response.status_code}"}
    return dict(response.json())


def used_credits(report: dict[str, Any] | None) -> int | None:
    """The key's credits used, from the /usage report (``key.usage``), when present."""
    if not report or "error" in report:
        return None
    key = report.get("key") or {}
    value = key.get("usage") if isinstance(key, dict) else None
    return int(value) if isinstance(value, int | float) else None


def main() -> None:
    key = os.environ.get("TAVILY_API_KEY", "").strip()
    if not key:
        raise SystemExit("TAVILY_API_KEY is not set: the keyless mode is not used")
    client = TavilyClient(api_key=key)
    before = usage(key)
    searches = []
    for query in QUERIES:
        started = time.monotonic()
        reply = client.search(query, search_depth="basic", max_results=5, include_answer=False,
                              include_raw_content=False, include_images=False, include_usage=True)  # fmt: skip
        results = reply.get("results", [])
        searches.append(
            {
                "query": query,
                "seconds": round(time.monotonic() - started, 2),
                "response_time": reply.get("response_time"),
                "credits": (reply.get("usage") or {}).get("credits"),
                "results": [
                    {
                        "title": r.get("title"),
                        "url": r.get("url"),
                        "snippet_chars": len(r.get("content") or ""),
                        "snippet_start": (r.get("content") or "")[:160],
                        "score": r.get("score"),
                    }
                    for r in results
                ],
            }
        )
        time.sleep(1)
    time.sleep(5)  # let the usage count settle
    after = usage(key)
    checks = {
        "every search returned results": all(s["results"] for s in searches),
        "every result has a title": all(r["title"] for s in searches for r in s["results"]),
        "every result has an http(s) URL": all(
            str(r["url"]).startswith(("http://", "https://")) for s in searches for r in s["results"]
        ),
        "every result has a snippet": all(r["snippet_chars"] > 0 for s in searches for r in s["results"]),
        "each search reported 1 credit": all(s["credits"] == 1 for s in searches),
    }
    first, last = used_credits(before), used_credits(after)
    if first is not None and last is not None:
        checks["account usage rose by the searches made"] = last - first == len(QUERIES)
    result = {"checks": checks, "all_passed": all(checks.values()), "searches": searches,
              "usage_before": before, "usage_after": after,
              "credits_used": None if first is None or last is None else last - first}  # fmt: skip
    text = json.dumps(result, indent=1)
    assert key not in text, "the key must not be written"
    (HERE / "tavily-validation.json").write_text(text + "\n")
    for name, ok in checks.items():
        print(f"{'ok  ' if ok else 'FAIL'} {name}")
    print("credits used:", result["credits_used"], "| usage endpoint:", "read" if first is not None else before)


if __name__ == "__main__":
    main()
