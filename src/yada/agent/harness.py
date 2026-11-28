"""The agent harness: one turn of an investigation, driven by the model and recorded as it goes.

``Agent.run`` answers a question about a collection with an ``Llm`` and a ``Toolbox``, and depends on
nothing else: not the CLI, not a provider, not storage. Everything it does is recorded in a ``TurnLog``
(see ``events``) **before** it moves on: a tool call before it is executed, its result as soon as it
completes, each model response as it arrives. The run is a loop over that log; each pass looks at what
was recorded last and does the next unfinished thing:

- tool calls of the last model response without a recorded result are executed (one at a time, each
  recorded), and recorded results are reused, never executed again. Each call of the round is given an equal share
  of the room the next call has for results (``share``); its result is recorded whole, with how much of it fits that
  share (``results``). The event tools (``eventlog``: ``list_events``, ``search_events``, ``read_event``) are run by
  the harness over the session's events; ``read_event`` records only which event and characters it showed;
- the model finishes by calling ``submit_answer`` (``final.SPEC``), which the harness offers with the
  toolbox's tools at every step: there is no separate phase without tools. The submission is validated
  against the session's keys (see ``final``). Accepted, it is the ``TurnFinished`` (answer, findings,
  citations, problems), and the turn is over; refused, its problems are the call's result and the model
  goes on with all its tools. A submission that is no answer at all is always refused; one whose
  citations do not check out is refused once, then accepted with its problems recorded;
- a reply without tool calls is not an answer: the turn finalises (``Finalising``): the model is told to submit,
  and offered only ``submit_answer``, for at most ``finalisation_attempts`` calls (else the turn pauses
  ``UNSUBMITTED``). A refused submission returns it to investigating, with all its tools and the refusal's reasons;
- a response cut off at the output limit is recorded but never shown again, and its tool calls are never run. The
  model is told so (``Retrying``) and asked once more, a call that counts toward the run's steps (or its finalisation
  attempts, while finalising) like any other; if that response is cut off too, the turn pauses ``TRUNCATED``. A run
  resuming after a cut-off response tells the model and asks once more in the same way. Nothing is continued from a
  partial response, and the output limit is never raised;
- a model call whose response cannot be used (``LlmGenerationError``: a tool call its provider could not parse, or
  whose arguments are not an object, and the like) is recorded (``ModelFailed``) and asked once more, a call that counts
  toward the run's steps (or finalisation attempts) like any other; if that fails too, the turn pauses
  ``MODEL_FAILED``. A resumed run asks once more in the same way. Any other error is raised at once, as before, the log
  left for a later run to resume (the provider has already retried what it can: rate limits, transient failures);
- otherwise the model is asked for its next step, with the working context (see ``context``).

With a context curator (``curation``), the turn's history is curated instead of compacted. Before each model call
the harness checks whether the complete input fits the call's budget; when it does not, the curator, with tools over
the session's original event log, curates a history within the room the budget leaves beyond everything else the
call's context holds (the last model message and its results included, which are always shown as they are), and the
harness records it (``Curated``) and shows it in place of the turn's messages before that last model message; the
messages after it are appended as they come, until the input no longer fits and the log is curated again (always the
original log, never an earlier curation). A curation that fails within the execution limits is recorded
(``CurationFailed``) and the call's context is compacted instead, as without a curator.

Whether the history is compacted or curated, the model is offered the same tools, the event tools it shares with the
curator among them (``list_events``, ``read_event``, ``search_events``): every event of the session's original log,
read in full by its key ``E<n>`` (the keys a curated history names), as readable text or in its stored form.

Logs from earlier versions may hold ``FinalRequested`` (the request for a final answer without tools):
it is shown to the model as it was sent, and the turn goes on as any other.

The investigation's memory (``yada.investigation.InvestigationMemory``: the session's notes and what was
examined) is changed only by tools, and each tool call's changes are recorded with its result, like the
keys it assigns: replaying the log rebuilds the memory exactly, and changes of a call that was not
recorded are discarded. The harness never puts notes into the model's context: the model reads them with
its tools when it chooses.

The memory keeps what content was shown for the session and for the turn: each run begins the turn in it
(``begin_turn``) before replaying the turn's recorded calls, so the turn's starts empty with every question.
The turn's content coverage is shown to the model once, as the investigation state ending each call's context
(a message of its own), measured from what the memory holds for that call; tool results never carry it. Until
some content has been shown this turn, there is none. The FEUs the searches and listings returned this turn
(``retrieved.TurnRetrieval``), from which they say how many they return for the first time, likewise belong to the
turn: each run replays only this turn's recorded calls into it. The investigation state begins with the run's
investigation steps, how many are used and how many remain (``STEPS``), on every call.

So ``run`` on a log that stopped anywhere, even partway through a response's tool calls and in another
process, continues exactly there. A run makes at most ``max_steps`` model calls investigating, and at most
``finalisation_attempts`` finalising, each budget its own: finalising never uses investigation steps, and a
refused submission returns to investigating with the steps that run has left. When a limit, the context or the
output limit is reached, the turn is paused, not forced to an answer: the run returns that outcome and ``run``
on the same log continues it, with fresh allowances. Errors other than
the model's tool mistakes (the LLM or the search becoming unavailable) are raised, with the log intact
for a later run to resume.
"""

