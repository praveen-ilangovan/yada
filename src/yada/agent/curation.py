"""The context curator: when the turn's history no longer fits the model's context, a curated history replaces it.

The curator is a general-purpose sub-agent; it knows nothing of YADA's tools or keys. The harness decides when to
curate (``harness``: when the next call's complete input does not fit its budget), and gives it:

- the task: the turn's question, unchanged;
- tools over the session's original event log (``EventLogTools``): every event of every turn, each an entry with a
  reference (``E<n>``: the log's ``n``-th event), its content the event's stored form (JSON), whole: nothing is
  filtered, truncated or left out. The curator's own records (``Curated``, ``CurationFailed``) are not entries: a
  curation never sees an earlier curation's output;
- the budget, which the harness computes for the selection it makes (``curate``).

Curating takes two stages:

1. **relevance selection**: the curator explores the log with its tools and submits the references of the entries
   relevant to the task (``submit_selection``); the harness retrieves those entries' content, unchanged;
2. **conditional condensation**: only if the selected content exceeds the budget, a model reduces it to fit, as one
   text (``CONDENSE_SYSTEM_PROMPT``), again (on its own output) while it still exceeds it; it is never told the
   references, which the harness keeps.

Both stages are bounded by the agent's execution limit (``max_steps``): model calls of the selection, attempts at
condensing. A curation that does not finish within them fails (``CurationFailure``); the harness then compacts.
The log is never changed: curating changes what the model sees, not what is kept.
"""

import json
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from yada.agent.events import Curated, CurationFailed, TurnEvent, to_json
from yada.llm import NO_USAGE, Usage
from yada.providers.ollama import Transport

SELECT_SYSTEM_PROMPT = """## Role and responsibility

You are a Context Curator.

Your responsibility is to select, from the conversation history of another AI agent working on a task, the entries \
relevant to the agent's task.

The original conversation history remains unchanged and accessible to the agent. You decide what remains visible.

## Input

You are provided with:
- The task.
- Tools giving access to the original conversation history, where each entry has an associated reference.

## Relevance and selection

Identify all entries in the original conversation history that are relevant to the agent's task. Select complete \
entries.

## Output

Submit the references of the selected entries with the submit_selection tool.

Use only references of entries in the original conversation history."""

SELECT_USER_TEMPLATE = """Task:
{task}

The original conversation history has {count} entries, {first} to {last}."""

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

NOTICE = "[Curated history: some earlier information is not shown here; all of it remains accessible.]"
ACCESS = "Every earlier step and result is kept: investigation_history lists them, and read_result reads any result."

LIST_DEFAULT, LIST_MAX = 20, 100
"""Entries ``list_entries`` lists by default, and at most."""
READ_DEFAULT = 8000
"""Characters ``read_entry`` returns by default (any part can be asked for)."""
SEARCH_DEFAULT, SEARCH_MAX = 20, 100
PREVIEW = 160
"""Characters of an entry's content ``list_entries`` and ``search_entries`` show of it."""


# --- the event log as entries ----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class LogEntry:
    """One event of the session's log: its reference, turn, kind, and content (its stored JSON form, whole)."""

    reference: str
    turn: int
    kind: str
    content: str


def log_entries(turns: Sequence[Sequence[TurnEvent]]) -> list[LogEntry]:
    """The session's events (its turns' events, in order) as entries, the curator's own records left out: ``E<n>``
    is the log's ``n``-th event, its content ``to_json`` of it, which ``from_json`` reads back exactly."""
    entries: list[LogEntry] = []
    position = 0
    for number, events in enumerate(turns, start=1):
        for event in events:
            position += 1
            if isinstance(event, Curated | CurationFailed):
                continue
            payload = to_json(event)
            entries.append(LogEntry(f"E{position}", number, payload["type"], json.dumps(payload, ensure_ascii=False)))
    return entries


def _spec(name: str, description: str, properties: dict[str, Any], required: Sequence[str] = ()) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": list(required)},
        },
    }


SUBMIT = "submit_selection"

