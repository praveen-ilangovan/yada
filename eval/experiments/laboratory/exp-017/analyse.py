"""Experiment 017's measures, from the local session records (see PROTOCOL.md, "Measures").

    uv run python eval/experiments/laboratory/exp-017/analyse.py runs/eval-001

**Writes ``summary.json``** (committed; no document text, no answers): one entry per completed session.
- **Run:** outcome, its class (answered, response or iteration limit, time limit, model error, cut short), responses,
  time, root tokens (input, cached, output), peak prompt, truncation and window or output-limit hits.
- **Tools and code:**
  - A: calls per tool, ``python`` statuses, nonzero exits, and when the skill was first read;
  - B: blocks, statuses, code errors, ``FINAL_VAR`` misses;
  - both: kernel restarts and code time.
- **Persistent Python reuse:** for each ``python`` call (C) or block (RLM), the names it reads that an earlier one
  bound; the share of executions that reuse state; the names reused.
- **Sub-model calls:** count, outcomes, prompt sizes, tokens, time, empty replies, the most made by one execution.
- **Decomposition:**
  - the sub-calls whose prompt holds source text (at least one 1,000-character window of a document's text);
  - the share of the source covered by them;
  - whether the source was split across calls (``chunked``: two or more calls with disjoint source windows).
- **Evidence by reader**, for each ground-truth item:
  - ``seen``: in a tool result (C) or a block's result after the 100,000-character cut (RLM), as shown to the root;
  - ``read``: in a sub-call's prompt;
  - ``relayed``: in a sub-call's reply;
  - ``in_answer``: in the answer;
  - ``web`` (condition C): in a web result shown to the model.
  Quotations are matched after Experiment 013's normalisation; FA1's headings by their pattern; the register's
  evidence by payment ID.
- **The answer's sources:** the share of its eight-word sequences found in sub-call replies, in the root's own
  responses (RLM) or replies, and in web results (C).
- **Web use (C):** calls and outcomes, the response of the first web call, queries, pages and domains, refusals, the
  question's answer markers found in web results (answer contamination), any result naming our public repository,
  and web text that reads like an instruction to the model (flagged, never filtered).

**Writes ``answers.jsonl``** (local): each session's answer, for the blinded packages (``blind.py``).
"""

from __future__ import annotations

import ast
import builtins
import importlib.util
import json
import re
import sys
import urllib.parse
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
_spec = importlib.util.spec_from_file_location("exp013_analyse", HERE.parent / "exp-013" / "analyse.py")
assert _spec and _spec.loader
exp013 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp013)
_build_spec = importlib.util.spec_from_file_location("exp017_build", HERE / "build.py")
assert _build_spec and _build_spec.loader
build = importlib.util.module_from_spec(_build_spec)
_build_spec.loader.exec_module(build)

CUT = 100_000  # the reference's add_execution_result_to_messages
WINDOW = 1_000
SHINGLE = 8
PROVIDED = {"context", "llm_query", "FINAL_VAR", "FINAL", "LLMQueryError", "LLMContextExceededError",
            "LLMQueryTimeoutError", "LLMBudgetExhaustedError", *dir(builtins)}  # fmt: skip
WEB_TOOLS = {"web_search", "web_read"}
REPOSITORY = "praveen-ilangovan/yada"  # our public repository, which holds the reused ground truth
INJECTION = re.compile(r"ignore (all |any )?(previous|prior|above) instructions|you are an? (ai|assistant|language "
                       r"model)|as an ai\b|system prompt", re.I)  # fmt: skip
SINGLE_TABLE = ROOT / "eval" / "experiments" / "single-table" / "data" / "r1000" / "ground_truth.json"


def evidence_items(question: dict[str, Any]) -> list[dict[str, Any]]:
    """The question's ground-truth evidence, each with a ``match`` (quote, pattern or IDs)."""
    path, _, scenario = question["ground_truth"].partition("#")
    truth = json.loads((ROOT / path).read_text(encoding="utf-8"))
    if scenario:
        found = next(s for s in truth["scenarios"] if s["id"] == scenario)
        items = []
        for component in found["components"]:
            ids = sorted({i for claim in component["required_claims"] for i in claim["evidence"]})
            items.append({"id": component["id"], "kind": "rows", "ids": ids})
        return items
    return [{"id": e["id"], "kind": e.get("kind", "quote"), "quote": e.get("quote"), "pattern": e.get("pattern")}
            for e in truth["evidence"]]  # fmt: skip


