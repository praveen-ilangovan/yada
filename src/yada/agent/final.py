"""The final answer: how the model submits it, and how it is validated.

The model keeps all its tools until it decides it is done, then calls the ``submit_answer`` tool
(``SPEC``, handled by the harness, not the toolbox) with its answer as structured arguments (``SCHEMA``):

- ``status``: ``answered``, or ``not_found`` when the documents do not answer the question;
- ``answer``: the answer in prose;
- ``findings``: each thing established, as a statement with the passage keys (``S#``) supporting it;
- ``citations``: every passage key the answer relies on, the findings' included.

``validate`` checks it against the session's keys: every key must name a passage shown in the session
(a section or document key is not evidence); an answered question needs findings, each citing at least
one passage; every key a finding cites must be listed in ``citations``; keys cited in the prose must have
been shown. Nothing is added or repaired: what the model gave is kept as it gave it (keys written ``[S3]``
or ``【S3】`` are read as ``S3``), and what does not check out is reported as a problem. Validation checks
that the cited evidence exists and was shown, not that it supports the statements.

A submission that is no answer at all (``usable`` false) is always refused; one whose citations do not
check out is refused once, and accepted with its problems recorded if it is submitted again so. A refusal
is the tool call's result (``rejection``): the model goes on with its tools, and can submit again.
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
        "answer": {"type": "string", "description": "The answer in prose."},
        "findings": {
            "type": "array",
            "description": "Each thing you established: an object with exactly 'statement' and 'citations'.",
            "items": {
                "type": "object",
                "properties": {
                    "statement": {"type": "string", "description": "What you established."},
                    "citations": {**_KEYS, "description": "The passage keys (S#) supporting it: a list."},
                },
                "required": ["statement", "citations"],
                "additionalProperties": False,
            },
        },
        "citations": {**_KEYS, "description": "Every passage key (S#) the answer relies on."},
    },
    "required": ["status", "answer", "findings", "citations"],
    "additionalProperties": False,
}

SPEC = ToolSpec(
    SUBMIT,
    "Submit your final answer, when you have investigated enough; until then you keep all your tools. An answer "
    "is given only by calling this tool: a reply without a tool call is not an answer. It is "
    "checked: if it does not check out you are told why, and can fix it (investigating more if need be) and "
    "submit again. status: answered, or not_found if the documents do not answer the question. answer: the "
    "answer in prose (concise; say where sources disagree or are incomplete). findings: each thing you "
    "established, with the passage keys (S#) supporting it. citations: every S# key the answer relies on, the "
    "findings' included. Use only passage keys the tools showed you; for not_found, findings and citations may "
    "record what you checked.",
    SCHEMA,
)
NO_SUBMISSION = """You replied without calling a tool. If you have investigated enough, submit your answer \
with submit_answer; otherwise continue investigating with your tools."""
"""What logs before finalisation (``Corrected``) told the model after a reply without a tool call."""
FINALISE = """Your reply was not submitted: an answer is given only with submit_answer. Submit your answer now \
with submit_answer, the only tool available at this step: its findings with the passage keys (S#) supporting \
them, or status not_found. If it does not check out, you will be told why and can investigate further with all \
your tools."""
"""What the model is told when a reply without a tool call starts finalisation (``Finalising``)."""
ONLY_SUBMIT = """error: {name} is not available while finalising: only submit_answer is. Submit your answer; \
if it does not check out, you can investigate further with all your tools."""
"""The result of any other tool called while finalising (it is not run)."""


_STATUS = {"answered": Outcome.ANSWERED, "not_found": Outcome.NOT_FOUND}


@dataclass(frozen=True, slots=True)
class FinalAnswer:
    """The final answer as given (keys normalised, nothing added), and what did not validate."""

    outcome: Outcome
    answer: str
    findings: tuple[Finding, ...]
    citations: tuple[str, ...]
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
        return FinalAnswer(Outcome.ANSWERED, content.strip(), (), (), tuple(problems), usable=False)

    status = data.get("status")
    outcome = _STATUS.get(status) if isinstance(status, str) else None
    if outcome is None:
        problems.append('"status" must be "answered" or "not_found"')
    answer = data.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        problems.append('"answer" must be non-empty text')
        answer = answer if isinstance(answer, str) else ""
    citations = _keys(data.get("citations"), '"citations"', problems)
    findings: list[Finding] = []
    raw_findings = data.get("findings")
    if not isinstance(raw_findings, list):
        problems.append('"findings" must be a list')
        raw_findings = []
    for number, raw in enumerate(raw_findings, start=1):
        statement = raw.get("statement") if isinstance(raw, dict) else None
        if not isinstance(statement, str) or not statement.strip():
            problems.append(f"finding {number} has no statement")
            statement = statement if isinstance(statement, str) else ""
        keys = _keys(raw.get("citations") if isinstance(raw, dict) else None, f"finding {number}'s citations", problems)
        unexpected = [k for k in raw if k not in ("statement", "citations")] if isinstance(raw, dict) else []
        if unexpected:
            fields = ", ".join(repr(k) for k in unexpected)
            problems.append(f"finding {number} has {fields}: a finding has only 'statement' and 'citations' (a list)")
        findings.append(Finding(statement.strip(), keys))

    for key in dict.fromkeys([*citations, *(k for f in findings for k in f.citations)]):
        ref = refs.get(key)
        if ref is None:
            problems.append(f"{key} was never shown in this conversation")
        elif ref.kind is not RefKind.PASSAGE:
            problems.append(f"{key} is a {'section' if ref.kind is RefKind.SECTION else 'document'} key, not a passage")
    if outcome is Outcome.ANSWERED:
        if not findings:
            problems.append("an answered question needs at least one finding")
        for number, finding in enumerate(findings, start=1):
            if not finding.citations:
                problems.append(f"finding {number} cites no passage")
    listed = set(citations)
    for number, finding in enumerate(findings, start=1):
        missing = [k for k in finding.citations if k not in listed]
        if missing:
            problems.append(f'finding {number} cites {", ".join(missing)}, which "citations" does not list')
    _, unknown_inline = refs.citations(answer)
    if unknown_inline:
        problems.append(f"the answer's text cites {', '.join(unknown_inline)}, never shown in this conversation")
    usable = not cut_off and outcome is not None and bool(answer.strip())
    return FinalAnswer(
        outcome or Outcome.ANSWERED,
        answer.strip(),
        tuple(findings),
        citations,
        tuple(dict.fromkeys(problems)),
        usable,
    )


def check_submission(arguments: dict[str, Any], refs: References) -> FinalAnswer:
    """The answer a ``submit_answer`` call's ``arguments`` give, validated as ``validate`` does. Arguments the
    tool does not take make it unusable."""
    answer = validate(json.dumps(arguments), False, refs)
    unknown = [name for name in arguments if name not in SCHEMA["properties"]]
    if not unknown:
        return answer
    problem = (
        f"{SUBMIT} has no argument {', '.join(repr(n) for n in unknown)}; it takes {', '.join(SCHEMA['properties'])}"
    )
    return replace(answer, problems=(problem, *answer.problems), usable=False)


def rejection(problems: tuple[str, ...]) -> str:
    """The result of a submission that was refused: what did not check out."""
    listed = "\n".join(f"- {problem}" for problem in problems)
    return (
        f"{SUBMIT}: not accepted, it did not check out:\n{listed}\n"
        "Fix these and submit again; you can still use your tools first."
    )


def _keys(value: Any, what: str, problems: list[str]) -> tuple[str, ...]:
    if value is None:
        value = []
    if not isinstance(value, list) or not all(isinstance(k, str) for k in value):
        problems.append(f"{what} must be a list of passage keys")
        return ()
    return tuple(dict.fromkeys(k.strip().strip("[]【】 ") for k in value))