import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cache

from yada.agent import final, results
from yada.agent.budget import BudgetPolicy, BudgetRequest, CallBudget, FixedBudget
from yada.agent.context import (
    MAX_STUBS,
    MESSAGE_OVERHEAD,
    Context,
    ContextFullError,
    CuratedView,
    PriorTurn,
    build_context,
    essential_tokens,
    latest_round_start,
)
from yada.agent.curation import Curation, Curator, curate, present
from yada.agent.eventlog import (
    EVENT_TOOLS,
    READ_EVENT,
    EventLimits,
    EventLog,
    EventToolError,
    LogEvent,
    event_log,
    log_events,
    unknown_tool,
)
from yada.agent.eventlog import specs as event_specs
from yada.agent.events import (
    CallBudgeted,
    Curated,
    CurationFailed,
    EventRead,
    Finalising,
    Finding,
    ModelFailed,
    ModelResponded,
    Outcome,
    Retrying,
    ToolFinished,
    ToolStarted,
    TurnEvent,
    TurnFinished,
    TurnLog,
    TurnPaused,
    TurnStarted,
)
from yada.agent.history import TokenUsage, Turn, curated_shown, shown_again, token_usage
from yada.agent.prompt import Prompt, assemble
from yada.agent.refs import RefChanges, References, RefKind
from yada.agent.retrieved import Retrieved, TurnRetrieval
from yada.agent.toolbox import Described, Toolbox
from yada.exceptions import YadaException
from yada.ids import BlockId, DocumentId
from yada.investigation import (
    Extent,
    InvestigationMemory,
    MemoryEntry,
    Note,
    Shown,
    Source,
    create_investigation_memory,
)
from yada.llm import Llm, LlmGenerationError, LlmModel, StopReason, ToolCall, ToolSpec, Usage
from yada.units import approximate_tokens

SHARE_SLACK = 64
STEPS = "[Investigation steps, kept by YADA: {used} of this run's {limit} used, {remaining} remaining]"
"""How many investigation steps (model calls) the run has used and has left, in the investigation state."""
RETRY = (
    "Your last response reached the output limit{limit} before it was complete, so it was discarded: none of its tool "
    "calls were run. Respond again, keeping your reasoning and your response within the limit."
)
"""What the model is told before it is asked once more after a response cut off at the output limit (``Retrying``)."""
"""Tokens of a round's room kept back from its shares: the investigation state's size changes a little with what the
round returns, and estimates are rounded."""


@dataclass(frozen=True, slots=True)
class AgentLimits:
    max_steps: int = 8
    """The most model calls one run makes investigating (a resumed run has its own allowance); finalising calls
    are not counted."""
    budget: BudgetPolicy = field(default_factory=FixedBudget)
    """How much each model call may send and receive, within the model's bounds (``yada.agent.budget``)."""
    events: EventLimits = field(default_factory=EventLimits)
    """The event tools' limits (``eventlog``)."""
    max_stubs: int = MAX_STUBS
    """The most stubs of left-out results a call's context keeps (``context``)."""
    finalisation_attempts: int = 2
    """The most model calls finalisation makes (in one run) before the turn pauses ``UNSUBMITTED``; its own
    budget, apart from ``max_steps``."""

    def __post_init__(self) -> None:
        if self.max_steps < 1:
            raise ValueError("max_steps must be at least 1")
        if self.finalisation_attempts < 1:
            raise ValueError("finalisation_attempts must be at least 1")
        if self.max_stubs < 0:
            raise ValueError("max_stubs must not be negative")


@dataclass(frozen=True, slots=True)
class ModelCalling:
    """The harness is asking the model for step ``step`` of this run (not recorded: nothing happened yet)."""

    step: int
    context_tokens: int
    elided: int


@dataclass(frozen=True, slots=True)
class Resuming:
    """A run continues a turn that had started (not recorded: it changes nothing)."""

    question: str
    tool_results: int
    """Recorded tool results, which are reused."""


AgentNotice = TurnEvent | ModelCalling | Resuming
Observer = Callable[[AgentNotice], None]


def no_notices(notice: AgentNotice) -> None:
    """The default ``Observer``: ignores everything."""


