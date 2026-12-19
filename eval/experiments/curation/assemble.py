"""Offline experiment: deterministic context assembly in place of condensation, on the recorded curations.

    uv run python eval/experiments/curation/assemble.py [--views DIR]

**What it uses:** every successful curation recorded in the repository's exported sessions (31). For each, the
curator's own selection (its ``references``) and budget, and the event log as it stood when the curation was made
(rebuilt with production code: ``event_log``, read-only).

**What it builds:** the view deterministic assembly would have given the investigator. No model is called.

- **Retention:** selected events verbatim, in their readable form (what ``read_event`` shows in text mode: the event's
  key, kind, for a tool result its call, then its content).
- **Priority:** selection is binary, so the most recent selected events first. An event that does not fit is
  skipped, and older ones may still be kept ("greedy by recency").
- **Order:** kept events are shown in log order.
- **The directory:** every selected event not kept, one line each, with its key, kind, call, size, the FEU keys it
  shows and its first line, plus how to read it.
- **The room:** the view must fit the room the harness gave the curated history (the recorded ``budget`` plus the
  presentation the budget was net of). It is measured as the harness measures (characters / 4, times the session's
  calibration, recovered from the recorded ``selected_tokens``).

**What it compares**, against the recorded curated history (the current output):
- size and budget compliance;
- ``[S#]`` keys kept;
- the scenario's required evidence rows kept (single-table only: a payment ID with its amount in one table row);
- whether each kept row is still associated with its FEU key;
- events kept and omitted;
- directory size, and whether it names the event and FEU of each omitted required row.

**Variants**, for the design questions: JSON (stored) form instead of readable; strict recency (stop at the first
event that does not fit); duplicates kept once.

Writes ``assembly/results.json`` and, with ``--views``, every view to that directory.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from yada.agent.curation import present
from yada.agent.eventlog import EventLog, LogEvent, event_log
from yada.agent.events import from_json
from yada.units import approximate_tokens

HERE = Path(__file__).resolve().parent
EVAL = HERE.parents[1]
SINGLE = EVAL / "experiments" / "single-table"
SESSIONS = [
    *sorted((SINGLE / "runs" / "run-001" / "sessions").glob("*/S*/session.json")),
    *sorted((SINGLE / "runs" / "run-002").glob("*/sessions/*/S*/session.json")),
    EVAL / "corpus/benchmark/results/ctx-workflow-multiturn-qwen36-32k/session.json",
    EVAL / "corpus/benchmark/results/ctx-workflow-w3-qwen36-32k/W3/session.json",
    EVAL / "experiments/table-raw-baseline/runs/expansion-001/analyser/A/raw/C-01/session.json",
    EVAL / "experiments/table-raw-baseline/runs/bert/run-002-qwen3.6/analyser/base/R01/session.json",
]
PAYMENT = re.compile(r"PAY-\d{5}")
SKEY = re.compile(r"\[(S\d+)(?:,\s*(S\d+))*\]|\b(S\d+)\b")
HEADER = (
    "[Curated history: the relevant earlier events, verbatim, in their original order. Relevant events that could not "
    "be kept are listed in the directory at the end; every event of the session remains available in full.]"
)
DIRECTORY_HEAD = (
    "Directory of relevant events not shown above ({n}). Each is kept whole: read_event with its key returns it "
    "(offset and chars read part of it); list_events and search_events find any other event."
)
FIRST_LINE = 160


# --- the log as it stood ---------------------------------------------------------------------------------------


def turns_of(session: dict[str, Any]) -> list[list[dict[str, Any]]]:
    if "turns" in session:
        return [t["events"] for t in session["turns"]]
    return [session["events"]]


@dataclass
class Case:
    name: str
    session: Path
    index: int  # the curated event's position in the flattened log
    curated: dict[str, Any]
    log: list[LogEvent]
    elog: EventLog
    variant: str | None  # r1000 / r200, for single-table sessions
    scenario: str | None


def cases() -> list[Case]:
    found = []
    for path in SESSIONS:
        session = json.loads(path.read_text())
        turns = turns_of(session)
        flat = [(t, e) for t, events in enumerate(turns) for e in events]
        variant = scenario = None
        if SINGLE in path.parents:
            variant, scenario = path.parent.parent.name, path.parent.name
        rel = path.relative_to(EVAL).as_posix().replace("/session.json", "").replace("/sessions", "")
        for i, (_, e) in enumerate(flat):
            if e["type"] != "curated":
                continue
            before: list[list[Any]] = [[] for _ in turns]
            for t, earlier in flat[:i]:
                before[t].append(from_json(earlier))
            elog = event_log([b for b in before if b])
            found.append(Case(f"{rel}#{i}", path, i, e, elog.events, elog, variant, scenario))
    return found


# --- single-table evidence ---------------------------------------------------------------------------------------


def records(variant: str) -> dict[str, str]:
    with open(SINGLE / "data" / variant / "records.csv", newline="") as f:
        return {r["Payment ID"]: f"{float(r['Amount (£)']):,.2f}" for r in csv.DictReader(f)}


def unit_rows(variant: str, amounts: dict[str, str]) -> dict[str, set[str]]:
    """Each production unit (FEU) of the register, and the payment rows it holds."""
    db = SINGLE / "runs" / "run-001" / "libraries" / variant / "yada.db"
    with sqlite3.connect(f"file:{db}?mode=ro&immutable=1", uri=True) as conn:
        units = conn.execute("select id, text from units").fetchall()
    held = {}
    for uid, text in units:
        segs = re.split(r"<tr[ >]", text) if "<tr" in text else text.splitlines()
        held[uid] = {i for s in segs for i in PAYMENT.findall(s) if i in amounts and amounts[i] in s}
    return held


def required(variant: str, scenario: str) -> list[str]:
    truth = json.loads((SINGLE / "data" / variant / "ground_truth.json").read_text())
    s = next(x for x in truth["scenarios"] if x["id"] == scenario)
    return sorted({e for c in s["components"] for rc in c["required_claims"] for e in rc["evidence"]})


def rows_in(text: str, amounts: dict[str, str]) -> set[str]:
    """Payment rows a text shows: an ID with its amount in one table row (or, without rows, one line)."""
    text = text.replace('\\"', '"')
    segs = re.split(r"<w:tr[ >]", text) if "<w:tr" in text else re.split(r"<tr[ >]", text) if "<tr" in text else None
    if segs is None:
        segs = text.splitlines()
    return {i for s in segs for i in PAYMENT.findall(s) if i in amounts and amounts[i] in s}


def skey_units(log: list[LogEvent]) -> dict[str, str]:
    """Each FEU key the session assigned, and the unit it names (from the tool results' recorded key changes)."""
    keys = {}
    for e in log:
        changes = getattr(e.event, "changes", None)
        for ref in getattr(changes, "refs", ()) or ():
            if getattr(ref, "kind", None) == "S" and getattr(ref, "entity", None) == "unit":
                keys[ref.key] = ref.id
    return keys


def skeys(text: str) -> set[str]:
    return set(re.findall(r"\bS\d+\b", " ".join(re.findall(r"\[[^\]]*\]", text))))


# --- the assembly ----------------------------------------------------------------------------------------------


def text_of(case: Case, e: LogEvent, resolve: bool = False) -> str:
    """An event's readable text; with ``resolve``, a ``read_event`` result as the characters it showed (production
    ``EventLog.part``) instead of the pointer the log stores."""
    read = getattr(e.event, "read", None)
    if resolve and read is not None and read.event in case.elog.by_key:
        return case.elog.part(read)
    return e.text


def render(case: Case, e: LogEvent, form: str, resolve: bool = False) -> str:
    if form == "json":
        return f"[{e.key}] {e.source}"
    head = f"[{e.key}] {e.kind}" + (f" · {e.title}" if e.title else "")
    text = text_of(case, e, resolve)
    return f"{head}\n{text}" if text else head


def directory_line(e: LogEvent, duplicate_of: str | None = None) -> str:
    keys = sorted(skeys(e.text), key=lambda k: int(k[1:]))
    shown = ", ".join(keys[:12]) + (f" +{len(keys) - 12} more" if len(keys) > 12 else "")
    first = e.text.split("\n", 1)[0] if e.text else ""
    first = first if len(first) <= FIRST_LINE else first[: FIRST_LINE - 1] + "…"
    parts = [e.key, e.kind]
    if e.title:
        parts.append(e.title)
    parts.append(f"{len(e.text):,} characters")
    if keys:
        parts.append(f"FEUs {shown}")
    if duplicate_of:
        parts.append(f"same content as {duplicate_of}")
    elif first and e.kind == "tool_finished":
        parts.append(first)  # a result's first line: what it is (the tool's own header)
    elif first:
        parts.append(f"begins: {first}")
    return "- " + " · ".join(parts)


def assemble(
    case: Case, form: str = "text", strict: bool = False, dedup: bool = False, resolve: bool = False
) -> dict[str, Any]:
    by_key = {e.key: e for e in case.log}
    selected = [by_key[r] for r in case.curated["references"] if r in by_key]
    selected.sort(key=lambda e: e.number)
    content = "\n\n".join(e.source for e in selected)
    calibration = case.curated["selected_tokens"] / max(1, approximate_tokens(content))

    def measure(text: str) -> int:
        return round(approximate_tokens(text) * calibration)

    room = case.curated["budget"] + measure(present("", case.curated["references"]))
    duplicate_of: dict[str, str] = {}
    if dedup:
        latest: dict[str, str] = {}
        for e in reversed(selected):
            if e.kind == "tool_finished" and e.text:
                if e.text in latest:
                    duplicate_of[e.key] = latest[e.text]
                else:
                    latest[e.text] = e.key
    candidates = [e for e in reversed(selected) if e.key not in duplicate_of]  # most recent first

    def view(kept: list[LogEvent]) -> str:
        kept_keys = {e.key for e in kept}
        omitted = [e for e in selected if e.key not in kept_keys]
        body = "\n\n".join(render(case, e, form, resolve) for e in sorted(kept, key=lambda e: e.number))
        parts = [HEADER, body] if body else [HEADER]
        if omitted:
            lines = [directory_line(e, duplicate_of.get(e.key)) for e in omitted]
            parts.append(DIRECTORY_HEAD.format(n=len(omitted)) + "\n" + "\n".join(lines))
        return "\n\n".join(parts)

    kept: list[LogEvent] = []
    skipped_oversized: list[str] = []
    for e in candidates:
        trial = view([*kept, e])
        if measure(trial) <= room:
            kept.append(e)
        else:
            skipped_oversized.append(e.key)
            if strict:
                break
    text = view(kept)
    kept_keys = {e.key for e in kept}
    omitted = [e for e in selected if e.key not in kept_keys]
    directory = text.split(DIRECTORY_HEAD.split("(")[0], 1)[1] if omitted else ""
    return {
        "text": text,
        "tokens": measure(text),
        "room": room,
        "fits": measure(text) <= room,
        "kept": [e.key for e in sorted(kept, key=lambda e: e.number)],
        "omitted": [e.key for e in omitted],
        "omitted_kinds": {k: sum(e.kind == k for e in omitted) for k in {e.kind for e in omitted}},
        "directory_tokens": measure(directory) if directory else 0,
        "directory_lines": len(omitted),
        "duplicates": len(duplicate_of),
        "skipped_but_older_kept": [
            k for k in skipped_oversized if any(by_key[x].number < by_key[k].number for x in kept_keys)
        ],
        "selected_tokens": case.curated["selected_tokens"],
        "calibration": round(calibration, 3),
        "orphaned_results": sum(
            1
            for e in kept
            if e.kind == "tool_finished"
            and not any(x.kind == "model_responded" and x.number < e.number and e.number - x.number <= 4 for x in kept)
        ),
    }


# --- the comparison ----------------------------------------------------------------------------------------------


def measure_view(
    case: Case, text: str, kept_events: list[str] | None, ev: dict[str, Any], resolve: bool = False
) -> dict[str, Any]:
    by_key = {e.key: e for e in case.log}
    selected = [by_key[r] for r in case.curated["references"] if r in by_key]
    sel_keys = set().union(*(skeys(e.text) for e in selected)) if selected else set()
    out: dict[str, Any] = {"skeys_selected": len(sel_keys), "skeys_kept": len(skeys(text) & sel_keys)}
    if ev:
        amounts, held, req = ev["amounts"], ev["held"], ev["required"]
        key_unit = skey_units(case.log)
        unit_of_row = {r: u for u, rows in held.items() for r in rows}
        results = [e for e in selected if e.kind == "tool_finished"]
        available = (
            set().union(*(rows_in(text_of(case, e, resolve), amounts) for e in results)) & set(req)
            if results
            else set()
        )
        if kept_events is None:  # the condensed history: rows anywhere in it, keys anywhere in it
            kept_rows = rows_in(text, amounts) & set(req)
            keys_here = skeys(text)
            assoc = {r for r in kept_rows if any(key_unit.get(k) == unit_of_row.get(r) for k in keys_here)}
        else:  # verbatim: rows and keys within the same kept tool result (a model message's mention is not evidence)
            kept_rows, assoc = set(), set()
            for k in kept_events:
                e = by_key[k]
                if e.kind != "tool_finished":
                    continue
                shown = text_of(case, e, resolve)
                rows = rows_in(shown, amounts) & set(req)
                kept_rows |= rows
                keys_here = skeys(shown)
                assoc |= {r for r in rows if any(key_unit.get(x) == unit_of_row.get(r) for x in keys_here)}
        out |= {
            "rows_required": len(req),
            "rows_available": len(available),
            "rows_kept": len(kept_rows & available),
            "rows_associated": len(assoc & available),
        }
        if kept_events is not None:
            omitted_rows = available - kept_rows
            directory = (
                text.split("Directory of relevant events not shown", 1)[1] if "Directory of relevant" in text else ""
            )
            located = 0
            for r in omitted_rows:
                unit = unit_of_row.get(r)
                key = next((k for k, u in key_unit.items() if u == unit), None)
                if key and re.search(rf"\b{key}\b", directory):
                    located += 1
            out |= {"omitted_rows": len(omitted_rows), "omitted_rows_located_by_feu": located}
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--views", type=Path)
    options = parser.parse_args()
    evidence_cache: dict[str, Any] = {}
    results = []
    for case in cases():
        ev: dict[str, Any] = {}
        if case.variant:
            if case.variant not in evidence_cache:
                amounts = records(case.variant)
                evidence_cache[case.variant] = (amounts, unit_rows(case.variant, amounts))
            amounts, held = evidence_cache[case.variant]
            ev = {"amounts": amounts, "held": held, "required": required(case.variant, case.scenario)}
        proposed = assemble(case)
        current_text = present(case.curated["history"], case.curated["references"])
        row = {
            "case": case.name,
            "curator": case.curated.get("model"),
            "budget": case.curated["budget"],
            "room": proposed["room"],
            "selected_tokens": case.curated["selected_tokens"],
            "events_selected": len(case.curated["references"]),
            "current": {
                "tokens": round(approximate_tokens(current_text) * proposed["calibration"]),
                "condensed": case.curated["condensed"],
                **measure_view(case, current_text, None, ev),
            },
            "proposed": {k: v for k, v in proposed.items() if k not in ("text",)}
            | measure_view(case, proposed["text"], proposed["kept"], ev),
            "variants": {
                "json_form": {k: assemble(case, form="json")[k] for k in ("tokens", "kept", "omitted")},
                "strict_recency": {k: assemble(case, strict=True)[k] for k in ("tokens", "kept", "omitted")},
                "dedup": {k: assemble(case, dedup=True)[k] for k in ("tokens", "kept", "omitted", "duplicates")},
                "resolved_reads": (
                    lambda v: (
                        {k: v[k] for k in ("tokens", "kept", "omitted")}
                        | measure_view(case, v["text"], v["kept"], ev, resolve=True)
                    )
                )(assemble(case, resolve=True)),
            },
        }
        for name in ("json_form", "strict_recency", "dedup", "resolved_reads"):
            v = row["variants"][name]
            v["kept"], v["omitted"] = len(v["kept"]), len(v["omitted"])
        results.append(row)
        if options.views:
            options.views.mkdir(parents=True, exist_ok=True)
            stem = re.sub(r"[^A-Za-z0-9#-]+", "_", case.name)
            (options.views / f"{stem}.current.txt").write_text(current_text)
            (options.views / f"{stem}.proposed.txt").write_text(proposed["text"])
    out = HERE / "assembly"
    out.mkdir(exist_ok=True)
    (out / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(results)} curations")


if __name__ == "__main__":
    sys.exit(main())
