"""Tool results: every one kept whole and keyed, shown whole, and read again on request.

- **Kept whole.** A tool result is recorded in full in the session's event log (``ToolFinished.content``); nothing in
  it is ever discarded.
- **Keyed.** A result is an event of the session's log, and its key is that event's reference ``E#``: its position in
  the log (``E1`` the session's first event), the key the event tools use (``eventlog``). The log is append-only, so
  a key never changes; it is derived, not stored.
- **Shown whole.** The model is shown every result whole (``view``). Only when the context does not fit its budget,
  and curating it failed, is a result replaced by its stub (``context``).
- **Read again.** ``read_event`` (``eventlog``, run by the harness) reads any event, results included, from any
  character, without calling the result's tool again; it records only which event and characters it showed.

The notebook is separate: it holds what the model chooses to write, never raw results.
"""

from collections.abc import Sequence

from yada.agent.events import EventRead

DESCRIPTION_CHARS = 160
"""The most of a result's first line its stub keeps."""


def key(number: int) -> str:
    """The reference of the session's ``number``-th event (from 1)."""
    return f"E{number}"


def view(number: int, content: str) -> str:
    """The result as the model is shown it: its key, then all of it."""
    return f"[{key(number)}] {content}"


def stub(number: int, content: str) -> str:
    """What replaces a result's view when it is left out to save context: its key and the start of its first line."""
    first = content.split("\n", 1)[0]
    if len(first) > DESCRIPTION_CHARS:
        first = first[: DESCRIPTION_CHARS - 1] + "…"
    return f"[{key(number)} left out: {first}]"


def read_stub(read: EventRead) -> str:
    """What replaces a part read with ``read_event`` when it is left out to save context."""
    return f"[read_event of {read.event}, characters {read.start}-{read.end}, left out]"


def left_out(dropped: Sequence[str]) -> str:
    """The note that ends a compacted context (in its investigation state): results left out are kept and can be
    reached; ``dropped`` are the keys of the results whose steps were left out entirely."""
    steps = ""
    if dropped:
        span = dropped[0] if len(dropped) == 1 else f"{dropped[0]}-{dropped[-1]}"
        steps = f" The earliest steps are left out of the conversation, with their results ({span})."
    return (
        f"Tool results left out to save context are kept whole.{steps} list_events, search_events and read_event "
        "reach every event of the session by its key [E#]."
    )
