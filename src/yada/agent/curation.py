"""The context curator: when the turn's history no longer fits the model's context, a curated history replaces it.

The curator is a general-purpose sub-agent; it knows nothing of YADA's tools or keys. The harness decides when to
curate (``harness``: when the next call's complete input does not fit its budget), and gives it:

- the task: the turn's question, unchanged;
- the event tools over the session's original event log (``eventlog``: ``list_events``, ``read_event``,
  ``search_events``, which the investigator has too): every event of every turn, each with its key (``E<n>``: the
  log's ``n``-th event), read as readable text or in its stored form (JSON), whole: nothing is filtered, truncated
  or left out. The curator's own records (``Curated``, ``CurationFailed``) are not events of these tools: a
  curation never sees an earlier curation's output;
- the budget, which the harness computes for the selection it makes (``curate``).

Curating takes two stages:

1. **relevance selection**: the curator explores the log with its tools and submits the references of the events
   relevant to the task (``submit_selection``); the harness retrieves those events' stored form, unchanged;
2. **conditional condensation**: only if the selected content exceeds the budget, a model reduces it to fit, as one
   text (``CONDENSE_SYSTEM_PROMPT``), again (on its own output) while it still exceeds it; it is never told the
   references, which the harness keeps.

With ``CurationMethod.ASSEMBLY`` (experimental, 2026-12-19), the second stage is replaced: the selected events are
assembled deterministically (``assembly``: verbatim, the most recent that fit, the rest in a directory), whether or
not they fit; no model is called after selection, and the assembled view is shown as it is (not ``present``-ed).

Both stages are bounded by the agent's execution limit (``max_steps``): model calls of the selection, attempts at
condensing. A curation that does not finish within them fails (``CurationFailure``); the harness then compacts.
The log is never changed: curating changes what the model sees, not what is kept.
"""

import datetime as dt
import json
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from yada.agent.assembly import assemble
from yada.agent.eventlog import EventLog, specs, unknown_tool
from yada.llm import NO_USAGE, ChatResponse, Llm, LlmError, Message, Role, ToolSpec, Usage
from yada.model_profile import CURATOR_PROVIDER, DEFAULT_OLLAMA_URL
from yada.providers.ollama import OllamaClient, OllamaError, Transport
from yada.settings import CurationMethod, LlmProvider

SELECT_SYSTEM_PROMPT = """## Role and responsibility

You are a Context Curator.

Your responsibility is to select, from the conversation history of another AI agent working on a task, the events \
relevant to the agent's task.

The original conversation history remains unchanged and accessible to the agent. You decide what remains visible.

## Input

You are provided with:
- The task.
- Tools giving access to the original conversation history, where each event has a key (E#).

## Relevance and selection

Identify all events in the original conversation history that are relevant to the agent's task. Select complete \
events.

## Output

Submit the keys of the selected events with the submit_selection tool.

Use only keys of events in the original conversation history."""

SELECT_USER_TEMPLATE = """Task:
{task}

The original conversation history has {count} events, {first} to {last}."""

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
ACCESS = (
    "Every earlier step and result is kept: list_events, search_events and read_event reach every event of the "
    "session by its key [E#]."
)


SUBMIT = "submit_selection"

SUBMIT_SPEC = ToolSpec(
    SUBMIT,
    "Submits the events you selected, by their keys (E#). This ends the selection.\n\n"
    "Use it: once you have identified every event relevant to the task. Submit only keys of the history's events; "
    "an empty list selects none.\n\n"
    "Returns: nothing: the selection ends with it. Keys that are not of the history's events are left out of the "
    "selection, and recorded.",
    {
        "type": "object",
        "properties": {
            "events": {"type": "array", "items": {"type": "string"}, "description": "The selected events' keys (E#)."}
        },
        "required": ["events"],
    },
)


