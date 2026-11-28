"""What a session's event log says: its turns, their state, its reference keys, findings and memory.

Everything here is derived from the events alone (in order, each with its turn number), never stored:
the log is the record, and these are views of it.

- ``turns``: each turn's question, events and state: ``FINISHED`` (answered or not found), ``PAUSED``
  (stopped at a limit, by the harness) or ``INTERRUPTED`` (stopped otherwise, e.g. the process ended);
- ``references``: the session's keys and reading cursors, replayed from the events that added them;
- ``replay_notes``: the session's investigation memory (notes, content shown), replayed
  from the tool results that changed it, and from the curated histories that showed content again
  (``curated_shown``, derived from the events they were drawn from);
- ``findings``: what finished turns established, as their structured final answers state it (each with
  the FEU or block keys (S#) the model gave for it);
- ``conversation``: earlier turns for the model's next turn: the most recent verbatim, and a memory
  of all of them (questions and findings) for the system prompt;
- ``token_usage``: the tokens a turn's (or the session's) model calls used, across all its runs, the investigating
  model's and the curator's apart, as the providers reported them.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

from yada.agent.context import PriorTurn
from yada.agent.events import (
    Curated,
    CurationFailed,
    ModelResponded,
    Outcome,
    ToolFinished,
    TurnEvent,
    TurnFinished,
    TurnPaused,
    TurnStarted,
)
from yada.agent.refs import References
from yada.investigation import Extent, InvestigationMemory, MemoryEntry, Shown
from yada.llm import NO_USAGE, Usage

MEMORY_CHARS = 6000
"""The most text the memory of earlier turns takes (the most recent turns are kept)."""
STATEMENT_CHARS = 400


@dataclass(frozen=True, slots=True)
class TokenUsage:
    """Tokens model calls used (input, output, cached input), as the providers reported them: the investigating
    model's and the curator's apart. A count is ``None`` when no call reported it."""

    investigator: Usage = NO_USAGE
    curator: Usage = NO_USAGE

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        return TokenUsage(self.investigator + other.investigator, self.curator + other.curator)


def token_usage(events: Sequence[TurnEvent]) -> TokenUsage:
    """What ``events``' model calls used: every response's (``ModelResponded``) and every curation's (``Curated``,
    ``CurationFailed``), whichever run made them."""
    investigator = curator = NO_USAGE
    for event in events:
        if isinstance(event, ModelResponded):
            investigator += event.usage
        elif isinstance(event, Curated | CurationFailed):
            curator += event.usage
    return TokenUsage(investigator, curator)


class TurnState(StrEnum):
    FINISHED = "finished"
    PAUSED = "paused"
    INTERRUPTED = "interrupted"


@dataclass(frozen=True, slots=True)
class Turn:
    number: int
    """1-based, in the session."""
    events: tuple[TurnEvent, ...]

    @property
    def question(self) -> str:
        started = self.events[0]
        assert isinstance(started, TurnStarted)
        return started.question

    @property
    def finished(self) -> TurnFinished | None:
        return next((e for e in self.events if isinstance(e, TurnFinished)), None)

    @property
    def state(self) -> TurnState:
        if self.finished is not None:
            return TurnState.FINISHED
        return TurnState.PAUSED if isinstance(self.events[-1], TurnPaused) else TurnState.INTERRUPTED

    @property
    def outcome(self) -> Outcome | None:
        """How it finished, or why it paused (``None`` when interrupted)."""
        finished = self.finished
        if finished is not None:
            return finished.outcome
        last = self.events[-1]
        return last.outcome if isinstance(last, TurnPaused) else None

    @property
    def tool_calls(self) -> int:
        return sum(isinstance(e, ToolFinished) for e in self.events)

    @property
    def model_calls(self) -> int:
        return sum(isinstance(e, ModelResponded) for e in self.events)

    @property
    def usage(self) -> TokenUsage:
        """The tokens the turn's model calls used, across all its runs."""
        return token_usage(self.events)


@dataclass(frozen=True, slots=True)
class Finding:
    turn: int
    statement: str
    """As the model stated it in its final answer."""
    keys: tuple[str, ...]
    """The FEU or block keys (S#) the model gave for it (none, possibly, when the documents did not answer)."""


