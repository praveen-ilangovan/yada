"""Measure benchmark runs from their traces: completion, tool use, ground-truth evidence coverage, tokens, time
and (for priced models) API cost. Writes nothing; prints JSON (one object per run) for a comparison report.

Evidence: a ground-truth passage is "read" when its quote is in the result of a tool that reads the documents
(``READING``), and "glimpsed" when it is only in other results that show the documents (searches, listings). A note's
text is the model's own writing, not document evidence, and is not counted at all; nor are results that show no
document content (``NOT_EVIDENCE``). Quotes are compared normalised (Unicode NFKC, ligatures,
quotes and dashes, line-break hyphenation and whitespace), on a prefix long enough to identify the passage.

Citations: ``citation_expressions`` counts what the answer cites as written (a key or a range such as ``S3-S5``,
each once); ``sources`` counts the distinct keys that resolved (a range contributes each key shown that it covers).

Cost: from each model call's usage (input, cached input, output; output includes reasoning) and the prices given,
in USD per 1M tokens, for the model's short-context tier.

    uv run python eval/benchmark_metrics.py RUN [RUN ...] [--prices FILE]
"""

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

BENCHMARK = Path(__file__).resolve().parent / "corpus" / "benchmark"
READING = frozenset({"read_section", "read_document", "read_page", "read_from"})
"""The tools that read the documents' content (``read_from``: ``read_document``'s name before ADR 0003)."""
NOT_EVIDENCE = frozenset(
    {
        "create_note",
        "update_note",
        "delete_note",
        "read_note",
        "search_notes",
        "list_notes",
        "read_coverage",
        "reading_coverage",
        "read_document_info",
        "document_info",
        "list_events",
        "read_event",
        "search_events",
        "investigation_history",
        "read_result",
    }
)
"""Tools whose results are not document evidence: notes (the model's own writing), coverage, document metadata and
the session's events (results again, which ``read_event`` does not repeat in the log)."""
SUBMIT = "submit_answer"
PREFIX = 60
"""How many normalised characters of a quote identify its passage (long quotes cross block boundaries)."""


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = re.sub("[\\u2018\\u2019\\u201b\\u2032]", "'", text)  # curly and prime quotes
    text = re.sub("[\\u201c\\u201d\\u201f\\u2033]", '"', text)
    text = re.sub("[\\u2010-\\u2015\\u2212]", "-", text)  # hyphens, dashes, minus
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)  # hyphenation across lines
    text = re.sub(r"(\w)- (\w)", r"\1\2", text)
    text = re.sub(r"\s+", " ", text)
    return text.lower().strip()