def tool_specs(log: EventLog) -> list[dict[str, Any]]:
    """The curator's tools, as Ollama takes them: the event tools, then ``submit_selection``."""
    return [
        {"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.parameters}}
        for t in (*specs(log.limits), SUBMIT_SPEC)
    ]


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
    """The model calls of curating: on ``model``, over the integration protocol ``provider``."""

    model: str
    provider: str

    def revision(self) -> str | None:
        """The revision of ``model`` the provider serves now, as it identifies it; ``None`` when it cannot tell (the
        curation goes ahead: only its record lacks the revision)."""
        ...

    def select(self, task: str, tools: EventLog, max_steps: int) -> Selection:
        """The references the curator submits, exploring the log with ``tools`` in at most ``max_steps`` calls."""
        ...

    def condense(self, content: str, budget: int, chars: int) -> Condensed:
        """``content`` reduced to fit ``budget`` tokens (about ``chars`` characters)."""
        ...


@dataclass(frozen=True, slots=True)
class Curation:
    history: str
    references: tuple[str, ...]
    """The selected events, in the log's order."""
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
    assembled: bool = False
    """``history`` was assembled (``assembly``): the whole view, shown as it is."""
    omitted: tuple[str, ...] = ()
    """For an assembled history: the selected events listed in its directory instead of shown."""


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
    log: EventLog,
    budget_for: Callable[[Sequence[str]], int],
    measure: Callable[[str], int],
    max_steps: int,
    method: CurationMethod = CurationMethod.CONDENSATION,
) -> Curation | CurationFailure:
    """Curate the session's events (``log``) for ``task``: select (at most ``max_steps`` model calls), retrieve the
    selected events' stored form unchanged, and condense it only if it exceeds the budget (``budget_for`` the selected
    references, as ``measure`` counts), again while it does, at most ``max_steps`` times. With ``ASSEMBLY``, assemble
    the selected events within the budget instead (``budget_for`` is then the room for the whole view)."""
    started = time.monotonic()
    selection = curator.select(task, log, max_steps)
    select_seconds = time.monotonic() - started
    if selection.references is None:
        return CurationFailure(
            selection.failure or "no selection", selection.steps, select_seconds, 0.0, selection.usage
        )
    chosen = set(selection.references)
    selected = [e for e in log.events if e.key in chosen]
    unknown = tuple(dict.fromkeys(r for r in selection.references if r not in log.by_key))
    references = tuple(e.key for e in selected)
    budget = budget_for(references)
    content = "\n\n".join(e.source for e in selected)
    selected_tokens = measure(content) if content else 0
    if method is CurationMethod.ASSEMBLY:
        started = time.monotonic()
        assembled = assemble(selected, log, budget, measure)
        if assembled is None:
            reason = f"the directory of the {len(selected)} selected event(s) alone exceeds the budget of {budget}"
            return CurationFailure(reason, selection.steps, select_seconds, time.monotonic() - started, selection.usage)
        return Curation(
            assembled.history,
            references,
            budget,
            0,
            selected_tokens,
            assembled.tokens,
            unknown,
            selection.steps,
            select_seconds,
            0.0,
            selection.usage,
            assembled=True,
            omitted=assembled.omitted,
        )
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
    events it was drawn from, then the history."""
    drawn = f"Drawn from events: {', '.join(references)}." if references else "No event was selected."
    return f"{NOTICE}\n{ACCESS}\n{drawn}\n\n{history}".rstrip()


def presented(history: str, references: Sequence[str], assembled: bool) -> str:
    """A curated history as the investigating model is shown it: an assembled one as it is (its header and directory
    its own), a condensed one ``present``-ed."""
    return history if assembled else present(history, references)


# --- on Ollama -------------------------------------------------------------------------------------------------


class OllamaCurator:
    """A ``Curator`` on a model served by Ollama, thinking on: the selection a loop of tool calls over the log, ended by
    ``submit_selection``; a reply without a tool call ends it unsubmitted."""

    provider = CURATOR_PROVIDER

    def __init__(self, transport: Transport, model: str, options: Mapping[str, Any]) -> None:
        self.send = transport
        self.model = model
        self.options = dict(options)

    def revision(self) -> str | None:
        """The digest of ``model`` the server has now, found as the analysing model's is (``OllamaClient.model``)."""
        try:
            return OllamaClient(DEFAULT_OLLAMA_URL, "curator", 0, self.send).model(self.model, None).digest
        except OllamaError:
            return None

    def select(self, task: str, tools: EventLog, max_steps: int) -> Selection:
        first = tools.events[0].key if tools.events else "-"
        last = tools.events[-1].key if tools.events else "-"
        user = SELECT_USER_TEMPLATE.format(task=task, count=len(tools.events), first=first, last=last)
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SELECT_SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ]
        usage = NO_USAGE
        for step in range(1, max_steps + 1):
            message, used = self._chat(messages, tool_specs(tools))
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
                offered = [spec["function"]["name"] for spec in tool_specs(tools)]
                if name not in offered:
                    content = unknown_tool(name, offered)
                elif name == SUBMIT:
                    selected = arguments.get("events")
                    if isinstance(selected, list):
                        return Selection(tuple(str(r) for r in selected), step, usage=usage)
                    content = "error: 'events' must be a list of event keys (E#)"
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


# --- on OpenAI's Responses API ---------------------------------------------------------------------------------

CallRecord = Callable[[dict[str, Any]], None]
"""Receives one record per curator model call (``ResponsesCurator``), to assess curation apart from investigation."""