def turns(events: Sequence[tuple[int, TurnEvent]]) -> list[Turn]:
    """The turns of a log of ``(turn number, event)``, in order. Raises ``ValueError`` if a turn does not
    begin with ``TurnStarted``."""
    grouped: dict[int, list[TurnEvent]] = {}
    for number, event in events:
        grouped.setdefault(number, []).append(event)
    result = []
    for number in sorted(grouped):
        if not isinstance(grouped[number][0], TurnStarted):
            raise ValueError(f"turn {number} of the log does not begin with its question")
        result.append(Turn(number, tuple(grouped[number])))
    return result


def references(turns: Sequence[Turn]) -> References:
    """The keys and reading cursors ``turns`` assigned, replayed in order."""
    refs = References()
    for turn in turns:
        for event in turn.events:
            if isinstance(event, TurnStarted | ToolFinished):
                refs.apply(event.changes)
    return refs


def replay_notes(turns: Sequence[Turn], notes: InvestigationMemory) -> InvestigationMemory:
    """``notes`` with the changes ``turns``' tool calls made to the investigation memory replayed in order, and the
    content their curated histories showed again."""
    numbered: dict[str, TurnEvent] = {}
    for turn in turns:
        for event in turn.events:
            numbered[f"E{len(numbered) + 1}"] = event
            if isinstance(event, ToolFinished):
                notes.apply(event.notes)
            elif isinstance(event, Curated):
                notes.apply(curated_shown(event, numbered))
    return notes


def shown_again(event: TurnEvent, whole: bool) -> tuple[Shown, ...]:
    """What showing ``event`` again shows of the documents: a tool result's own content, as its call recorded it
    (``Shown``), when all of it is shown again (``whole``), else each of its blocks partially. Nothing for any other
    event, or for a read's result, which does not repeat what it read."""
    if not isinstance(event, ToolFinished) or event.read is not None:
        return ()
    return tuple(
        Shown(entry.document_id, entry.block_ids, entry.extent if whole else Extent.PARTIAL)
        for entry in event.notes
        if isinstance(entry, Shown)
    )


def curated_shown(curated: Curated, events: Mapping[str, TurnEvent]) -> tuple[MemoryEntry, ...]:
    """What a curated history showed again: the content of the events it was drawn from (``events``, by key), whole
    when it was not condensed, partially when it was."""
    return tuple(
        entry
        for key in curated.references
        if (event := events.get(key)) is not None
        for entry in shown_again(event, curated.condensed == 0)
    )


def findings(turns: Sequence[Turn]) -> list[Finding]:
    """What the finished ``turns`` established, in order: their final answers' findings."""
    return [
        Finding(turn.number, finding.text, finding.citations)
        for turn in turns
        if (finished := turn.finished) is not None
        for finding in finished.findings
    ]


def conversation(turns: Sequence[Turn], recent: int) -> tuple[list[PriorTurn], str]:
    """For the next turn: the last ``recent`` finished turns verbatim (question and answer), and the memory
    of all finished turns (each question, how it ended, and its findings), the most recent within
    ``MEMORY_CHARS``."""
    done = [t for t in turns if t.finished is not None]
    prior = [PriorTurn(t.question, t.finished.answer) for t in done[-recent:] if t.finished] if recent else []
    by_turn: dict[int, list[Finding]] = {}
    for finding in findings(done):
        by_turn.setdefault(finding.turn, []).append(finding)
    blocks: list[str] = []
    used = 0
    for turn in reversed(done):
        assert turn.finished is not None
        lines = [f'- Turn {turn.number}: "{_clip(turn.question)}" ({turn.finished.outcome.value.replace("_", " ")})']
        lines += [
            f"  - {_clip(f.statement)}" + (f" [{', '.join(f.keys)}]" if f.keys else "")
            for f in by_turn.get(turn.number, [])
        ]
        block = "\n".join(lines)
        if used + len(block) > MEMORY_CHARS and blocks:
            break
        blocks.append(block)
        used += len(block)
    return prior, "\n".join(reversed(blocks))


def _clip(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= STATEMENT_CHARS else text[: STATEMENT_CHARS - 1] + "…"