@dataclass(frozen=True, slots=True)
class TurnResult:
    """How a run of a turn ended."""

    outcome: Outcome
    answer: str | None
    """The final answer, when the turn is finished."""
    findings: tuple[Finding, ...]
    """What the turn established, each with the FEU or block keys (S#) the model gave for it."""
    citations: tuple[Described, ...]
    """The passages the findings cite that check out, in order of first citation, each resolved from its entity
    (document, blocks, unit, pages): derived from the findings, never stored."""
    problems: tuple[str, ...]
    """What in the final answer did not validate (none when its citations check out)."""
    steps: int
    """Model calls this run made."""
    tools_run: int
    """Tool calls this run executed (results reused from the log are not executed again)."""
    usage: Usage
    """Tokens this run's model calls used, as the provider reported them."""
    turn_usage: TokenUsage
    """Tokens the whole turn's model calls used, across all its runs (this one included): the investigating model's
    and the curator's, as the providers reported them."""
    model: LlmModel | None
    """The model that made the turn's last response."""

    @property
    def finished(self) -> bool:
        return self.outcome.finished

    @property
    def citations_valid(self) -> bool:
        """Whether the final answer validated: its keys all name passages shown in the session, consistently
        (see ``final.validate``). Whether the passages support it is not checked."""
        return self.finished and not self.problems


class Agent:
    """Runs turns of investigations with one LLM and one toolbox."""

    def __init__(
        self,
        llm: Llm,
        toolbox: Toolbox,
        limits: AgentLimits = AgentLimits(),
        observer: Observer = no_notices,
        memories: Callable[[], InvestigationMemory] = create_investigation_memory,
        curator: Curator | None = None,
    ) -> None:
        self._llm = llm
        self._curator = curator
        self._toolbox = toolbox
        self._limits = limits
        self._observer = observer
        self._memories = memories

    def run(
        self,
        log: TurnLog,
        refs: References,
        question: str | None = None,
        prior: Sequence[PriorTurn] = (),
        memory: str = "",
        notes: InvestigationMemory | None = None,
        earlier: Sequence[Turn] = (),
    ) -> TurnResult:
        """Start the turn in ``log`` with ``question``, or (``question`` ``None``) continue it where it stopped.

        ``refs`` holds the session's keys from before this turn; this turn's recorded keys are replayed
        into it. ``prior`` are the session's recent earlier turns, given to the model verbatim (as far as
        the context allows); ``memory`` summarises its earlier turns (their questions and findings) in
        the system prompt. ``notes`` is the session's investigation memory from before this turn (a new,
        empty one when ``None``); this turn's recorded changes are replayed into it. ``earlier`` are the
        session's earlier turns in full, for the event tools (this turn follows the last). Raises
        ``ValueError`` (a question for a started turn, or none for a new one), ``LlmError`` or errors of
        the tools' services; the log keeps everything recorded so far.
        """
        events = list(log.events())
        notes = notes if notes is not None else self._memories()
        notes.begin_turn()  # what this turn shows is counted from here
        retrieved = retrieval(events)  # this turn's alone: every turn starts with nothing returned
        if not events:
            if question is None or not question.strip():
                raise ValueError("a new turn needs a question")
            collection = self._toolbox.collection()
            self._record(log, TurnStarted(question.strip(), collection, refs.take_changes()))
        elif question is not None:
            raise ValueError("this turn has started already: continue it without a question")
        else:
            numbered = _numbered([*(turn.events for turn in earlier), events])
            for event in events:
                if isinstance(event, TurnStarted | ToolFinished):
                    refs.apply(event.changes)
                if isinstance(event, ToolFinished):
                    notes.apply(event.notes)
                elif isinstance(event, Curated):  # the content its history showed again
                    notes.apply(curated_shown(event, numbered))
            started = events[0]
            if isinstance(started, TurnStarted) and not any(isinstance(e, TurnFinished) for e in events):
                self._observer(Resuming(started.question, sum(isinstance(e, ToolFinished) for e in events)))
        return _Run(self, log, refs, notes, retrieved, prior, memory, earlier).go()

    def _record(self, log: TurnLog, event: TurnEvent) -> None:
        log.append(event)
        self._observer(event)


