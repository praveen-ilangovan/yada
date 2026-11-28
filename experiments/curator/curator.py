"""A standalone context curator (experiment 2): no knowledge of YADA or its tools.

The curator receives the task, the original conversation history (entries, each with a reference the harness
assigned) and a token budget, and returns a structured curated history:

    {"history": [{"content": "...", "references": ["E7", "E10"]}, ...]}

The harness owns reference assignment, budget calculation, validation and presentation: ``validate`` checks the
output against the history's references, and ``present`` renders it for the consuming agent, adding the constant
notice deterministically.
"""

import json
import time
import urllib.request
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

SYSTEM_PROMPT = """## Role and responsibility

You are a Context Curator.

Your responsibility is to curate the conversation history of another AI agent working on a task, within a given \
token budget.

The original conversation history remains unchanged and accessible to the agent. You decide what remains visible.

## Input

You are provided with:
- The task.
- Access to the original conversation history, where each entry has an associated reference.
- The token budget for the curated history.

## Relevance and selection

Select information from the original conversation history that is relevant to the agent's task.

## Token budget and condensation

The curated history must not exceed the given token budget.

If the selected information fits within the budget, preserve it verbatim. Condense the selected information only if \
it exceeds the budget.

## Source attribution

Associate each piece of curated information with the references to the original conversation history from which it \
was derived.

Use only references present in the original conversation history.

## Guardrails

You must not introduce information that is not present in the original conversation history."""

USER_TEMPLATE = """Task:
{task}

Token budget for the curated history: {budget} tokens (about {chars} characters).

Original conversation history ({count} entries):
<history>
{history}
</history>"""

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "history": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "content": {"type": "string"},
                    "references": {"type": "array", "items": {"type": "string"}, "minItems": 1},
                },
                "required": ["content", "references"],
            },
        }
    },
    "required": ["history"],
}

NOTICE = "[Curated history: some earlier information is not shown here; all of it remains accessible.]"


def entries_text(entries: Sequence[tuple[str, str]]) -> str:
    """The original history as the curator sees it: each entry wrapped with its reference."""
    return "\n\n".join(f'<entry reference="{ref}">\n{content}\n</entry>' for ref, content in entries)


def prompt(task: str, entries: Sequence[tuple[str, str]], budget: int, chars: int) -> list[dict[str, str]]:
    """The curator's messages: the system prompt, then the task, budget and history."""
    user = USER_TEMPLATE.format(
        task=task, budget=budget, chars=chars, count=len(entries), history=entries_text(entries)
    )
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


@dataclass(frozen=True, slots=True)
class Curation:
    raw: str
    thinking: str
    prompt_tokens: int
    output_tokens: int
    seconds: float
    done_reason: str
    request: dict[str, Any] = field(repr=False)


def curate_with_ollama(
    messages: list[dict[str, str]],
    model: str,
    options: Mapping[str, Any],
    url: str = "http://localhost:11434",
    schema: Mapping[str, Any] = SCHEMA,
) -> Curation:
    """Run the curator once on a local Ollama model, thinking on, with the output constrained to ``schema`` (by
    Ollama's grammar; the schema is not part of the model's context)."""
    request = {
        "model": model,
        "messages": messages,
        "stream": False,
        "think": True,
        "format": dict(schema),
        "options": dict(options),
    }
    started = time.monotonic()
    with urllib.request.urlopen(
        urllib.request.Request(
            f"{url}/api/chat", data=json.dumps(request).encode(), headers={"Content-Type": "application/json"}
        ),
        timeout=3600,
    ) as response:
        data = json.load(response)
    message = data.get("message", {})
    return Curation(
        raw=message.get("content", ""),
        thinking=message.get("thinking", "") or "",
        prompt_tokens=data.get("prompt_eval_count", 0),
        output_tokens=data.get("eval_count", 0),
        seconds=time.monotonic() - started,
        done_reason=data.get("done_reason", ""),
        request=request,
    )


@dataclass(frozen=True, slots=True)
class Validation:
    parsed: bool
    entries: int
    without_references: int
    """Entries with no reference."""
    unknown_references: tuple[str, ...]
    """References that are not references of the original history."""
    error: str = ""

    @property
    def valid(self) -> bool:
        return self.parsed and self.without_references == 0 and not self.unknown_references


def parse(raw: str) -> list[dict[str, Any]]:
    return list(json.loads(raw)["history"])


def validate(raw: str, references: Sequence[str]) -> Validation:
    """The structured output, checked against the original history's references."""
    try:
        history = parse(raw)
    except (ValueError, KeyError, TypeError) as error:
        return Validation(False, 0, 0, (), str(error))
    known = set(references)
    without = sum(1 for entry in history if not entry.get("references"))
    unknown = sorted({r for entry in history for r in entry.get("references", []) if r not in known})
    return Validation(True, len(history), without, tuple(unknown))


def present(raw: str) -> str:
    """The curated history as the consuming agent would see it: the notice, then each entry under its references."""
    blocks = [NOTICE]
    for entry in parse(raw):
        blocks.append(f"[{', '.join(entry['references'])}]\n{entry['content'].strip()}")
    return "\n\n".join(blocks)


