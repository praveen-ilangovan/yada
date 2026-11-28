"""The final answer: how the model submits it, and how it is validated.

The model keeps all its tools until it decides it is done, then calls the ``submit_answer`` tool
(``SPEC``, handled by the harness, not the toolbox) with its answer as structured arguments (``SCHEMA``):

- ``status``: ``answered``, or ``not_found`` when the documents do not answer the question;
- ``answer``: the complete answer in prose. It is kept exactly as given: never scanned or changed;
- ``findings``: each thing established, as its ``text`` with the FEU or block keys (``S#``) supporting it, if any.

The answer's evidence is its findings' citations: there is no other list of them. Findings and citations are
needed only where the answer has them. ``validate`` checks each finding's keys against the session's: every
key must name an FEU or a block shown in the session (a section or document key is not evidence).
Nothing is added or repaired: what the model gave is kept as it gave it (keys written ``[S3]`` or ``【S3】``
are read as ``S3``), and what does not check out is reported as a problem. Validation checks that the cited
evidence exists and was shown, not that it supports the findings.

A submission that is no answer at all (``usable`` false) is always refused; one whose citations do not
check out is refused once, and accepted with its problems recorded if it is submitted again so. A refusal
is the tool call's result (``rejection``), an error stating what did not check out: the model goes on with its
tools, and can submit again, as the tool's usage says.
"""

import json
from dataclasses import dataclass, replace
from typing import Any

from yada.agent.events import Finding, Outcome
from yada.agent.refs import References, RefKind
from yada.llm import ToolSpec

SUBMIT = "submit_answer"

_KEYS = {"type": "array", "items": {"type": "string", "pattern": "^S[0-9]+$"}}
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "status": {
            "type": "string",
            "enum": ["answered", "not_found"],
            "description": "answered, or not_found if the documents do not answer the question.",
        },
        "answer": {
            "type": "string",
            "description": "The complete answer in prose: concise; say where sources disagree or are incomplete.",
        },
        "findings": {
            "type": "array",
            "description": "Optional: each thing you established, as an object with 'text' and, if any support "
            "it, 'citations'.",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "What you established."},
                    "citations": {
                        **_KEYS,
                        "description": "Optional: the FEU or block keys (S#) supporting it, as a list.",
                    },
                },
                "required": ["text"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["status", "answer"],
    "additionalProperties": False,
}

SPEC = ToolSpec(
    SUBMIT,
    "Submits your final answer to the turn's question: its status, the answer in prose, and the findings it rests "
    "on, each with the FEUs or blocks (S#) supporting it. An answer is given only with this tool.\n\n"
    "Use it: when you have investigated enough to answer, or to report that the documents do not answer the "
    "question (not_found: findings may record what you checked); a reply without a tool call is not an answer. "
    "Until you submit, you keep all your tools. A "
    "submission is checked: one that is no answer is always refused; one whose citations do not check out (keys "
    "never shown, or not of an FEU or block) is refused once, then accepted with its problems recorded if submitted "
    "again unchanged. After a refusal you can correct it, investigating further if need be, and submit again.\n\n"
    "Returns: if accepted, nothing: the turn ends with it; if refused, an error listing what did not check out.",
    SCHEMA,
)
NO_SUBMISSION = """You replied without calling a tool. If you have investigated enough, submit your answer \
with submit_answer; otherwise continue investigating with your tools."""
"""What logs before finalisation (``Corrected``) told the model after a reply without a tool call."""
FINALISE = """Your reply was not submitted: an answer is given only with submit_answer. Submit your answer now \
with submit_answer, the only tool available at this step: its answer and findings with the FEU or block keys (S#) \
supporting them, or status not_found. If it does not check out, you will be told why and can investigate further \
with all your tools."""
"""What the model is told when a reply without a tool call starts finalisation (``Finalising``)."""
ONLY_SUBMIT = """error: {name} is not available while finalising: only submit_answer is (it was not run)"""
"""The result of any other tool called while finalising (it is not run)."""


_STATUS = {"answered": Outcome.ANSWERED, "not_found": Outcome.NOT_FOUND}