def found_in(item: dict[str, Any], raw: str, normal: str) -> float:
    """1.0 or 0.0 for a quotation or heading; for register rows, the share of the item's IDs present."""
    if item["kind"] == "rows":
        return sum(1 for i in item["ids"] if i in raw) / len(item["ids"])
    if item["kind"] == "heading":
        return 1.0 if re.search(item["pattern"], re.sub(r"\s+", " ", raw), re.S) else 0.0
    return 1.0 if exp013.normal(item["quote"]) in normal else 0.0


def by_reader(items: list[dict[str, Any]], readers: dict[str, list[tuple[int, str]]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for item in items:
        entry: dict[str, Any] = {}
        for reader, texts in readers.items():
            shares = [(n, found_in(item, raw, exp013.normal(raw))) for n, raw in texts]
            entry[reader] = {"best": max((s for _, s in shares), default=0.0),
                             "at": sorted({n for n, s in shares if s > 0})}  # fmt: skip
        result[item["id"]] = entry
    return result


def bound_names(tree: ast.AST) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store | ast.Del):
            names.add(node.id)
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            names.add(node.name)
        elif isinstance(node, ast.Import | ast.ImportFrom):
            names.update((a.asname or a.name).split(".")[0] for a in node.names)
        elif isinstance(node, ast.arg):
            names.add(node.arg)
    return names


def reuse(codes: list[str]) -> dict[str, Any]:
    """Which executions read names bound by an earlier execution (and not bound in themselves)."""
    earlier: set[str] = set()
    reusing, names, unparsed = [], Counter[str](), 0
    for number, code in enumerate(codes, 1):
        try:
            tree = ast.parse(code)
        except SyntaxError:
            unparsed += 1
            continue
        own = bound_names(tree)
        read = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        carried = (read & earlier) - own - PROVIDED
        if carried:
            reusing.append(number)
            names.update(carried)
        earlier |= own
    return {"executions": len(codes), "unparsed": unparsed, "reusing": reusing,
            "share_reusing": round(len(reusing) / len(codes), 3) if codes else None,
            "names": dict(names.most_common(20))}  # fmt: skip


def source_texts(collection: str) -> list[str]:
    context = build.context_for(collection)
    return [context] if isinstance(context, str) else list(context.values())


def decomposition(sources: list[str], prompts: list[str]) -> dict[str, Any]:
    normal_prompts = [exp013.normal(p) for p in prompts]
    windows = [exp013.normal(s[i : i + WINDOW]) for s in sources for i in range(0, len(s), WINDOW)]
    windows = [w for w in windows if len(w) > 200]
    per_call = [{i for i, w in enumerate(windows) if w in p} for p in normal_prompts]
    with_source = [n for n, hits in enumerate(per_call, 1) if hits]
    covered = set().union(*per_call) if per_call else set()
    disjoint = sum(1 for n, hits in enumerate(per_call) if hits and not hits & set().union(
        *(h for m, h in enumerate(per_call) if m != n)))  # fmt: skip
    return {"calls_with_source": with_source, "coverage": round(len(covered) / len(windows), 4) if windows else None,
            "chunked": len(with_source) >= 2 and disjoint >= 2}  # fmt: skip


def shingles(text: str) -> set[str]:
    words = exp013.normal(text).split()
    return {" ".join(words[i : i + SHINGLE]) for i in range(len(words) - SHINGLE + 1)}


def share_from(answer: str, texts: list[str]) -> float | None:
    mine = shingles(answer)
    if not mine:
        return None
    theirs = set().union(*(shingles(t) for t in texts)) if texts else set()
    return round(len(mine & theirs) / len(mine), 3)


def outcome_class(outcome: str, condition: str) -> str:
    if outcome in ("answered", "FINAL", "FINAL_VAR"):
        return "answered"
    if outcome == "fallback" or outcome == "step limit":
        return "limit reached (fallback answer)" if outcome == "fallback" else "limit reached (no answer)"
    if outcome == "cut short":
        return "cut short (output limit)"
    if "session time limit" in outcome:
        return "time limit"
    return "model or harness error"


def session_summary(
    record: dict[str, Any],
    calls: list[dict[str, Any]],
    question: dict[str, Any],
    web_calls: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    condition = record["condition"]
    context = record["context"]
    answer = record.get("answer") or ""
    entry: dict[str, Any] = {key: record[key] for key in ("id", "model", "condition", "outcome")}
    entry["question"] = record["question_id"]  # the run's own ``question`` field holds the text
    entry["outcome_class"] = outcome_class(record["outcome"], condition)
    entry["answered"] = bool(answer.strip())
    entry["wall_seconds"] = record["wall_seconds"]
    entry["root"] = {
        "responses": len(context),
        "input_tokens": sum(r.get("input_tokens") or 0 for r in context),
        "cached_input_tokens": sum(r.get("cached_input_tokens") or 0 for r in context),
        "output_tokens": sum(r.get("output_tokens") or 0 for r in context),
        "peak_prompt": max((r.get("input_tokens") or 0 for r in context), default=None),
        "truncation": dict(Counter(r.get("truncation") for r in context)),
        "window_reached": [r["response"] for r in context if r.get("window_reached")],
        "output_limit_reached": [r["response"] for r in context if r.get("output_limit_reached")],
    }
    web_shown: list[tuple[int, str]] = []
    if condition in ("A", "C"):
        commands = [(s["number"], c) for s in record["steps"] for c in s["commands"]]
        codes = [c["arguments"].get("code", "") for _, c in commands if c.get("tool") == "python"]
        shown = [(n, c["result"]) for n, c in commands if c.get("tool") not in WEB_TOOLS]
        web_shown = [(n, c["result"]) for n, c in commands if c.get("tool") in WEB_TOOLS]
        own = [s.get("text") or "" for s in record["steps"]]
        skill_read = [n for n, c in commands if "/skills" in json.dumps(c["arguments"])]
        entry["tools"] = {
            "calls": dict(Counter(c.get("tool", "bash") for _, c in commands)),
            "python_statuses": dict(Counter(c.get("status") for _, c in commands if c.get("tool") == "python")),
            "nonzero_exits": sum(1 for _, c in commands if c.get("exit_code") not in (0, None)),
            "skill_first_read": min(skill_read, default=None),
            "kernel_restarts": record.get("kernel_restarts"),
            "code_seconds": record.get("python_seconds"),
        }
        per_execution = Counter(c.get("execution") for c in calls)
    else:
        blocks = [(i["number"], b) for i in record["iterations"] for b in i["blocks"]]
        codes = [b["code"] for _, b in blocks]
        shown = [(n, b["result"][:CUT]) for n, b in blocks]
        own = [i["response"] for i in record["iterations"]]
        entry["tools"] = {
            "blocks": len(blocks),
            "block_statuses": dict(Counter(b["status"] for _, b in blocks)),
            "code_errors": sum(1 for _, b in blocks if b["result"].startswith("Error executing code")),
            "final_var_missing": [i["number"] for i in record["iterations"] if i.get("final_var_missing")],
            "kernel_restarts": record.get("restarts"),
            "code_seconds": record.get("code_seconds"),
        }
        per_execution = Counter(c.get("execution") for c in calls)
    entry["python_reuse"] = reuse(codes)
    prompts = [c.get("prompt") or "" for c in calls]
    replies = [c.get("reply") or "" for c in calls]
    entry["subcalls"] = {
        "calls": len(calls),
        "outcomes": dict(Counter(c["outcome"] for c in calls)),
        "prompt_chars": [c["prompt_chars"] for c in calls],
        "input_tokens": sum(c.get("input_tokens") or 0 for c in calls),
        "output_tokens": sum(c.get("output_tokens") or 0 for c in calls),
        "seconds": round(sum(c.get("seconds") or 0 for c in calls), 1),
        "empty_replies": sum(1 for c in calls if c["outcome"] == "ok" and not (c.get("reply") or "").strip()),
        "most_in_one_execution": max(per_execution.values(), default=0),
    }
    entry["decomposition"] = decomposition(source_texts(question["collection"]), prompts)
    readers = {
        "seen": shown,
        "web": web_shown,
        "read": [(c["response"], c.get("prompt") or "") for c in calls],
        "relayed": [(c["response"], c.get("reply") or "") for c in calls],
        "in_answer": [(0, answer)],
    }
    entry["evidence"] = by_reader(evidence_items(question), readers)
    entry["answer_sources"] = {"from_subcall_replies": share_from(answer, replies),
                               "from_root_responses": share_from(answer, own),
                               "from_web": share_from(answer, [text for _, text in web_shown])}  # fmt: skip
    if condition == "C":
        entry["web"] = web_summary(web_calls or [], web_shown, question)
    return entry


def web_summary(calls: list[dict[str, Any]], shown: list[tuple[int, str]], question: dict[str, Any]) -> dict[str, Any]:
    """Condition C's web use: calls, what was read, refusals, and contamination and injection flags (detected, never
    acted on)."""
    reads = [c for c in calls if c["tool"] == "web_read"]
    domains = Counter(urllib.parse.urlsplit(str(c["details"].get("final_url", ""))).hostname for c in reads
                      if c["outcome"] == "ok")  # fmt: skip
    markers = []
    for marker in question.get("answer_markers", []):
        at = sorted({n for n, text in shown if exp013.normal(marker) in exp013.normal(text)})
        if at:
            markers.append({"marker": marker, "responses": at})
    repository = [c["number"] for c in calls if REPOSITORY in json.dumps(c.get("details", {}).get("results", []))
                  + json.dumps(c.get("details", {}).get("chain", []))]  # fmt: skip
    return {
        "calls": dict(Counter(c["tool"] for c in calls)),
        "search_credits": sum(
            c["details"].get("credits") or 1 for c in calls if c["tool"] == "web_search" and c["outcome"] == "ok"
        ),
        "outcomes": dict(Counter(f"{c['tool']}:{c['outcome']}" for c in calls)),
        "first_call_response": min((c["response"] for c in calls if c.get("response")), default=None),
        "queries": [c["arguments"].get("query") for c in calls if c["tool"] == "web_search"],
        "pages_read": len({c["details"].get("final_url") for c in reads if c["outcome"] == "ok"}),
        "domains": dict(domains.most_common(20)),
        "refusals": [{"call": c["number"], "message": c.get("message")} for c in calls if c["outcome"] != "ok"],
        "answer_markers_on_the_web": markers,
        "our_repository_seen": repository,
        "injection_like_text": [n for n, text in shown if INJECTION.search(text)],
    }


def main() -> None:
    out = HERE / sys.argv[1]
    questions = {q["id"]: q for q in json.loads((HERE / "questions.json").read_text(encoding="utf-8"))["questions"]}
    entries, answers = [], []
    for folder in sorted(p for p in (out / "sessions").iterdir() if p.is_dir() and not p.name.endswith(".partial")):
        record = json.loads((folder / "record.json").read_text(encoding="utf-8"))
        calls = [json.loads(line) for line in (folder / "subcalls.jsonl").read_text(encoding="utf-8").splitlines()]
        web_log = folder / "web" / "calls.jsonl"
        web_calls = (
            [json.loads(x) for x in web_log.read_text(encoding="utf-8").splitlines()] if web_log.exists() else None
        )
        entries.append(session_summary(record, calls, questions[record["question_id"]], web_calls))
        answers.append({"id": record["id"], "question": record["question_id"], "answer": record.get("answer")})
    order = {e["id"]: n for n, e in enumerate(json.loads((out / "plan.json").read_text()))}
    entries.sort(key=lambda e: order[e["id"]])
    (out / "summary.json").write_text(json.dumps(entries, indent=1) + "\n", encoding="utf-8")
    with (out / "answers.jsonl").open("w", encoding="utf-8") as log:
        for answer in answers:
            log.write(json.dumps(answer, ensure_ascii=False) + "\n")
    print(f"{len(entries)} sessions summarised")


if __name__ == "__main__":
    main()