TOOL_SPECS: list[dict[str, Any]] = [
    _spec(
        "list_entries",
        "List entries of the original conversation history in order: each entry's reference, turn, kind, size and "
        "the start of its content. Read an entry whole with read_entry.",
        {
            "start": {"type": "integer", "description": "The position of the first entry to list (1 is the first)."},
            "count": {"type": "integer", "description": f"How many entries to list (default {LIST_DEFAULT})."},
        },
    ),
    _spec(
        "read_entry",
        "Read an entry's content, from the character offset given; it says where the content continues, if it does.",
        {
            "reference": {"type": "string", "description": "The entry's reference."},
            "offset": {"type": "integer", "description": "The first character to read (default 0)."},
            "length": {"type": "integer", "description": f"How many characters to read (default {READ_DEFAULT})."},
        },
        ["reference"],
    ),
    _spec(
        "search_entries",
        "Find the entries whose content contains every word of the query (case-insensitive), in order.",
        {
            "query": {"type": "string", "description": "Words that must all appear in an entry's content."},
            "limit": {"type": "integer", "description": f"The most entries to return (default {SEARCH_DEFAULT})."},
        },
        ["query"],
    ),
    _spec(
        SUBMIT,
        "Submit the references of the selected entries. This ends the selection.",
        {"references": {"type": "array", "items": {"type": "string"}, "description": "The selected entries."}},
        ["references"],
    ),
]


LOG_TOOLS = ("list_entries", "read_entry", "search_entries")
"""The tools over the event log that the investigating model is offered too, whatever keeps its context: the
references it may be shown, ``E<n>``, are the entries they read."""


class EventLogTools:
    """The curator's tools over the session's original event log (``LogEntry``s)."""

    def __init__(self, entries: Sequence[LogEntry]) -> None:
        self.entries = list(entries)
        self.by_reference = {e.reference: e for e in self.entries}

    def run(self, name: str, arguments: Mapping[str, Any]) -> str:
        """The result of tool ``name`` (not ``submit_selection``, which the curator's loop handles)."""
        try:
            if name == "list_entries":
                return self.list(_int(arguments, "start", 1), _int(arguments, "count", LIST_DEFAULT))
            if name == "read_entry":
                reference = str(arguments.get("reference", ""))
                return self.read(reference, _int(arguments, "offset", 0), _int(arguments, "length", READ_DEFAULT))
            if name == "search_entries":
                return self.search(str(arguments.get("query", "")), _int(arguments, "limit", SEARCH_DEFAULT))
        except ValueError as error:
            return f"error: {error}"
        return f"error: there is no tool {name!r}"

    def list(self, start: int, count: int) -> str:
        if not self.entries:
            return "The history has no entries."
        start = max(1, start)
        count = max(1, min(count, LIST_MAX))
        shown = self.entries[start - 1 : start - 1 + count]
        if not shown:
            return f"error: there are {len(self.entries)} entries; start must be 1 to {len(self.entries)}"
        lines = [self._line(e) for e in shown]
        end = start - 1 + len(shown)
        more = f" More from start {end + 1}." if end < len(self.entries) else ""
        return f"Entries {start}-{end} of {len(self.entries)}.{more}\n" + "\n".join(lines)

    def read(self, reference: str, offset: int, length: int) -> str:
        entry = self.by_reference.get(reference.strip().strip("[]"))
        if entry is None:
            return f"error: there is no entry {reference!r}"
        total = len(entry.content)
        offset = max(0, min(offset, total))
        end = min(total, offset + max(1, length))
        part = entry.content[offset:end]
        tail = f"\n[{entry.reference} continues at offset {end} of {total}.]" if end < total else ""
        return (
            f"[{entry.reference}] turn {entry.turn}, {entry.kind}, characters {offset}-{end} of {total}:\n{part}{tail}"
        )

    def search(self, query: str, limit: int) -> str:
        words = query.lower().split()
        if not words:
            return "error: the query has no words"
        limit = max(1, min(limit, SEARCH_MAX))
        found = [e for e in self.entries if all(w in e.content.lower() for w in words)]
        lines = []
        for entry in found[:limit]:
            at = entry.content.lower().find(words[0])
            snippet = entry.content[max(0, at - 60) : at + 100].replace("\n", " ")
            lines.append(
                f"{entry.reference} (turn {entry.turn}, {entry.kind}, {len(entry.content)} chars): …{snippet}…"
            )
        more = f" Showing the first {limit}." if len(found) > limit else ""
        return f"{len(found)} entries contain every word of {query!r}.{more}\n" + "\n".join(lines)

    def _line(self, entry: LogEntry) -> str:
        preview = entry.content[:PREVIEW].replace("\n", " ")
        return f"{entry.reference} · turn {entry.turn} · {entry.kind} · {len(entry.content)} chars · {preview}"


