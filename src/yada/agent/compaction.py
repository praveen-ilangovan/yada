"""Generic compaction: the deterministic reducer the harness falls back on when curating fails (``context``).

Given the complete eligible history and the token budget left for it, the compactor decides how to reduce it, and
returns the view it made (``Reduction``), or ``None`` when it cannot make one that fits. Its strategy:

1. results are replaced, oldest first across the whole history, by stubs (``results.stub``: the key and a short
   description), until the history fits; every result is within scope, the latest round's too;
2. at most ``max_stubs`` stubs are kept: beyond them, the earliest steps whose results are all stubs are left out
   entirely (a step is a model message and its results, so no call loses its result);
3. then earlier turns are left out, whole, oldest first.

When anything was left out, a note ending the investigation state says that it is kept and how to reach it
(``list_events``, ``search_events``, ``read_event``). Every model message keeps its reasoning. The compactor never
changes the log, and nothing of it is recorded: the same history and budget always give the same view.
"""

import math
from collections.abc import Sequence
from dataclasses import replace

from yada.agent import results
from yada.agent.context import MESSAGE_OVERHEAD, History, Item, Reduction, estimate
from yada.llm import Role
from yada.units import approximate_tokens

MAX_STUBS = 10
"""The most stubs a view keeps by default: beyond them, the earliest steps whose results are all stubs are left out
entirely (the log keeps them; the investigation state says how to find them)."""


def compact(history: History, budget: int, calibration: float = 1.0, max_stubs: int = MAX_STUBS) -> Reduction | None:
    """A view of ``history`` within ``budget`` tokens (estimated, then calibrated), or ``None`` when none fits."""

    def size(view: Reduction) -> int:
        kept = [
            replace(it.message, content=it.stub) if i in view.stubbed and it.stub is not None else it.message
            for i, it in enumerate(history.items)
            if i not in view.dropped
        ]
        note = MESSAGE_OVERHEAD + approximate_tokens(view.note) + 1 if view.note else 0  # with the state, or its own
        return math.ceil((estimate(kept) + note) * calibration)

    items = history.items
    stubbed: set[int] = set()
    for index in (i for i, item in enumerate(items) if item.stub is not None):
        if size(_view(items, stubbed, set(), 0)) <= budget:
            break
        stubbed.add(index)
    dropped = _bound(items, stubbed, max_stubs)
    left_out = 0
    while left_out < history.turns and size(_view(items, stubbed, dropped, left_out)) > budget:
        dropped |= {i for i, n in enumerate(history.owner) if n == left_out}  # the oldest earlier turn, whole
        left_out += 1
    view = _view(items, stubbed, dropped, left_out)
    return view if size(view) <= budget else None


def _view(items: Sequence[Item], stubbed: set[int], dropped: set[int], left_out: int) -> Reduction:
    """The view, with its note when anything was left out: the keys of the results whose steps were left out."""
    note = ""
    if stubbed:
        steps = [k for i in sorted(dropped) if (k := items[i].key) is not None]
        note = results.left_out(steps)
    return Reduction(frozenset(stubbed), frozenset(dropped), left_out, note)


def _bound(items: Sequence[Item], stubbed: set[int], max_stubs: int) -> set[int]:
    """The messages to leave out so that at most ``max_stubs`` stubs are kept: the history's earliest steps (a model
    message and its results) whose results are all stubs, oldest first."""
    dropped: set[int] = set()
    steps = sorted({items[i].round for i in stubbed if items[i].round >= 0})
    for step in steps:
        if len(stubbed - dropped) <= max_stubs:
            break
        members = [i for i, it in enumerate(items) if it.round == step and it.message.role is Role.TOOL]
        if not all(i in stubbed for i in members):
            break
        dropped |= {step, *members}
    return dropped
