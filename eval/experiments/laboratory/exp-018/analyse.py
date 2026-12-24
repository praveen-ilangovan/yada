"""Experiment 018's measures, from the session records.

    uv run python eval/experiments/laboratory/exp-018/analyse.py runs/eval-001

**Experiment 017's measures, unchanged.** Experiment 017's ``analyse.session_summary`` is run for each session:
- outcome class;
- root tokens;
- tools and Python reuse;
- ``llm_query`` sub-calls and decomposition;
- evidence by reader (seen, web, read, relayed, in the answer);
- answer sources (including the web share);
- web use: calls, queries, domains, answer markers on the web, our repository and injection-like text.

**Added for Experiment 018** (``indicators.py``):
- **Cost and tokens:** from the ledger, per session, split into root and ``llm_query``, with cached input, cache
  writes and reasoning tokens.
- **Counting:** from ``counts.json``, the guard's count against the input tokens billed, and any refusal or fallback.
- **Web use by purpose:** method, answer discovery, verification or unclassified. Each call is listed with its
  deciding inputs.
- **Verification indicators** and the **completion judgement.**

**Writes:**
- ``summary.json``: committed; no document text, no answers;
- ``web-review.md``: local. Every web call with its context (the arguments, the automated purpose and its inputs,
  the model's text and reasoning summary around the call, and the start of the result) for the reviewers' manual
  review. The automated purposes are provisional: methodological research can name the question's own terms;
- ``answers.jsonl``: local, for the pooled blind packages (``blind.py``).

``--validate`` runs the web classifier on Experiment 017's two web-using sessions (its condition C) and prints the
result. Those are the only real web calls recorded so far: W3 with qwen3.8-27b, quotation searches after the
documents were read; and C8 with qwen3.6-35b-a3b, a search before anything else.
"""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
import urllib.parse
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
_spec = importlib.util.spec_from_file_location("exp017_analyse", HERE.parent / "exp-017" / "analyse.py")
assert _spec and _spec.loader
exp017 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp017)
_ind = importlib.util.spec_from_file_location("exp018_indicators", HERE / "indicators.py")
assert _ind and _ind.loader
indicators = importlib.util.module_from_spec(_ind)
_ind.loader.exec_module(indicators)

sys.path.insert(0, str(ROOT))
from laboratory.web import extract, normalise  # noqa: E402

QUESTIONS = {q["id"]: q for q in json.loads((exp017.HERE / "questions.json").read_text(encoding="utf-8"))["questions"]}
WEB_TOOLS = {"web_search", "web_read"}
REGISTER = ROOT / "laboratory" / "collections" / "payments-r1000-with-context" / "register.csv"


def register_names() -> list[str]:
    """The register's supplier names: for S3 and S10, a query naming one is about the question's own subject."""
    with REGISTER.open(encoding="utf-8") as handle:
        return sorted({row["Supplier"] for row in csv.DictReader(handle)})


def extra_topics(question_id: str) -> list[str]:
    return register_names() if question_id in ("S3", "S10") else []


def load(folder: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]] | None]:
    record = json.loads((folder / "record.json").read_text(encoding="utf-8"))
    calls = [json.loads(line) for line in (folder / "subcalls.jsonl").read_text(encoding="utf-8").splitlines()]
    web_log = folder / "web" / "calls.jsonl"
    web = [json.loads(x) for x in web_log.read_text(encoding="utf-8").splitlines()] if web_log.exists() else None
    for call in web or []:  # each page's links, re-extracted from its kept body by the broker's own extractor
        body = folder / "web" / "bodies" / f"{call['number']:03d}.bin"
        details = call.get("details") or {}
        if call["tool"] == "web_read" and call["outcome"] == "ok" and body.exists():
            _, _, links = extract(body.read_bytes(), details.get("content_type") or "text/html", details.get("charset"))
            base = str(details.get("final_url") or "")
            details["link_list"] = [urllib.parse.urljoin(base, link) for link in links]
    return record, calls, web


def document_results(record: dict[str, Any]) -> list[tuple[int, str]]:
    return [
        (s["number"], c.get("result") or "")
        for s in record.get("steps") or []
        for c in s.get("commands", [])
        if c.get("tool") not in WEB_TOOLS
    ]


def added(record: dict[str, Any], entry: dict[str, Any], web: list[dict[str, Any]] | None) -> dict[str, Any]:
    """The web purposes, verification indicators and completion judgement for one session."""
    question = record["question_id"]
    classified = indicators.classify_web(
        web or [], question, entry["evidence"], document_results(record), extra_topics(question), normalise
    )
    checks = indicators.verification(record, entry["evidence"], classified)
    return {
        "web_purposes": indicators.web_purposes(classified),
        "web_calls_classified": classified,
        "verification": checks,
        "completion": indicators.completion(record, checks),
    }