class ResponsesCurator:
    """A ``Curator`` on a model behind OpenAI's Responses API (``llm``: ``OpenAiResponsesLlm``), with the same prompts,
    tools and rules as ``OllamaCurator``: the selection a loop of tool calls over the log, ended by
    ``submit_selection``, a reply without a tool call ending it unsubmitted; the condensation one call without tools.

    With ``record``, every model call is reported as it ends (``CallRecord``): when it started, its stage and step,
    how long it took, the tokens the service reported (reasoning included), why it stopped, and what it returned (its
    text, reasoning summary and tool calls), or the error that ended it."""

    provider = LlmProvider.OPENAI_RESPONSES.value

    def __init__(self, llm: Llm, model: str, record: CallRecord | None = None) -> None:
        self.llm = llm
        self.model = model
        self.record = record
        self.task = ""

    def revision(self) -> str | None:
        """The model as the service lists it; ``None`` when it cannot tell."""
        try:
            return self.llm.model().revision
        except LlmError:
            return None

    def select(self, task: str, tools: EventLog, max_steps: int) -> Selection:
        self.task = task
        first = tools.events[0].key if tools.events else "-"
        last = tools.events[-1].key if tools.events else "-"
        user = SELECT_USER_TEMPLATE.format(task=task, count=len(tools.events), first=first, last=last)
        messages = [Message(Role.SYSTEM, SELECT_SYSTEM_PROMPT), Message(Role.USER, user)]
        offered = [*specs(tools.limits), SUBMIT_SPEC]
        names = [spec.name for spec in offered]
        usage = NO_USAGE
        for step in range(1, max_steps + 1):
            response = self._chat("select", step, messages, offered)
            usage += response.usage
            calls = response.message.tool_calls
            if not calls:
                return Selection(None, step, "replied without calling a tool", usage)
            messages.append(response.message)
            for call in calls:
                if call.name not in names:
                    content = unknown_tool(call.name, names)
                elif call.name == SUBMIT:
                    selected = call.arguments.get("events")
                    if isinstance(selected, list):
                        return Selection(tuple(str(r) for r in selected), step, usage=usage)
                    content = "error: 'events' must be a list of event keys (E#)"
                else:
                    content = tools.run(call.name, call.arguments)
                messages.append(Message(Role.TOOL, content, tool_call_id=call.id))
        return Selection(None, max_steps, f"no selection submitted within {max_steps} steps", usage)

    def condense(self, content: str, budget: int, chars: int) -> Condensed:
        user = CONDENSE_USER_TEMPLATE.format(budget=budget, chars=chars, content=content)
        response = self._chat("condense", 1, [Message(Role.SYSTEM, CONDENSE_SYSTEM_PROMPT), Message(Role.USER, user)])
        return Condensed(response.message.content, response.usage)

    def _chat(self, stage: str, step: int, messages: Sequence[Message], tools: Sequence[ToolSpec] = ()) -> ChatResponse:
        started_at = dt.datetime.now(dt.UTC).isoformat(timespec="milliseconds")
        started = time.monotonic()
        try:
            response = self.llm.chat(messages, tools)
        except LlmError as error:
            self._report(stage, step, started_at, started, messages, error=f"{type(error).__name__}: {error}")
            raise
        self._report(stage, step, started_at, started, messages, response=response)
        return response

    def _report(
        self,
        stage: str,
        step: int,
        started_at: str,
        started: float,
        messages: Sequence[Message],
        response: ChatResponse | None = None,
        error: str | None = None,
    ) -> None:
        if self.record is None:
            return
        entry: dict[str, Any] = {
            "started_at": started_at,
            "seconds": round(time.monotonic() - started, 3),
            "stage": stage,
            "step": step,
            "task": self.task,
            "model": self.model,
            "messages": len(messages),
            "input_chars": sum(len(m.content) for m in messages),
        }
        if response is not None:
            reasoning = response.model.properties.get("reasoning_tokens")
            entry |= {
                "revision": response.model.revision,
                "stop": response.stop.value,
                "usage": {
                    "input": response.usage.input_tokens,
                    "cached": response.usage.cached_input_tokens,
                    "output": response.usage.output_tokens,
                    "reasoning": int(reasoning) if reasoning is not None else None,
                },
                "content": response.message.content,
                "reasoning_summary": response.message.reasoning,
                "tool_calls": [{"name": c.name, "arguments": c.arguments} for c in response.message.tool_calls],
            }
        if error is not None:
            entry["error"] = error
        self.record(entry)


def call_log(path: Any) -> CallRecord:
    """A ``CallRecord`` appending each record to the file at ``path``, one JSON object per line."""

    def record(entry: dict[str, Any]) -> None:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    return record