def _int(arguments: Mapping[str, Any], name: str, default: int) -> int:
    value = arguments.get(name, default)
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a whole number, not {value!r}") from None


# --- curating ----------------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Selection:
    references: tuple[str, ...] | None
    """As submitted; ``None`` when the curator did not submit within its steps."""
    steps: int
    failure: str = ""
    usage: Usage = NO_USAGE
    """The tokens the selection's model calls used, as reported."""


@dataclass(frozen=True, slots=True)
class Condensed:
    text: str
    usage: Usage = NO_USAGE
    """The tokens the condensation's model call used, as reported."""


class Curator(Protocol):
    """The model calls of curating."""

    model: str

    def select(self, task: str, tools: EventLogTools, max_steps: int) -> Selection:
        """The references the curator submits, exploring the log with ``tools`` in at most ``max_steps`` calls."""
        ...

    def condense(self, content: str, budget: int, chars: int) -> Condensed:
        """``content`` reduced to fit ``budget`` tokens (about ``chars`` characters)."""
        ...


@dataclass(frozen=True, slots=True)
class Curation:
    history: str
    references: tuple[str, ...]
    """The selected entries, in the log's order."""
    budget: int
    condensed: int
    """How many times the selected content was condensed (0: it fitted, unchanged)."""
    selected_tokens: int
    history_tokens: int
    unknown: tuple[str, ...]
    selection_steps: int
    select_seconds: float
    condense_seconds: float
    usage: Usage = NO_USAGE
    """The tokens the curator's model calls used, selecting and condensing, as reported."""


@dataclass(frozen=True, slots=True)
class CurationFailure:
    reason: str
    selection_steps: int
    select_seconds: float
    condense_seconds: float
    usage: Usage = NO_USAGE
    """The tokens the curator's model calls used before it failed, as reported."""


def curate(
    curator: Curator,
    task: str,
    entries: Sequence[LogEntry],
    budget_for: Callable[[Sequence[str]], int],
    measure: Callable[[str], int],
    max_steps: int,
) -> Curation | CurationFailure:
    """Curate the log's ``entries`` for ``task``: select (at most ``max_steps`` model calls), retrieve the selected
    entries' content unchanged, and condense it only if it exceeds the budget (``budget_for`` the selected
    references, as ``measure`` counts), again while it does, at most ``max_steps`` times."""
    tools = EventLogTools(entries)
    started = time.monotonic()
    selection = curator.select(task, tools, max_steps)
    select_seconds = time.monotonic() - started
    if selection.references is None:
        return CurationFailure(
            selection.failure or "no selection", selection.steps, select_seconds, 0.0, selection.usage
        )
    chosen = set(selection.references)
    selected = [e for e in entries if e.reference in chosen]
    unknown = tuple(dict.fromkeys(r for r in selection.references if r not in tools.by_reference))
    references = tuple(e.reference for e in selected)
    budget = budget_for(references)
    content = "\n\n".join(e.content for e in selected)
    selected_tokens = measure(content) if content else 0
    history, size, condensed, usage = content, selected_tokens, 0, selection.usage
    started = time.monotonic()
    while size > budget:
        if condensed >= max_steps or budget <= 0:
            reason = f"condensed {condensed} time(s), still {size} tokens for a budget of {budget}"
            return CurationFailure(reason, selection.steps, select_seconds, time.monotonic() - started, usage)
        chars = max(1, int(budget * len(history) / size))
        result = curator.condense(history, budget, chars)
        history, usage = result.text.strip(), usage + result.usage
        size = measure(history) if history else 0
        condensed += 1
    return Curation(
        history,
        references,
        budget,
        condensed,
        selected_tokens,
        size,
        unknown,
        selection.steps,
        select_seconds,
        time.monotonic() - started if condensed else 0.0,
        usage,
    )