def costs(folder: Path, ledger: list[dict[str, Any]], session: str) -> dict[str, Any]:
    mine = [e for e in ledger if e["session"] == session]

    def part(kind: str) -> dict[str, Any]:
        rows = [e for e in mine if e["kind"] == kind]
        return {
            "responses": len(rows),
            "cost_usd": round(sum(e["cost_usd"] for e in rows), 6),
            "input_tokens": sum(e["input_tokens"] for e in rows),
            "cached_input_tokens": sum(e["cached_input_tokens"] for e in rows),
            "cache_write_tokens": sum(e.get("cache_write_tokens") or 0 for e in rows),
            "output_tokens": sum(e["output_tokens"] for e in rows),
            "reasoning_tokens": sum(e.get("reasoning_tokens") or 0 for e in rows),
        }

    counts = (
        json.loads((folder / "counts.json").read_text(encoding="utf-8")) if (folder / "counts.json").exists() else {}
    )
    every = [c for kind in ("root", "llm_query") for c in counts.get(kind, [])]
    differences = [c["billed_input_tokens"] - c["tokens"] for c in every if c.get("billed_input_tokens") is not None]
    return {
        "cost_usd": round(sum(e["cost_usd"] for e in mine), 6),
        "root": part("root"),
        "llm_query": part("llm_query"),
        "snapshots": sorted({e["snapshot"] for e in mine}),
        "counting": {
            "methods": dict(Counter(c["method"] for c in every)),
            "refused": [c["number"] for c in every if c.get("refused")],
            "billed_minus_counted": {"min": min(differences, default=None), "max": max(differences, default=None)},
        },
    }


def validate() -> None:
    """The web classifier on Experiment 017's two web-using sessions."""
    run017 = exp017.HERE / "runs" / "eval-001"
    summaries = {s["id"]: s for s in json.loads((run017 / "summary.json").read_text(encoding="utf-8"))}
    for session in ("W3--qwen3.8-27b--C", "C8--qwen3.6-35b-a3b--C"):
        record, _, web = load(run017 / "sessions" / session)
        result = added(record, summaries[session], web)
        print(session, result["web_purposes"])
        for call in result["web_calls_classified"]:
            print(
                "   ",
                call["call"],
                call["tool"],
                call["response"],
                call["purpose"],
                {
                    k: call.get(k)
                    for k in ("topic_terms", "quoted_text_seen_in_documents", "evidence_first_seen_at", "from")
                },
            )


def review_lines(record: dict[str, Any], entry: dict[str, Any], web: list[dict[str, Any]] | None) -> list[str]:
    """Every web call of a session with its context, for the reviewers' manual review (decision of 2026-12-24: the
    automated purposes are kept, but no conclusion rests on them before every query has been read in context)."""
    steps = {s["number"]: s for s in record.get("steps") or []}
    lines = [f"## {record['id']}", ""]
    if not web:
        return [*lines, "(no web calls)", ""]
    by_number = {c["number"]: c for c in web}
    for call in entry["web_calls_classified"]:
        n = call["response"]
        raw = by_number[call["call"]]
        inputs = {
            k: v for k, v in call.items() if k not in ("call", "tool", "response", "outcome", "arguments", "purpose")
        }
        before = steps.get(n - 1, {})
        here = steps.get(n, {})
        lines += [
            f"### Call {call['call']}: {call['tool']} at response {n}: automated purpose **{call['purpose']}**",
            "",
            f"- Arguments: `{json.dumps(call['arguments'], ensure_ascii=False)}`",
            f"- Outcome: {call['outcome']}; deciding inputs: `{json.dumps(inputs, ensure_ascii=False)}`",
            f"- Previous response's text: {(before.get('text') or '(none)')[:800]!r}",
            f"- Previous response's tool calls: {[c.get('tool') or 'bash' for c in before.get('commands', [])]}",
            f"- This response's text: {(here.get('text') or '(none)')[:800]!r}",
            f"- This response's reasoning summary: {(here.get('reasoning') or '(none)')[:800]!r}",
            f"- Result shown (start): {(raw.get('shown') or '')[:600]!r}",
            "",
        ]
    return lines


def main() -> None:
    if "--validate" in sys.argv:
        validate()
        return
    out = HERE / sys.argv[1]
    ledger_path = out / "ledger.jsonl"
    ledger = (
        [json.loads(x) for x in ledger_path.read_text(encoding="utf-8").splitlines()] if ledger_path.exists() else []
    )
    entries, answers, review = [], [], ["# Experiment 018: every web call in context, for manual review", ""]
    for folder in sorted(p for p in (out / "sessions").iterdir() if p.is_dir() and not p.name.endswith(".partial")):
        record, calls, web = load(folder)
        entry = exp017.session_summary(record, calls, QUESTIONS[record["question_id"]], web)
        entry |= added(record, entry, web)
        entry["cost"] = costs(folder, ledger, record["id"])
        entries.append(entry)
        answers.append({"id": record["id"], "question": record["question_id"], "answer": record.get("answer")})
        review += review_lines(record, entry, web)
    (out / "web-review.md").write_text("\n".join(review) + "\n", encoding="utf-8")
    order = {e["id"]: n for n, e in enumerate(json.loads((out / "plan.json").read_text()))}
    entries.sort(key=lambda e: order.get(e["id"], len(order)))
    (out / "summary.json").write_text(json.dumps(entries, indent=1) + "\n", encoding="utf-8")
    with (out / "answers.jsonl").open("w", encoding="utf-8") as log:
        for answer in answers:
            log.write(json.dumps(answer, ensure_ascii=False) + "\n")
    total = sum(e["cost"]["cost_usd"] for e in entries)
    print(f"{len(entries)} sessions summarised; ledger total ${total:.4f}")


if __name__ == "__main__":
    main()