# Selection only (experiment 3): the curator returns the references of the relevant entries, and the harness
# retrieves their content. No condensation and no budget.

SELECT_SYSTEM_PROMPT = """## Role and responsibility

You are a Context Curator.

Your responsibility is to select, from the conversation history of another AI agent working on a task, the entries \
relevant to the agent's task.

The original conversation history remains unchanged and accessible to the agent. You decide what remains visible.

## Input

You are provided with:
- The task.
- The original conversation history, where each entry has an associated reference.

## Relevance and selection

Identify all entries in the original conversation history that are relevant to the agent's task. Select complete \
entries.

## Output

Return only the references of the selected entries, as JSON: {"references": ["<reference>", ...]}

Use only references of entries in the original conversation history."""

SELECT_USER_TEMPLATE = """Task:
{task}

Original conversation history ({count} entries):
<history>
{history}
</history>"""

SELECT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"references": {"type": "array", "items": {"type": "string", "minLength": 1}}},
    "required": ["references"],
}


def select_prompt(task: str, entries: Sequence[tuple[str, str]]) -> list[dict[str, str]]:
    user = SELECT_USER_TEMPLATE.format(task=task, count=len(entries), history=entries_text(entries))
    return [{"role": "system", "content": SELECT_SYSTEM_PROMPT}, {"role": "user", "content": user}]


@dataclass(frozen=True, slots=True)
class SelectionCheck:
    parsed: bool
    selected: tuple[str, ...]
    """Valid references, deduplicated, in the history's order."""
    unknown: tuple[str, ...]
    duplicates: tuple[str, ...]
    error: str = ""

    @property
    def valid(self) -> bool:
        return self.parsed and not self.unknown


def check_selection(raw: str, references: Sequence[str]) -> SelectionCheck:
    try:
        chosen = [str(r) for r in json.loads(raw)["references"]]
    except (ValueError, KeyError, TypeError) as error:
        return SelectionCheck(False, (), (), (), str(error))
    known = set(references)
    duplicates = sorted({r for r in chosen if chosen.count(r) > 1})
    return SelectionCheck(
        True,
        tuple(r for r in references if r in chosen),
        tuple(sorted({r for r in chosen if r not in known})),
        tuple(duplicates),
    )


def retrieve(selected: Sequence[str], entries: Sequence[tuple[str, str]]) -> str:
    """The selected entries' original content, retrieved by the harness, in the history's order."""
    chosen = set(selected)
    return entries_text([(ref, content) for ref, content in entries if ref in chosen])


# Conditional condensation (experiment 4): after selection, the harness retrieves the selected entries and measures
# them; only if they exceed the budget does a model condense them into one text. The harness attaches the selected
# references; the condensation model never writes them.

CONDENSE_SYSTEM_PROMPT = """## Role and responsibility

You are a condenser.

Your sole responsibility is to reduce the supplied content so that it fits within the given token budget, while \
minimising information loss.

## Input

You are provided with:
- The content.
- The token budget.

## Condensation

Reduce the content to fit within the token budget, losing as little information as possible.

## Guardrails

You must not introduce information that is not present in the content.

## Output

Output only the condensed content, as plain text."""

CONDENSE_USER_TEMPLATE = """Token budget: {budget} tokens (about {chars} characters).

Content:
<content>
{content}
</content>"""


def condense_prompt(content: str, budget: int, chars: int) -> list[dict[str, str]]:
    user = CONDENSE_USER_TEMPLATE.format(budget=budget, chars=chars, content=content)
    return [{"role": "system", "content": CONDENSE_SYSTEM_PROMPT}, {"role": "user", "content": user}]


def condense_with_ollama(
    messages: list[dict[str, str]], model: str, options: Mapping[str, Any], url: str = "http://localhost:11434"
) -> Curation:
    """Run the condenser once on a local Ollama model, thinking on; plain-text output (no schema)."""
    request = {"model": model, "messages": messages, "stream": False, "think": True, "options": dict(options)}
    started = time.monotonic()
    with urllib.request.urlopen(
        urllib.request.Request(
            f"{url}/api/chat", data=json.dumps(request).encode(), headers={"Content-Type": "application/json"}
        ),
        timeout=7200,
    ) as response:
        data = json.load(response)
    message = data.get("message", {})
    return Curation(
        raw=message.get("content", ""),
        thinking=message.get("thinking", "") or "",
        prompt_tokens=data.get("prompt_eval_count", 0),
        output_tokens=data.get("eval_count", 0),
        seconds=time.monotonic() - started,
        done_reason=data.get("done_reason", ""),
        request=request,
    )


def selected_content(selected: Sequence[str], entries: Sequence[tuple[str, str]]) -> str:
    """The selected entries' original content, in the history's order, without references (the harness keeps
    those separately)."""
    chosen = set(selected)
    return "\n\n".join(content for ref, content in entries if ref in chosen)