def present(history: str, references: Sequence[str]) -> str:
    """The curated history as the investigating model is shown it: the notice, how to reach what is not shown, the
    entries it was drawn from, then the history."""
    drawn = f"Drawn from history entries: {', '.join(references)}." if references else "No entry was selected."
    return f"{NOTICE}\n{ACCESS}\n{drawn}\n\n{history}".rstrip()


# --- on Ollama -------------------------------------------------------------------------------------------------


class OllamaCurator:
    """A ``Curator`` on a model served by Ollama, thinking on: the selection a loop of tool calls over the log, ended by
    ``submit_selection``; a reply without a tool call ends it unsubmitted."""

    def __init__(self, transport: Transport, model: str, options: Mapping[str, Any]) -> None:
        self.send = transport
        self.model = model
        self.options = dict(options)

    def select(self, task: str, tools: EventLogTools, max_steps: int) -> Selection:
        first = tools.entries[0].reference if tools.entries else "-"
        last = tools.entries[-1].reference if tools.entries else "-"
        user = SELECT_USER_TEMPLATE.format(task=task, count=len(tools.entries), first=first, last=last)
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SELECT_SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ]
        usage = NO_USAGE
        for step in range(1, max_steps + 1):
            message, used = self._chat(messages, TOOL_SPECS)
            usage += used
            calls = message.get("tool_calls") or []
            if not calls:
                return Selection(None, step, "replied without calling a tool", usage)
            messages.append({"role": "assistant", "content": message.get("content", ""), "tool_calls": calls})
            for call in calls:
                function = call.get("function", {}) if isinstance(call, dict) else {}
                name = str(function.get("name", ""))
                arguments = function.get("arguments", {})
                if isinstance(arguments, str):
                    try:
                        arguments = json.loads(arguments)
                    except ValueError:
                        arguments = {}
                if not isinstance(arguments, dict):
                    arguments = {}
                if name == SUBMIT:
                    references = arguments.get("references", [])
                    if isinstance(references, list):
                        return Selection(tuple(str(r) for r in references), step, usage=usage)
                    content = "error: references must be a list of entry references"
                else:
                    content = tools.run(name, arguments)
                messages.append({"role": "tool", "tool_name": name, "content": content})
        return Selection(None, max_steps, f"no selection submitted within {max_steps} steps", usage)

    def condense(self, content: str, budget: int, chars: int) -> Condensed:
        user = CONDENSE_USER_TEMPLATE.format(budget=budget, chars=chars, content=content)
        messages = [{"role": "system", "content": CONDENSE_SYSTEM_PROMPT}, {"role": "user", "content": user}]
        message, usage = self._chat(messages, None)
        return Condensed(str(message.get("content", "") or ""), usage)

    def _chat(
        self, messages: Sequence[Mapping[str, Any]], tools: Sequence[Mapping[str, Any]] | None
    ) -> tuple[dict[str, Any], Usage]:
        """The model's message, and the tokens the call used as Ollama reports them."""
        request: dict[str, Any] = {
            "model": self.model,
            "messages": list(messages),
            "stream": False,
            "think": True,
            "options": self.options,
        }
        if tools is not None:
            request["tools"] = list(tools)
        response = self.send("POST", "/api/chat", request)
        data = response if isinstance(response, dict) else {}
        message = data.get("message", {})
        usage = Usage(
            _count(data, "prompt_eval_count"), _count(data, "eval_count"), _count(data, "prompt_eval_cached_count")
        )
        return (message if isinstance(message, dict) else {}), usage


def _count(data: Mapping[str, Any], name: str) -> int | None:
    value = data.get(name)
    return value if isinstance(value, int) and not isinstance(value, bool) else None
