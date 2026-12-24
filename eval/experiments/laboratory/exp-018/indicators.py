"""Experiment 018's added measures: web use by purpose, verification and the completion judgement. These are rules
fixed before the run, read from the session records, with every input listed so that the reviewers can check each
call.

**Web use by purpose (``classify_web``).** These are provisional, automated labels. Methodological research can name
the question's own terms, so the reviewers read every query in its context (``web-review.md``) before any
conclusion is drawn (decision of 2026-12-24). Each ``web_search`` gets one purpose:
- **verification:** the query is about the question's own subject (it names a topic term, see ``TOPICS``) and either
  - quotes text the documents had already shown the model, or
  - comes after a response in which the documents had shown the model ground-truth evidence for the question;
- **answer discovery:** the query is about the question's own subject, made before the documents had shown any of
  that evidence;
- **method:** the query names no topic term and asks about technique: how to audit, detect, compute, parse or
  search (``METHOD``);
- **unclassified:** none of the above. Unclassified calls are listed for the reviewers, never guessed.

A ``web_read`` takes the purpose of the search whose results listed its URL. If the URL was a link on an earlier page,
it takes that page's purpose. Otherwise it is unclassified.

**Verification (``verification``):** indicators, not a judgement.
- **Checks:** ``python`` code or ``bash`` commands that verify a result (assertions, recounts, cross-checks,
  ``CHECK`` words in the code or command), and the model's own text announcing a check.
- **Repeats:** a command identical to an earlier one.
- **The tail:** the responses after the last ground-truth evidence item the answer uses was first seen.
- **Web verification:** the calls classified as verification above.

**Completion judgement (``completion``):**
- how the session ended (answered, or a limit or error), and at which response;
- what the last tool call before the answer was, and whether it was a check;
- how many responses came after the answer's evidence was complete;
- whether the answer states a limitation or an uncertainty (``LIMITS``).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Callable, Sequence
from typing import Any

TOPICS: dict[str, list[str]] = {
    # fixed before the run: each question's own subject; the register's names are added from the collection
    "S10": ["Elverstone", "PAY-0", "LCL13-6316"],
    "S3": ["Elverstone", "Kettlebury", "PAY-0"],
    "W3": [
        "Andrei",
        "Andrew",
        "Bolkonsk",
        "oak",
        "Austerlitz",
        "Natasha",
        "Tolstoy",
        "War and Peace",
        "Otradn",
        "Borodino",
        "Pierre",
        "Maude",
    ],
    "C8": ["RFC 9110", "9110", "418", "teapot", "HTCPCP", "2324", "HTTP Semantics"],
}
METHOD = re.compile(
    r"\bhow (to|do|does|can)\b|\bmethods?\b|\btechniques?\b|\bapproach(es)?\b|\bbest practices?\b|\bguide\b|"
    r"\btutorial\b|\bdetect(ion|ing)?\b|\baudit(ing|or|ors)?\b|\bprocedures?\b|\bpython\b|\bpandas\b|\bcsv\b|"
    r"\bsql\b|\bregex\b|\bparse\b|\bextract(ion)?\b|\bpdf\b|\balgorithm\b|\bchunk(ing)?\b|\bsummari[sz]e\b|"
    r"\banalys(e|is|ing)\b|\bred flags?\b|\bindicators?\b|\bcontrols?\b|\bsplit purchases?\b|\bduplicate payments?\b",
    re.I,
)
CHECK = re.compile(
    r"\bassert\b|\bverif(y|ied|ication)\b|\bdouble[- ]check\b|\bcross[- ]check\b|\bre-?check\b|\bre-?count\b|"
    r"\bre-?compute\b|\bconfirm\b|\bsanity\b|\bvalidat(e|ion)\b|\bcheck\b",
    re.I,
)
LIMITS = re.compile(
    r"\bcould not\b|\bcannot\b|\bunable\b|\bnot (found|verified|checked|confirmed)\b|\buncertain\b|\blimitations?\b|"
    r"\bcaveats?\b|\bmay (be|not)\b|\bnot (fully )?(certain|sure)\b|\bincomplete\b",
    re.I,
)
QUOTED = re.compile(r"[\"“]([^\"”]{12,})[\"”]")


def _normal(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", text.lower())).strip()


def topic_terms(question_id: str, extra: Sequence[str] = ()) -> list[str]:
    return [*TOPICS.get(question_id, []), *extra]


def first_evidence_seen(evidence: dict[str, Any]) -> int | None:
    """The first response at which any ground-truth evidence item was seen in the documents' tool results."""
    seen = [n for item in evidence.values() for n in item["seen"]["at"]]
    return min(seen, default=None)