@dataclass(frozen=True, slots=True)
class FinalAnswer:
    """The final answer as given (the answer's text exactly; finding keys normalised; nothing added), and what did
    not validate."""

    outcome: Outcome
    answer: str
    findings: tuple[Finding, ...]
    problems: tuple[str, ...]
    usable: bool = True
    """Whether it is an answer at all: a complete JSON object with a valid status and a non-empty answer.
    An unusable response (empty, not JSON, cut off) is never accepted as the turn's answer."""


def validate(content: str, cut_off: bool, refs: References) -> FinalAnswer:
    """``content``, the model's final response, read and checked against the session's keys ``refs``.
    ``cut_off``: the response stopped at the output limit."""
    problems: list[str] = []
    if cut_off:
        problems.append("the response was cut off at the output limit")
    try:
        data = json.loads(content)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        problems.append("the response is not a JSON object")
        return FinalAnswer(Outcome.ANSWERED, content, (), tuple(problems), usable=False)

    status = data.get("status")
    outcome = _STATUS.get(status) if isinstance(status, str) else None
    if outcome is None:
        problems.append('"status" must be "answered" or "not_found"')
    answer = data.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        problems.append('"answer" must be non-empty text')
        answer = answer if isinstance(answer, str) else ""
    findings: list[Finding] = []
    raw_findings = data.get("findings", [])
    if not isinstance(raw_findings, list):
        problems.append('"findings" must be a list')
        raw_findings = []
    for number, raw in enumerate(raw_findings, start=1):
        text = raw.get("text") if isinstance(raw, dict) else None
        if not isinstance(text, str) or not text.strip():
            problems.append(f"finding {number} has no text")
            text = text if isinstance(text, str) else ""
        keys = _keys(raw.get("citations") if isinstance(raw, dict) else None, f"finding {number}'s citations", problems)
        unexpected = [k for k in raw if k not in ("text", "citations")] if isinstance(raw, dict) else []
        if unexpected:
            fields = ", ".join(repr(k) for k in unexpected)
            problems.append(f"finding {number} has {fields}: a finding has only 'text' and 'citations' (a list)")
        findings.append(Finding(text.strip(), keys))

    for key in dict.fromkeys(k for f in findings for k in f.citations):
        ref = refs.get(key)
        if ref is None:
            problems.append(f"{key} was never shown in this conversation")
        elif ref.kind is not RefKind.PASSAGE:
            kind = "section" if ref.kind is RefKind.SECTION else "document"
            problems.append(f"{key} is a {kind} key, not an FEU or block key")
    usable = not cut_off and outcome is not None and bool(answer.strip())
    return FinalAnswer(outcome or Outcome.ANSWERED, answer, tuple(findings), tuple(dict.fromkeys(problems)), usable)


def check_submission(arguments: dict[str, Any], refs: References) -> FinalAnswer:
    """The answer a ``submit_answer`` call's ``arguments`` give, validated as ``validate`` does. Arguments the
    tool does not take make it unusable."""
    answer = validate(json.dumps(arguments), False, refs)
    unknown = [name for name in arguments if name not in SCHEMA["properties"]]
    if not unknown:
        return answer
    problem = (
        f"{SUBMIT} has no argument {', '.join(repr(n) for n in unknown)}; its arguments are: "
        f"{', '.join(SCHEMA['properties'])}"
    )
    return replace(answer, problems=(problem, *answer.problems), usable=False)


def rejection(problems: tuple[str, ...]) -> str:
    """The result of a submission that was refused: what did not check out, as facts."""
    listed = "\n".join(f"- {problem}" for problem in problems)
    return f"error: the answer was not accepted:\n{listed}"


def _keys(value: Any, what: str, problems: list[str]) -> tuple[str, ...]:
    if value is None:
        value = []
    if not isinstance(value, list) or not all(isinstance(k, str) for k in value):
        problems.append(f"{what} must be a list of FEU or block keys (S#)")
        return ()
    return tuple(dict.fromkeys(k.strip().strip("[]【】 ") for k in value))