class _Run:
    """One run of a turn: the loop over its log."""

    def __init__(
        self,
        agent: Agent,
        log: TurnLog,
        refs: References,
        notes: InvestigationMemory,
        retrieved: TurnRetrieval,
        prior: Sequence[PriorTurn],
        memory: str,
        earlier: Sequence[Turn] = (),
    ) -> None:
        self.agent, self.log, self.refs, self.notes, self.prior = agent, log, refs, notes, prior
        self.retrieved = retrieved
        self.earlier = tuple(earlier)
        self.events_before = sum(len(turn.events) for turn in self.earlier)  # events are numbered across the session
        self.memory = memory
        self.first_event = len(log.events())  # events from here on are this run's
        self.steps = 0  # every model call of the run (finalising included), as reported
        self.investigation_steps = 0  # the model calls of the run that count toward max_steps
        self.tools_run = 0
        self.input_tokens = self.output_tokens = 0
        self.calibration = 1.0
        self.bounds: LlmModel | None = None  # the model and its bounds, asked once per run

    def go(self) -> TurnResult:
        while True:
            events = list(self.log.events())
            finished = next((e for e in events if isinstance(e, TurnFinished)), None)
            if finished is not None:
                return self.result(finished.outcome, events)
            response, at = _last_response(events)
            failed = _failed(events, at)
            outcome: Outcome | None
            if failed:  # the last model call's response could not be used: asked once more, then the turn pauses
                retried = len(failed) > 1 and failed[-1] >= self.first_event
                outcome = Outcome.MODEL_FAILED if retried else self.ask(events)
            elif response is not None and response.stop is StopReason.LENGTH:
                if any(isinstance(e, Retrying) for e in events[at + 1 :]):  # told: ask once more
                    outcome = self.ask(events)
                elif at >= self.first_event and _retried(events, at):  # this run's retry was cut off too
                    outcome = Outcome.TRUNCATED
                else:  # tell the model, then ask once more
                    limit = _output_limit(events, at)
                    told = RETRY.format(limit=f" ({limit} tokens, reasoning included)" if limit else "")
                    self.agent._record(self.log, Retrying(told))
                    outcome = None
            elif response is not None and response.message.tool_calls:
                pending = _unfinished(response.message.tool_calls, events[at + 1 :])
                outcome = self.execute(pending, events) if pending else self.ask(events)
            elif response is not None and at == len(events) - 1:  # replied without a tool: not an answer
                self.agent._record(self.log, Finalising(final.FINALISE))  # (again, if it was finalising already)
                outcome = None
            else:
                outcome = self.ask(events)
            if outcome is not None:
                if not outcome.finished:
                    self.agent._record(self.log, TurnPaused(outcome))
                return self.result(outcome, list(self.log.events()))

    def execute(self, calls: Sequence[ToolCall], events: Sequence[TurnEvent]) -> Outcome | None:
        """Run ``calls``, recording each before and after: a call started but not finished is run again. A
        submission that is accepted finishes the turn (the calls after it are not run)."""
        started = {e.call.id for e in events if isinstance(e, ToolStarted)}
        finalising = _finalisation(events) is not None
        share = cache(lambda: self.share(events))  # asked for when a result is first recorded
        for call in calls:
            if call.id not in started:
                self.agent._record(self.log, ToolStarted(call))
            if call.name == final.SUBMIT:
                outcome = self.submit(call, events, share)
                if outcome is not None:
                    return outcome
                continue
            if finalising:  # only submit_answer was offered: nothing else runs
                self.tools_run += 1
                self.finish(call.id, final.ONLY_SUBMIT.format(name=call.name), True, share)
                continue
            if call.name in EVENT_TOOLS:
                self.event_tool(call, share)
                continue
            offered = [spec.name for spec in self.tools(finalising=False)]
            if call.name not in offered:  # one error for every unknown name, listing every tool offered
                self.tools_run += 1
                self.finish(call.id, unknown_tool(call.name, offered), True, share)
                continue
            self.refs.take_changes()  # nothing should be pending; start clean
            self.notes.take_changes()
            self.retrieved.take_changes()
            presenting = _Presenting(self.notes)
            try:
                result = self.agent._toolbox.run(call, self.refs, presenting, self.retrieved)
                self.present(result.content, presenting.held, share)
            except BaseException:
                self.refs.discard_changes()  # keys not recorded must not exist: a resumed run assigns them again
                self.notes.discard_changes()  # nor notes: a resumed run makes them again
                self.retrieved.discard_changes()  # nor returned units: a resumed run returns them again
                raise
            self.tools_run += 1
            self.finish(
                call.id,
                result.content,
                result.failed,
                share,
                self.refs.take_changes(),
                self.notes.take_changes(),
                self.retrieved.take_changes(),
            )
        return None

    def present(self, content: str, held: Sequence[Shown], share: Callable[[], int]) -> None:
        """Record what a result showed of the documents (``held``, as its tool recorded it), as far as the model is
        shown the result: all of it as recorded when it is shown whole; when it is shown in part (``results.fit``),
        each item of it (a block or an FEU, from its key ``[S#]`` to the next item) as recorded if shown whole,
        partially if cut, and not at all if past the cut. A block no item of the result names is not counted."""
        number = self.events_before + len(self.log.events()) + 1  # the result about to be recorded
        cut = results.fit(number, content, share(), self.calibration)
        reached = None if cut is None else self.reached(content, cut)
        for entry in held:
            if reached is None:
                self.notes.record_shown(entry.document_id, entry.block_ids, entry.extent)
                continue
            for extent in (Extent.COMPLETE, Extent.PARTIAL):
                blocks = [b for b in entry.block_ids if reached.get(b) is extent]
                if blocks:  # whole: as recorded; cut: partially
                    self.notes.record_shown(
                        entry.document_id, blocks, entry.extent if extent is Extent.COMPLETE else extent
                    )

    def reached(self, content: str, cut: int) -> dict[BlockId, Extent]:
        """For each block an item of ``content`` names (by its key, at the start of a line), how much of the item
        the model is shown when ``content`` is cut after ``cut`` characters: all of it, part of it, or none."""
        starts = [m.start() for m in _ITEM.finditer(content)] + [len(content)]
        reached: dict[BlockId, Extent] = {}
        for match in _ITEM.finditer(content):
            ref = self.refs.get(match.group(1)) if match.group(1).startswith("S") else None
            if ref is None or match.start() >= cut:
                continue
            end = next(at for at in starts if at > match.start())
            extent = Extent.COMPLETE if end <= cut else Extent.PARTIAL
            for block_id in self.agent._toolbox.describe(ref).block_ids:
                if reached.get(block_id) is not Extent.COMPLETE:
                    reached[block_id] = extent
        return reached

    def share(self, events: Sequence[TurnEvent]) -> int:
        """The tokens of context each call of the last response's round is given for its result: the room the next
        model call's budget (``call_budget``) leaves beyond the smallest context compaction can make (every earlier
        result as its stub, at most ``max_stubs`` of them, earlier turns left out, the round's own results not yet
        in), less each result's message overhead and a little slack, divided equally among the round's calls; never
        more than there is, and nothing when there is no room (the context is full: AL-01). A share a result does not
        use is not given to another. A round resumed partway keeps the share its first results were given."""
        response, _ = _last_response(events)
        assert response is not None
        round_calls = {call.id for call in response.message.tool_calls}
        given = [e.share for e in events if isinstance(e, ToolFinished) and e.call_id in round_calls]
        if given and given[0] is not None:
            return given[0]
        budget = self.call_budget()
        started = events[0]
        assert isinstance(started, TurnStarted)
        tools = self.tools(finalising=False)  # the larger set: what the next call may offer
        # the status as it will be: listed even before anything is returned, as it will be after
        state = self.state(events, coverage=True)
        prompt = assemble(started.documents, tools, self.memory, state)
        essential = essential_tokens(
            prompt.system,
            started.question,
            events[1:],
            prompt.tools,
            self.calibration,
            prompt.state,
            prompt.summary,
            self.events_before + 2,  # events[1:]: the turn's events after its question
            round_calls,
            self.stored(),
            self.agent._limits.max_stubs,
        )
        overhead = math.ceil(len(round_calls) * MESSAGE_OVERHEAD * self.calibration) + SHARE_SLACK
        return max(0, (budget.prompt_tokens - essential - overhead) // len(round_calls))

    def curation(self, events: Sequence[TurnEvent]) -> tuple[Curated | None, int]:
        """The turn's latest curation, and how many there have been."""
        curations = [e for e in events if isinstance(e, Curated)]
        return (curations[-1] if curations else None), len(curations)

    def view(self, events: Sequence[TurnEvent], skip: bool = False) -> CuratedView | None:
        """The turn's latest curated history as shown, or ``None`` (none yet, or ``skip``: compacting instead)."""
        latest, _ = self.curation(events)
        if latest is None or skip:
            return None
        return CuratedView(latest.covers, present(latest.history, latest.references))

    def build(
        self, events: Sequence[TurnEvent], prompt: Prompt, prompt_tokens: int, curated: CuratedView | None
    ) -> Context:
        """The context for the next call within ``prompt_tokens`` (``build_context``), ``curated`` shown if given."""
        started = events[0]
        assert isinstance(started, TurnStarted)
        return build_context(
            prompt.system,
            self.prior,
            started.question,
            events[1:],
            prompt.tools,
            prompt_tokens,
            self.calibration,
            prompt.state,
            prompt.summary,
            self.events_before + 2,  # events[1:]: the turn's events after its question
            self.stored(),
            self.agent._limits.max_stubs,
            curated,
        )

    def curate(self, events: Sequence[TurnEvent], prompt: Prompt, prompt_tokens: int) -> bool:
        """Curate the session's original event log for the turn's question and record the outcome: ``Curated``
        (True), or ``CurationFailed`` (False: the call is compacted instead). The curated history may take the room
        the call's budget leaves beyond everything else its context holds."""
        curator = self.agent._curator
        assert curator is not None
        started = events[0]
        assert isinstance(started, TurnStarted)
        cut = latest_round_start(events[1:], self.events_before + 2, self.stored())
        needed = self.build(events, prompt, 10**9, self.view(events)).tokens
        others = self.build(events, prompt, 10**9, CuratedView(cut, "")).tokens  # everything but the history
        calibration = self.calibration

        def measure(text: str) -> int:
            return round(approximate_tokens(text) * calibration)

        def budget_for(references: Sequence[str]) -> int:
            return prompt_tokens - others - measure(present("", references))

        log = self.event_log(events)
        limit = self.agent._limits.max_steps
        try:
            outcome = curate(curator, started.question, log, budget_for, measure, limit)
        except YadaException as error:  # the curator's model unavailable or failing
            outcome = None
            failure = f"{type(error).__name__}: {error}"
        if isinstance(outcome, Curation):
            curated = Curated(
                cut,
                outcome.history,
                outcome.references,
                outcome.budget,
                outcome.condensed,
                outcome.selected_tokens,
                outcome.history_tokens,
                needed,
                len(log.events),
                outcome.unknown,
                curator.model,
                outcome.selection_steps,
                round(outcome.select_seconds, 1),
                round(outcome.condense_seconds, 1),
                outcome.usage,
            )
            self.agent._record(self.log, curated)
            numbered = _numbered([*(turn.events for turn in self.earlier), self.log.events()])
            self.notes.apply(curated_shown(curated, numbered))  # derived from the log: replayed the same way
            return True
        if outcome is None:
            failed = CurationFailed(failure, needed, len(log.events), curator.model, 0, 0.0, 0.0)
        else:
            failed = CurationFailed(
                outcome.reason,
                needed,
                len(log.events),
                curator.model,
                outcome.selection_steps,
                round(outcome.select_seconds, 1),
                round(outcome.condense_seconds, 1),
                outcome.usage,
            )
        self.agent._record(self.log, failed)
        return False

    def finish(
        self,
        call_id: str,
        content: str,
        failed: bool,
        share: Callable[[], int],
        changes: RefChanges | None = None,
        notes: tuple[MemoryEntry, ...] = (),
        retrieved: tuple[Retrieved, ...] = (),
        read: EventRead | None = None,
        keyed: bool = True,
    ) -> None:
        """Record a call's whole result, with how much of it the model is shown within its round's ``share`` (a keyed
        result), or the part of another result it read (``read``)."""
        tokens = share()
        shown = None
        if keyed and read is None:
            number = self.events_before + len(self.log.events()) + 1  # the event about to be recorded
            shown = results.fit(number, content, tokens, self.calibration)
        finished = ToolFinished(
            call_id, content, failed, changes or RefChanges(), notes, retrieved, shown, tokens, read
        )
        self.agent._record(self.log, finished)

    def call_budget(self) -> CallBudget:
        """The budget of the turn's next model call: as recorded (``CallBudgeted``, by an earlier run too), or asked of
        the budget policy once and recorded. Steps are counted across the turn."""
        events = self.log.events()
        step = sum(isinstance(e, ModelResponded) for e in events) + 1
        recorded = next((e for e in events if isinstance(e, CallBudgeted) and e.step == step), None)
        if recorded is not None:
            return CallBudget(recorded.prompt_tokens, recorded.output_tokens)
        if self.bounds is None:
            self.bounds = self.agent._llm.model()
        budget = self.agent._limits.budget.budget(self.bounds, BudgetRequest(step))
        self.agent._record(self.log, CallBudgeted(step, budget.prompt_tokens, budget.output_tokens))
        return budget

    def stored(self) -> dict[str, LogEvent]:
        """The session's events so far, by key (what ``read_event`` parts are rebuilt from)."""
        return {e.key: e for e in log_events([*(turn.events for turn in self.earlier), self.log.events()])}

    def tools(self, finalising: bool) -> list[ToolSpec]:
        if finalising:
            return [final.SPEC]  # finalising: only the submission
        return [
            *self.agent._toolbox.specs(),
            *event_specs(self.agent._limits.events),
            final.SPEC,
        ]

    def event_log(self, events: Sequence[TurnEvent]) -> EventLog:
        """The event tools over the session's events: its earlier turns', then ``events`` (this turn's)."""
        return event_log([*(turn.events for turn in self.earlier), events], self.agent._limits.events)

    def event_tool(self, call: ToolCall, share: Callable[[], int]) -> None:
        """Run an event tool over the session's events, this turn's as recorded so far (changing nothing), as the
        curator does. ``read_event`` shows a part within the call's share, and records only which event and
        characters it showed: no new result, and nothing repeated."""
        log = self.event_log(self.log.events())
        self.tools_run += 1
        if call.name != READ_EVENT:
            content = log.run(call.name, call.arguments)
            self.finish(call.id, content, content.startswith("error:"), share)
            return
        room = results.chars_within(share(), self.calibration)
        try:
            read = log.read(call.arguments)
            probe = log.part(EventRead(read.event, read.start, read.start, read.mode))
            read = log.read(call.arguments, max(1, room - len(probe) - 2 * len(str(read.end))))
        except EventToolError as error:
            self.finish(call.id, f"error: {error}", True, share, keyed=False)
            return
        target = log.by_key[read.event]
        whole = read.start == 0 and read.end == len(target.content(read.mode))
        self.notes.take_changes()  # nothing should be pending; start clean
        for again in shown_again(target.event, whole):  # what it shows of the documents, again
            self.notes.record_shown(again.document_id, again.block_ids, again.extent)
        self.finish(call.id, "", False, share, notes=self.notes.take_changes(), read=read, keyed=False)

    def ask(self, events: Sequence[TurnEvent]) -> Outcome | None:
        """The model's next step, or the outcome that pauses the turn."""
        finalisation = _finalisation(events)
        if finalisation is None and self.investigation_steps >= self.agent._limits.max_steps:
            return Outcome.STEP_LIMIT
        if finalisation is not None and finalisation >= self.agent._limits.finalisation_attempts:
            return Outcome.UNSUBMITTED
        started = events[0]
        assert isinstance(started, TurnStarted)
        budget = self.call_budget()
        tools = self.tools(finalisation is not None)
        state = self.state(events)
        prompt = assemble(started.documents, tools, self.memory, state)
        context = self.fitted(events, prompt, budget.prompt_tokens)
        if context is None:
            return Outcome.CONTEXT_LIMIT
        self.steps += 1
        if finalisation is None:
            self.investigation_steps += 1
        self.agent._observer(ModelCalling(self.steps, context.tokens, context.elided))
        try:
            response = self.agent._llm.chat(context.messages, tools, budget.output_tokens)
        except LlmGenerationError as error:  # recoverable: asked once more (``go``); any other error is raised
            self.agent._record(self.log, ModelFailed(str(error)))
            return None
        self.agent._record(self.log, ModelResponded(response.message, response.stop, response.usage, response.model))
        self.input_tokens += response.usage.input_tokens or 0
        self.output_tokens += response.usage.output_tokens or 0
        if response.usage.input_tokens and context.tokens:
            estimated = context.tokens / self.calibration
            self.calibration = max(1.0, response.usage.input_tokens / estimated)
        return None

    def state(self, events: Sequence[TurnEvent], coverage: bool = False) -> str:
        """The investigation state for the next model call: the run's investigation steps, used and remaining, then the
        turn's content coverage once any content has been shown (or ``coverage``: whatever it is, for sizing)."""
        limit = self.agent._limits.max_steps
        used = min(self.investigation_steps, limit)
        steps = STEPS.format(used=used, limit=limit, remaining=limit - used)
        if not coverage and not any(isinstance(e, ToolFinished) and _shows(e) for e in events):
            return steps  # nothing shown yet this turn: no all-zero snapshot
        shown = self.agent._toolbox.content_coverage(self.refs, self.notes)
        return f"{steps}\n\n{shown}" if shown else steps

    def fitted(self, events: Sequence[TurnEvent], prompt: Prompt, prompt_tokens: int) -> Context | None:
        """The context for the next call, ``None`` when it cannot fit. With a curator, an input that does not fit
        complete (it would be compacted) is curated first, then built again; when curating fails, compacted."""
        compacting = False
        if self.agent._curator is not None and not self.fits(events, prompt, prompt_tokens):
            compacting = not self.curate(events, prompt, prompt_tokens)
            events = list(self.log.events())
        try:
            return self.build(events, prompt, prompt_tokens, self.view(events, skip=compacting))
        except ContextFullError:
            return None

    def fits(self, events: Sequence[TurnEvent], prompt: Prompt, prompt_tokens: int) -> bool:
        """Whether the next call's complete input (the turn's curated history, if any, and what follows it) fits."""
        try:
            context = self.build(events, prompt, prompt_tokens, self.view(events))
        except ContextFullError:
            return False
        return context.elided == 0 and context.steps_left_out == 0 and context.left_out == 0

    def submit(self, call: ToolCall, events: Sequence[TurnEvent], share: Callable[[], int]) -> Outcome | None:
        """Finish the turn with the submitted answer, or refuse it (the call's result says why): always if it
        is no answer at all, once if its citations do not check out."""
        answer = final.check_submission(call.arguments, self.refs)
        if not answer.usable or (answer.problems and not _refused(events)):
            self.tools_run += 1
            self.finish(call.id, final.rejection(answer.problems), True, share)
            return None
        finished = TurnFinished(answer.outcome, answer.answer, answer.findings, answer.problems)
        self.agent._record(self.log, finished)
        return answer.outcome

    def result(self, outcome: Outcome, events: Sequence[TurnEvent]) -> TurnResult:
        finished = next((e for e in events if isinstance(e, TurnFinished)), None)
        response, _ = _last_response(events)
        citations: tuple[Described, ...] = ()
        if finished is not None:
            keys = dict.fromkeys(key for finding in finished.findings for key in finding.citations)
            refs = (self.refs.get(key) for key in keys)
            citations = tuple(
                self.agent._toolbox.describe(ref) for ref in refs if ref is not None and ref.kind is RefKind.PASSAGE
            )
        return TurnResult(
            outcome,
            finished.answer if finished is not None else None,
            finished.findings if finished is not None else (),
            citations,
            finished.problems if finished is not None else (),
            self.steps,
            self.tools_run,
            Usage(self.input_tokens, self.output_tokens),
            token_usage(events),
            response.model if response is not None else None,
        )


_ITEM = re.compile(r"^\s*\[([HS]\d+)\]", re.MULTILINE)
"""Where an item of a tool result begins: a section's or an FEU's or block's key at the start of a line."""


class _Presenting:
    """The investigation memory as a tool call sees it: every change goes through, but what the call records as shown
    is held (``held``) until the harness knows how much of its result reaches the model (``_Run.present``)."""

    def __init__(self, memory: InvestigationMemory) -> None:
        self.memory = memory
        self.held: list[Shown] = []

    def record_shown(self, document_id: DocumentId, block_ids: Sequence[BlockId], extent: Extent) -> None:
        self.held.append(Shown(document_id, tuple(block_ids), Extent(extent)))

    def shown(self, document_id: DocumentId, turn: bool = False) -> Mapping[BlockId, Extent]:
        return self.memory.shown(document_id, turn)

    def create_note(self, text: str, title: str = "", sources: Sequence[Source] = ()) -> Note:
        return self.memory.create_note(text, title, sources)

    def update_note(
        self,
        note_id: str,
        text: str | None = None,
        title: str | None = None,
        sources: Sequence[Source] | None = None,
    ) -> Note:
        return self.memory.update_note(note_id, text, title, sources)

    def delete_note(self, note_id: str) -> Note:
        return self.memory.delete_note(note_id)

    def note(self, note_id: str) -> Note | None:
        return self.memory.note(note_id)

    def notes(self) -> list[Note]:
        return self.memory.notes()

    def search_notes(self, query: str) -> list[Note]:
        return self.memory.search_notes(query)

    def begin_turn(self) -> None:
        self.memory.begin_turn()

    def take_changes(self) -> tuple[MemoryEntry, ...]:
        return self.memory.take_changes()

    def discard_changes(self) -> None:
        self.memory.discard_changes()

    def apply(self, entries: Sequence[MemoryEntry]) -> None:
        self.memory.apply(entries)


def _numbered(turns: Sequence[Sequence[TurnEvent]]) -> dict[str, TurnEvent]:
    """The session's events by key (``E#``: their place in the log)."""
    return {f"E{n}": event for n, event in enumerate((e for events in turns for e in events), start=1)}


def _shows(event: ToolFinished) -> bool:
    """Whether the call showed content (it recorded some as shown)."""
    return any(isinstance(entry, Shown) for entry in event.notes)


def retrieval(events: Sequence[TurnEvent]) -> TurnRetrieval:
    """The FEUs returned this turn, as its recorded tool results leave them."""
    retrieved = TurnRetrieval()
    for event in events:
        if isinstance(event, ToolFinished):
            retrieved.apply(event.retrieved)
    return retrieved


def _failed(events: Sequence[TurnEvent], at: int) -> list[int]:
    """Where the model calls since the last response (at ``at``) failed (``ModelFailed``), and since the run that made
    the latest began; empty when none has, or a response came after them."""
    failures = [i for i in range(at + 1, len(events)) if isinstance(events[i], ModelFailed)]
    paused = [i for i in range(at + 1, len(events)) if isinstance(events[i], TurnPaused)]
    return [i for i in failures if not paused or i > paused[-1]] if failures else []


def _retried(events: Sequence[TurnEvent], at: int) -> bool:
    """Whether the response at ``at`` answered a retry: the model was told of a cut-off response just before it."""
    for event in reversed(events[:at]):
        if isinstance(event, Retrying):
            return True
        if isinstance(event, ModelResponded):
            return False
    return False


def _output_limit(events: Sequence[TurnEvent], at: int) -> int | None:
    """The output limit of the call whose response is at ``at``: its recorded budget, else what it generated."""
    step = sum(isinstance(e, ModelResponded) for e in events[: at + 1])
    budgeted = next((e for e in events if isinstance(e, CallBudgeted) and e.step == step), None)
    if budgeted is not None:
        return budgeted.output_tokens
    response = events[at]
    return response.usage.output_tokens if isinstance(response, ModelResponded) else None


def _last_response(events: Sequence[TurnEvent]) -> tuple[ModelResponded | None, int]:
    for index in range(len(events) - 1, -1, -1):
        event = events[index]
        if isinstance(event, ModelResponded):
            return event, index
    return None, -1


def _finalisation(events: Sequence[TurnEvent]) -> int | None:
    """``None`` unless the turn is finalising: a reply without a tool call started it (``Finalising``) and no
    submission has been answered since (a refusal ends it, returning the model to investigating). When finalising,
    how many model calls it has made in this stretch: since it began, or since the turn last paused."""
    submissions = {
        call.id
        for event in events
        if isinstance(event, ModelResponded)
        for call in event.message.tool_calls
        if call.name == final.SUBMIT
    }
    start: int | None = None
    for index, event in enumerate(events):
        if isinstance(event, Finalising) and start is None:
            start = index
        elif isinstance(event, ToolFinished) and event.call_id in submissions:
            start = None
        elif isinstance(event, TurnPaused) and start is not None:
            start = index  # a resumed run has its own attempts
    if start is None:
        return None
    return sum(isinstance(event, ModelResponded) for event in events[start + 1 :])


def _refused(events: Sequence[TurnEvent]) -> bool:
    """Whether a submission was refused earlier in the turn."""
    submissions = {
        call.id
        for event in events
        if isinstance(event, ModelResponded)
        for call in event.message.tool_calls
        if call.name == final.SUBMIT
    }
    return any(isinstance(e, ToolFinished) and e.call_id in submissions and e.failed for e in events)


def _unfinished(calls: Sequence[ToolCall], after: Sequence[TurnEvent]) -> list[ToolCall]:
    done = {e.call_id for e in after if isinstance(e, ToolFinished)}
    return [call for call in calls if call.id not in done]
