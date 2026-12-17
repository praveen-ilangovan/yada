"""repeat-001: the measures of CRITERIA.md, from the unsealed key, the judge's verdicts and the session records.

    uv run python eval/experiments/table-raw-baseline/runs/bert/repeat-001/analyse.py

Writes ``analysis.json`` and prints the tables. Failure patterns are coded by hand afterwards (``FAILURES.md``); this
script gives each non-correct answer's judge reason and reading facts to code from.
"""

import json
import math
import statistics
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
BERT = HERE.parent
RUNS = {"Q-orig": "run-001", "Q-new": "run-002-qwen3.6", "G-new": "run-002-gemma4"}
CONDITIONS = ("base", "raw")
SCORE = {"correct": 1.0, "partial": 0.5, "wrong": 0.0, "not_found": 0.0}
READING = {"read_section", "read_page", "read_document", "read_event", "list_blocks"}
CONTEXT_READING = {"read_section", "read_page", "read_document"}


def load(path: Path) -> Any:
    return json.loads(path.read_text())


def session_facts(folder: Path, gold: list[str]) -> dict[str, Any]:
    s = load(folder / "session.json")
    processes = load(folder / "process.json")
    captions = {t: f"Table {t[1:]}:" for t in gold}
    first: tuple[int, str] | None = None
    shown_by: set[str] = set()
    for i, call in enumerate(s.get("tool_calls") or [], start=1):
        result = call.get("result") or ""
        if any(c in result for c in captions.values()):
            shown_by.add(call["name"])
            first = first or (i, call["name"])
    tokens = (s.get("tokens") or {}).get("model") or {}
    curator = (s.get("tokens") or {}).get("curator") or {}
    read = bool(shown_by & READING)
    return {
        "outcome": s.get("outcome"),
        "validation": s.get("validation"),
        "seconds": round(sum(p["seconds"] for p in processes), 1),
        "processes": len(processes),
        "model_calls": s.get("model_calls"),
        "tool_calls": len(s.get("tool_calls") or []),
        "failed_tool_calls": sum(bool(c.get("failed")) for c in s.get("tool_calls") or []),
        "tools": [c["name"] for c in s.get("tool_calls") or []],
        "tokens_in": tokens.get("input"),
        "tokens_cached": tokens.get("cached"),
        "tokens_out": tokens.get("output"),
        "curated": curator.get("input") is not None,
        "gold_first_shown": list(first) if first else None,
        "gold_shown_by": sorted(shown_by),
        "read_gold": read,
        "read_gold_in_context": bool(shown_by & CONTEXT_READING),
        "search_only": bool(shown_by) and not read,
        "model": s.get("model"),
    }


def sign_test(worse: int, better: int) -> float | None:
    n = worse + better
    if n == 0:
        return None
    k = min(worse, better)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2**n)


def main() -> None:
    key = load(HERE / "judging" / "key.json")
    verdicts = load(HERE / "judging" / "verdicts.json")["answers"]
    questions = [q for q in load(BERT / "run-001" / "judging" / "packet.json")["questions"] if q["gold"]]
    gold = {q["id"]: q["gold"] for q in questions}
    run_label = {v: k for k, v in RUNS.items()}
    rows: dict[str, dict[str, dict[str, Any]]] = {}
    for answer_id, k in key.items():
        v = verdicts[answer_id]
        label = run_label[k["run"]]
        facts = session_facts(BERT / k["run"] / "analyser" / k["condition"] / k["question"], gold[k["question"]])
        rows.setdefault(f"{label}/{k['condition']}", {})[k["question"]] = {
            "answer_id": answer_id,
            "verdict": v["verdict"],
            "score": SCORE[v["verdict"]],
            "evidence_ok": v.get("evidence_ok"),
            "reason": v.get("reason"),
            **facts,
        }
    ids = [q["id"] for q in questions]
    summary: dict[str, Any] = {}
    for label in RUNS:
        for condition in CONDITIONS:
            r = rows[f"{label}/{condition}"]
            counts = {name: sum(x["verdict"] == name for x in r.values()) for name in SCORE}

            def total(field: str, r: dict = r) -> int:
                return sum(x[field] or 0 for x in r.values())

            summary[f"{label}/{condition}"] = {
                "counts": counts,
                "mean_score": round(statistics.mean(x["score"] for x in r.values()), 3),
                "seconds": round(total("seconds")),
                "seconds_median": statistics.median(x["seconds"] for x in r.values()),
                "tokens_in": total("tokens_in"),
                "tokens_cached": total("tokens_cached"),
                "tokens_out": total("tokens_out"),
                "model_calls": total("model_calls"),
                "tool_calls": total("tool_calls"),
                "tool_calls_mean": round(total("tool_calls") / len(r), 2),
                "failed_tool_calls": total("failed_tool_calls"),
                "resumes": sum(x["processes"] - 1 for x in r.values()),
                "curated": sum(x["curated"] for x in r.values()),
                "gold_shown": sum(bool(x["gold_first_shown"]) for x in r.values()),
                "gold_first_call_median": statistics.median(
                    x["gold_first_shown"][0] for x in r.values() if x["gold_first_shown"]
                ),
                "read_gold": sum(x["read_gold"] for x in r.values()),
                "read_gold_in_context": sum(x["read_gold_in_context"] for x in r.values()),
                "search_only": sum(x["search_only"] for x in r.values()),
                "noncorrect_search_only": sum(x["search_only"] and x["verdict"] != "correct" for x in r.values()),
                "outcomes": sorted({x["outcome"] for x in r.values()}),
                "models": sorted({x["model"] for x in r.values()}),
            }
        base, raw = rows[f"{label}/base"], rows[f"{label}/raw"]
        diffs = {q: raw[q]["score"] - base[q]["score"] for q in ids}
        worse, better = sum(d < 0 for d in diffs.values()), sum(d > 0 for d in diffs.values())
        summary[f"{label}/raw-base"] = {
            "mean_difference": round(statistics.mean(diffs.values()), 3),
            "raw_worse": worse,
            "equal": sum(d == 0 for d in diffs.values()),
            "raw_better": better,
            "sign_test_p": sign_test(worse, better),
            "per_question": diffs,
        }
    original = load(BERT / "run-001" / "judgements.json")["judgements"]
    agreement = {
        f"{c}/{q}": (original[c][q]["verdict"], rows[f"Q-orig/{c}"][q]["verdict"]) for c in CONDITIONS for q in ids
    }
    summary["judge_stability"] = {
        "agree": sum(a == b for a, b in agreement.values()),
        "of": len(agreement),
        "disagreements": {k: v for k, v in agreement.items() if v[0] != v[1]},
    }
    (HERE / "analysis.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
