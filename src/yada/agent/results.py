"""Tool results: every one kept whole and keyed, shown within the room its call was given, and read again on request.

- **Kept whole.** A tool result is recorded in full in the session's event log (``ToolFinished.content``), however
  much of it the model was shown; nothing in it is ever discarded.
- **Keyed.** A result is an event of the session's log, and its key is that event's reference ``E#``: its position in
  the log (``E1`` the session's first event), the key the event tools use (``eventlog``). The log is append-only, so
  a key never changes; it is derived, not stored.
- **Shown within a share of the context.** The harness gives each call of a round of tool calls an equal share of
  the room the next model call has for results (in tokens). A result larger than its share is shown in part: its
  start (cut at a line end where one falls in the second half) and the character it continues at. How much was shown
  is recorded with the result (``ToolFinished.shown``), so the context is rebuilt with exactly the same view.
- **Read again.** ``read_event`` (``eventlog``, run by the harness) reads any event, results included, from any
  character, without calling the result's tool again; it records only which event and characters it showed.
- **Left out.** A result compacted out of the context (``context``) is replaced by a stub: its key and a short
  description (``stub``).

The notebook is separate: it holds what the model chooses to write, never raw results.
"""

import math
from collections.abc import Sequence

from yada.agent.events import EventRead

CHARS_PER_TOKEN = 4
"""As ``approximate_tokens`` estimates: a share in tokens is this many characters (before calibration)."""
DESCRIPTION_CHARS = 160
"""The most of a result's first line its stub keeps."""


def key(number: int) -> str:
    """The reference of the session's ``number``-th event (from 1)."""
    return f"E{number}"


def view(number: int, content: str, shown: int | None) -> str:
    """The result as the model is shown it: its key, then all of it (``shown`` ``None``) or its first ``shown``
    characters and where it continues."""
    label = key(number)
    if shown is None or shown >= len(content):
        return f"[{label}] {content}"
    return f"[{label}] {content[:shown]}{_continues(label, shown, len(content))}"


def fit(number: int, content: str, share: int, calibration: float = 1.0) -> int | None:
    """How much of ``content`` its view shows within ``share`` tokens: ``None``, all of it, or the characters it is
    cut after (none, when the share cannot hold even the key and where it continues)."""
    room = chars_within(share, calibration)
    if len(view(number, content, None)) <= room:
        return None
    label = key(number)
    reserve = len(f"[{label}] ") + len(_continues(label, len(content), len(content)))
    return _cut(content, room - reserve)


def chars_within(share: int, calibration: float = 1.0) -> int:
    """The most characters whose estimate, calibrated, is within ``share`` tokens."""
    return max(0, math.floor(share / calibration)) * CHARS_PER_TOKEN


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
        steps = f" The earliest steps of this turn are left out of the conversation, with their results ({span})."
    return (
        f"Tool results left out to save context are kept whole.{steps} list_events, search_events and read_event "
        "reach every event of the session by its key [E#]."
    )


def _continues(label: str, shown: int, total: int) -> str:
    return "\n" + _rest(label, shown, total)


def _rest(label: str, shown: int, total: int) -> str:
    """The note ending a part of a result that does not reach its end: the character it continues at."""
    return f"([{label}] continues at character {shown} of {total})"


def _cut(text: str, limit: int) -> int:
    """Where to cut ``text`` to at most ``limit`` characters: at a line end in the second half, if there is one."""
    if limit <= 0:
        return 0
    at = text.rfind("\n", limit // 2, limit)
    return at if at > 0 else limit