def quote_key(quote: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", normalise(quote))[:PREFIX]


def evidence(question: str, calls: list[dict[str, Any]]) -> dict[str, str]:
    truth = json.loads((BENCHMARK / "ground_truth" / f"{question}.json").read_text())
    read = "".join(
        re.sub(r"[^a-z0-9]+", "", normalise(c["result"] or ""))
        for c in calls
        if c["name"] in READING and not c.get("failed")
    )
    shown = "".join(
        re.sub(r"[^a-z0-9]+", "", normalise(c["result"] or ""))
        for c in calls
        if c["name"] not in READING and c["name"] not in NOT_EVIDENCE and not c.get("failed")
    )
    found = {}
    for item in truth["evidence"]:
        key = quote_key(item["quote"])
        found[item["id"]] = "read" if key in read else "glimpsed" if key in shown else "-"
    return found


def submissions(events: list[dict[str, Any]]) -> set[str]:
    return {
        call["id"]
        for e in events
        if e["type"] == "model_responded"
        for call in e["message"]["tool_calls"]
        if call["name"] == SUBMIT
    }


def path(events: list[dict[str, Any]]) -> str:
    """The completion path: p (a reply without a tool call: since 2026-11-29 the final answer, or an empty reply), F
    (finalising), S (a submission), R (a submission refused), pause:<outcome> (the turn paused, e.g. truncated); F, S
    and R only in runs before the final answer was a reply."""
    submitted = submissions(events)
    steps = []
    for event in events:
        kind = event["type"]
        if kind == "model_responded":
            names = [call["name"] for call in event["message"]["tool_calls"]]
            if SUBMIT in names:
                steps.append("S")
            elif not names:
                steps.append("p")
        elif kind == "finalising":
            steps.append("F")
        elif kind == "tool_finished" and event["call_id"] in submitted and event["failed"]:
            steps.append("R")
        elif kind == "turn_paused":
            steps.append(f"pause:{event['outcome']}")
    return " ".join(steps)


def measure(run: str, prices: dict[str, Any]) -> dict[str, Any]:
    folder = BENCHMARK / "results" / run
    summary = json.loads((folder / "run.json").read_text())
    out: dict[str, Any] = {"run": run, "llm": summary.get("llm"), "agent": summary.get("agent"), "questions": {}}
    for question, info in summary["questions"].items():
        if not (folder / question / "session.json").exists():
            out["questions"][question] = {"status": info.get("status")}
            continue
        session = json.loads((folder / question / "session.json").read_text())
        events = session["events"]
        calls = [c for c in session["tool_calls"] if c["name"] != SUBMIT]  # the investigation's tools
        responses = [e for e in events if e["type"] == "model_responded"]
        finalising_at = [i for i, e in enumerate(events) if e["type"] == "finalising"]
        tools: dict[str, int] = {}
        failed: dict[str, int] = {}
        for call in calls:
            tools[call["name"]] = tools.get(call["name"], 0) + 1
            if call.get("failed"):
                failed[call["name"]] = failed.get(call["name"], 0) + 1
        found = evidence(question, calls)
        usage = [e["usage"] for e in responses]
        input_tokens = sum(u["input"] or 0 for u in usage)
        cached = sum(u.get("cached") or 0 for u in usage)
        output_tokens = sum(u["output"] or 0 for u in usage)
        reasoning = sum(int(e["model"]["properties"].get("reasoning_tokens", 0)) for e in responses)
        model = responses[-1]["model"] if responses else {}
        price = prices.get(model.get("name", ""))
        cost = (
            round(
                ((input_tokens - cached) * price["input"] + cached * price["cached"] + output_tokens * price["output"])
                / 1e6,
                4,
            )
            if price
            else None
        )
        out["questions"][question] = {
            "status": info.get("status"),
            "outcome": session["outcome"],
            "processes": info.get("processes"),
            "seconds": info.get("seconds"),
            "model_calls": len(responses),
            "finalising_entered": len(finalising_at),
            "refused": path(events).split().count("R"),
            "path": path(events),
            "tool_calls": len(calls),
            "tools": tools,
            "failed": failed,
            "input_tokens": input_tokens,
            "cached_input_tokens": cached,
            "output_tokens": output_tokens,
            "reasoning_tokens": reasoning,
            "max_context": max((u["input"] or 0 for u in usage), default=0),
            "cost_usd": cost,
            "revision": model.get("revision"),
            "evidence": found,
            "evidence_read": sum(v == "read" for v in found.values()),
            "evidence_shown": sum(v != "-" for v in found.values()),
            "evidence_total": len(found),
            "citation_expressions": len(session["citations"]),  # keys and ranges as written, a range once
            "sources": len(session.get("sources", session["citations"])),  # distinct keys resolved
            "validation": session.get("validation"),
            "warnings": session.get("warnings", session.get("problems", [])),
        }
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("runs", nargs="+")
    parser.add_argument("--prices", type=Path, help="JSON: {model: {input, cached, output}} in USD per 1M tokens")
    options = parser.parse_args()
    prices = json.loads(options.prices.read_text()) if options.prices else {}
    print(json.dumps([measure(run, prices) for run in options.runs], indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