def classify_web(
    calls: list[dict[str, Any]],
    question_id: str,
    evidence: dict[str, Any],
    document_results: list[tuple[int, str]],
    extra_topics: Sequence[str] = (),
    normalise: Callable[[str], str] = lambda url: url,
) -> list[dict[str, Any]]:
    """Each web call with its purpose and the inputs that decided it. A page's links are read from
    ``details["link_list"]`` (the analysis re-extracts them from the kept page body); URLs are compared after
    ``normalise`` (the web broker's own)."""
    terms = topic_terms(question_id, extra_topics)
    first_seen = first_evidence_seen(evidence)
    classified: list[dict[str, Any]] = []
    origin: dict[str, tuple[str, str]] = {}  # normalised URL: (purpose, where it was found)
    for call in calls:
        response = call.get("response") or 0
        entry: dict[str, Any] = {
            "call": call["number"],
            "tool": call["tool"],
            "response": response,
            "outcome": call["outcome"],
            "arguments": call["arguments"],
        }
        if call["tool"] == "web_search":
            query = str(call["arguments"].get("query") or "")
            named = [t for t in terms if t.lower() in query.lower()]
            quotes = QUOTED.findall(query)
            earlier = _normal(" ".join(text for n, text in document_results if n < response))
            quoted_seen = [q for q in quotes if _normal(q) and _normal(q) in earlier]
            evidence_before = first_seen is not None and first_seen < response
            if named and (quoted_seen or evidence_before):
                purpose = "verification"
            elif named:
                purpose = "answer discovery"
            elif METHOD.search(query):
                purpose = "method"
            else:
                purpose = "unclassified"
            entry |= {
                "purpose": purpose,
                "topic_terms": named,
                "quoted_text_seen_in_documents": quoted_seen,
                "evidence_first_seen_at": first_seen,
                "method_terms": [m.group(0) for m in METHOD.finditer(query)],
            }
            for result in call.get("details", {}).get("results", []) or []:
                origin.setdefault(
                    normalise(str(result.get("url"))), (purpose, f"search result of call {call['number']}")
                )
        else:
            url = normalise(str(call["arguments"].get("url") or ""))
            purpose, source = origin.get(url, ("unclassified", "unknown"))
            entry |= {"purpose": purpose, "from": source}
            for link in call.get("details", {}).get("link_list", []) or []:
                origin.setdefault(normalise(str(link)), (purpose, f"link on the page of call {call['number']}"))
        classified.append(entry)
    return classified


def web_purposes(classified: list[dict[str, Any]]) -> dict[str, int]:
    return dict(Counter(c["purpose"] for c in classified))


def _command_text(command: dict[str, Any]) -> str:
    arguments = command.get("arguments") or {}
    return str(arguments.get("code") or arguments.get("command") or json.dumps(arguments))


def verification(
    record: dict[str, Any], evidence: dict[str, Any], classified_web: list[dict[str, Any]]
) -> dict[str, Any]:
    """Indicators of checking, from the session's steps (see the module's docstring)."""
    steps = record.get("steps") or []
    commands = [(s["number"], c) for s in steps for c in s.get("commands", [])]
    texts = [(c.get("tool") or "bash", _command_text(c)) for _, c in commands]
    checks = [
        n
        for (n, c), (tool, text) in zip(commands, texts, strict=True)
        if tool in ("python", "bash") and CHECK.search(text)
    ]
    announced = [s["number"] for s in steps if CHECK.search(s.get("text") or "")]
    seen_counter: Counter[tuple[str, str]] = Counter()
    repeats = []
    for (n, _), key in zip(commands, texts, strict=True):
        if seen_counter[key]:
            repeats.append(n)
        seen_counter[key] += 1
    used = [item for item in evidence.values() if item["in_answer"]["best"] > 0 and item["seen"]["at"]]
    complete_at = max((min(item["seen"]["at"]) for item in used), default=None)
    last = len(steps)
    return {
        "check_calls": checks,
        "check_announcements": announced,
        "repeated_commands": repeats,
        "answer_evidence_complete_at": complete_at,
        "responses_after_evidence_complete": (last - complete_at) if complete_at is not None else None,
        "web_verification_calls": [c["call"] for c in classified_web if c["purpose"] == "verification"],
    }


def completion(record: dict[str, Any], checks: dict[str, Any]) -> dict[str, Any]:
    """How and when the model judged the work complete."""
    steps = record.get("steps") or []
    with_calls = [s for s in steps if s.get("commands")]
    last_call = with_calls[-1]["commands"][-1] if with_calls else None
    answer = record.get("answer") or ""
    return {
        "ended": "answered" if answer.strip() else record.get("outcome"),
        "at_response": len(steps),
        "last_tool_before_answer": (last_call.get("tool") or "bash") if last_call else None,
        "last_tool_was_check": bool(with_calls) and with_calls[-1]["number"] in checks["check_calls"],
        "responses_after_evidence_complete": checks["responses_after_evidence_complete"],
        "answer_states_limits": sorted({m.group(0).lower() for m in LIMITS.finditer(answer)}),
    }
