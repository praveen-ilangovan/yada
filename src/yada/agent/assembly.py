"""Deterministic context assembly: the curated history built from the relevant events themselves, without a model.

An experimental alternative to condensation (``curation``), for comparison with it (2026-12-19). Given the events
judged relevant (by whatever means: the curator's selection today), it builds the history the investigator is shown:

- **Verbatim.** Each kept event is shown whole, in its readable form (what ``read_event`` shows in text mode), under
  its key, kind and, for a tool result, its call: ``[E12] tool_finished · search {...}``. A ``read_event`` result is
  shown as the part it read (``eventlog.part``, which names the event read), not as the pointer the log stores.
- **Greedy recency.** Relevance is all or nothing, so the most recent events are kept first. An event that does not
  fit is skipped, and older ones may still be kept. Nothing is cut short, summarised or merged.
- **Original order.** Kept events are shown in the log's order.
- **A directory.** Every relevant event not kept is listed after them, one line each: its key, kind, call, size, the
  citation keys it shows (``D#``, ``H#``, ``S#``) and its first line, verbatim. It says how to read them
  (``read_event``); it describes, never replaces, their content.
- **Within the room.** The whole view (header, events, directory) is measured as the harness measures and kept within
  the room it is given; when not even the header and directory fit, nothing is assembled (``None``).

Nothing here depends on how the events were chosen, and nothing is generated: every line is the log's own text or a
fixed sentence.
"""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from yada.agent.eventlog import EventLog, LogEvent
from yada.agent.events import ToolFinished

HEADER = (
    "[Curated history: the earlier events relevant to the task, verbatim and in their original order, each under its "
    "key [E#]. Relevant events that did not fit are listed in the directory at the end. Every event of the session "
    "remains available in full: list_events, search_events and read_event reach any event by its key.]"
)
DIRECTORY = (
    "Relevant events not shown above ({count}). Each is kept whole: read_event with its key returns it (offset and "
    "chars read part of it)."
)
KEYS_LISTED = 12
"""The most citation keys one directory line names; the rest are counted."""
FIRST_LINE_CHARS = 160
"""The most of an event's first line its directory line shows."""

_BRACKETED = re.compile(r"\[[^\[\]\n]*\]")
_KEY = re.compile(r"\b[DHS]\d+\b")


@dataclass(frozen=True, slots=True)
class Assembled:
    history: str
    """The view, whole: header, kept events, directory."""
    kept: tuple[str, ...]
    """The events shown, in the log's order."""
    omitted: tuple[str, ...]
    """The relevant events listed in the directory instead, in the log's order."""
    tokens: int
    """``history``'s size, as measured."""


def assemble(relevant: Sequence[LogEvent], log: EventLog, room: int, measure: Callable[[str], int]) -> Assembled | None:
    """The view of the ``relevant`` events of ``log`` within ``room`` tokens (as ``measure`` counts): kept verbatim,
    the most recent first, shown in order, the rest in the directory; ``None`` when not even the header and the
    directory of them all fit."""
    events = sorted({e.key: e for e in relevant}.values(), key=lambda e: e.number)
    texts = {e.key: text(e, log) for e in events}
    shown = {e.key: render(e, texts[e.key]) for e in events}
    lines = {e.key: directory_line(e, texts[e.key]) for e in events}

    def view(kept: set[str]) -> str:
        body = [shown[e.key] for e in events if e.key in kept]
        omitted = [lines[e.key] for e in events if e.key not in kept]
        parts = [HEADER, *body]
        if omitted:
            parts.append(DIRECTORY.format(count=len(omitted)) + "\n" + "\n".join(omitted))
        return "\n\n".join(parts)

    kept: set[str] = set()
    if measure(view(kept)) > room:
        return None
    for event in reversed(events):  # the most recent first; one that does not fit is skipped
        if measure(view(kept | {event.key})) <= room:
            kept.add(event.key)
    history = view(kept)
    return Assembled(
        history,
        tuple(e.key for e in events if e.key in kept),
        tuple(e.key for e in events if e.key not in kept),
        measure(history),
    )


def text(event: LogEvent, log: EventLog) -> str:
    """An event's readable text; for a ``read_event`` result, the part it read, as the investigator was shown it (the
    pointer the log stores when the event read is not in ``log``)."""
    read = event.event.read if isinstance(event.event, ToolFinished) else None
    if read is not None and read.event in log.by_key:
        return log.part(read)
    return event.text


def render(event: LogEvent, content: str) -> str:
    """An event as the view shows it: its key, kind and call, then its content."""
    head = f"[{event.key}] {event.kind}" + (f" · {event.title}" if event.title else "")
    return f"{head}\n{content}" if content else head


def directory_line(event: LogEvent, content: str) -> str:
    """What the directory says of an event not shown: its key, kind, call, size, the citation keys it shows and its
    first line."""
    parts = [event.key, event.kind]
    if event.title:
        parts.append(event.title)
    parts.append(f"{len(content):,} characters")
    keys = citation_keys(content)
    if keys:
        more = f" +{len(keys) - KEYS_LISTED} more" if len(keys) > KEYS_LISTED else ""
        parts.append(f"keys {', '.join(keys[:KEYS_LISTED])}{more}")
    first = content.split("\n", 1)[0]
    if first:
        clipped = first if len(first) <= FIRST_LINE_CHARS else first[: FIRST_LINE_CHARS - 1] + "…"
        parts.append(clipped if event.kind == "tool_finished" else f"begins: {clipped}")
    return "- " + " · ".join(parts)


def citation_keys(content: str) -> list[str]:
    """The citation keys (``D#``, ``H#``, ``S#``) ``content`` shows in brackets, each once, by kind then number."""
    found = {k for span in _BRACKETED.findall(content) for k in _KEY.findall(span)}
    return sorted(found, key=lambda k: ("DHS".index(k[0]), int(k[1:])))
