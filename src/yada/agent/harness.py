"""The agent harness: one turn of an investigation, driven by the model and recorded as it goes.

``Agent.run`` answers a question about a collection with an ``Llm`` and a ``Toolbox``, and depends on
nothing else: not the CLI, not a provider, not storage. Everything it does is recorded in a ``TurnLog``
(see ``events``) **before** it moves on: a tool call before it is executed, its result as soon as it
completes, each model response as it arrives. The run is a loop over that log; each pass looks at what
was recorded last and does the next unfinished thing:

- tool calls of the last model response without a recorded result are executed (one at a time, each
  recorded), and recorded results are reused, never executed again. Each result is recorded whole and shown whole
  (``results``). The event tools (``eventlog``: ``list_events``, ``search_events``, ``read_event``) are run by
  the harness over the session's events; ``read_event`` records only which event and characters it showed;
- a reply without tool calls that has text and was not cut off is the final answer: the harness extracts its
  citations, validates them against the session's keys and resolves their sources, deterministically and without
  another model call (``final``), records the answer exactly as given (``TurnFinished``) and the turn is over
  (``ANSWERED``), whatever the validation (``valid``, ``partially_valid`` or ``unverifiable``). There is no
  submission tool;
- a reply with neither text nor tool calls cannot be used: the model is asked once more, a call that counts toward
  the run's steps like any other; if that reply is empty too, the turn pauses ``MODEL_FAILED``. A resumed run asks
  once more in the same way;
- a response cut off at the output limit is recorded but never shown again, and its tool calls are never run. The
  model is told so (``Retrying``) and asked once more, a call that counts toward the run's steps like any other; if
  that response is cut off too, the turn pauses ``TRUNCATED``. A run
  resuming after a cut-off response tells the model and asks once more in the same way. Nothing is continued from a
  partial response, and the output limit is never raised;
- a model call whose response cannot be used (``LlmGenerationError``: a tool call its provider could not parse, or
  whose arguments are not an object, and the like) is recorded (``ModelFailed``) and asked once more, a call that counts
  toward the run's steps like any other; if that fails too, the turn pauses
  ``MODEL_FAILED``. A resumed run asks once more in the same way. Any other error is raised at once, as before, the log
  left for a later run to resume (the provider has already retried what it can: rate limits, transient failures);
- otherwise the model is asked for its next step, with the working context (see ``context``).

Context management has one workflow (``context``; ADR 0004). Before each model call the harness assembles the
session's complete eligible history, every earlier turn whole and this turn's messages, and checks whether it fits the
call's budget. If it fits, the model is given all of it, unchanged. If it does not, the context curator (``curation``),
with tools over the session's original event log, curates a history within the room the budget leaves beyond
everything else the call's context holds (the last model message and its results included, which are always shown as
they are), and the harness records it (``Curated``) and shows it in place of every earlier turn and of this turn's
messages before that last model message; the messages after it are appended as they come, until the input no longer
fits and the log is curated again (always the original log, never an earlier curation). A curation that fails within
the execution limits is recorded (``CurationFailed``, which the user is told of) and the call's context is compacted
instead; if even that does not fit, the turn pauses (``CONTEXT_LIMIT``).

Whether the history is compacted or curated, the model is offered the same tools, the event tools it shares with the
curator among them (``list_events``, ``read_event``, ``search_events``): every event of the session's original log,
read in full by its key ``E<n>`` (the keys a curated history names), as readable text or in its stored form.

Logs from earlier versions may hold ``FinalRequested`` (the request for a final answer without tools), ``Corrected``
and ``Finalising`` (what the model was told after a reply without tool calls, when an answer had to be submitted with
a tool): each is shown to the model as it was sent, and the turn goes on as any other.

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
process, continues exactly there. A run makes at most ``max_steps`` model calls. When a limit, the context or the
output limit is reached, the turn is paused, not forced to an answer: the run returns that outcome and ``run``
on the same log continues it, with fresh allowances. Errors other than
the model's tool mistakes (the LLM or the search becoming unavailable) are raised, with the log intact
for a later run to resume.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from yada.agent import final
from yada.agent.budget import BudgetPolicy, BudgetRequest, CallBudget, FixedBudget
from yada.agent.compaction import MAX_STUBS, compact
from yada.agent.context import Context, CuratedView, History, Reduction, history, turn_messages, validate
from yada.agent.context import assemble as assemble_context
from yada.agent.curation import Curation, Curator, curate, present, presented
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
from yada.agent.refs import Ref, RefChanges, References, RefKind
from yada.agent.retrieved import Retrieved, TurnRetrieval
from yada.agent.toolbox import Described, Toolbox, ToolError
from yada.exceptions import YadaException
from yada.investigation import (
    InvestigationMemory,
    MemoryEntry,
    Shown,
    create_investigation_memory,
)
from yada.llm import NO_USAGE, Llm, LlmGenerationError, LlmModel, StopReason, ToolCall, ToolSpec, Usage
from yada.settings import CurationMethod
from yada.units import approximate_tokens

STEPS = "[Investigation steps, kept by YADA: {used} of this run's {limit} used, {remaining} remaining]"
"""How many investigation steps (model calls) the run has used and has left, in the investigation state."""
NO_CURATOR = "no context curator is configured"
"""Why curating fails for an agent made without a curator."""
RETRY = (
    "Your last response reached the output limit{limit} before it was complete, so it was discarded: none of its tool "
    "calls were run. Respond again, keeping your reasoning and your response within the limit."
)
"""What the model is told before it is asked once more after a response cut off at the output limit (``Retrying``)."""


@dataclass(frozen=True, slots=True)
class AgentLimits:
    max_steps: int = 8
    """The most model calls one run makes (a resumed run has its own allowance)."""
    budget: BudgetPolicy = field(default_factory=FixedBudget)
    """How much each model call may send and receive, within the model's bounds (``yada.agent.budget``)."""
    events: EventLimits = field(default_factory=EventLimits)
    """The event tools' limits (``eventlog``)."""
    max_stubs: int = MAX_STUBS
    """The most stubs of left-out results a call's context keeps (``context``)."""
    curation: CurationMethod = CurationMethod.CONDENSATION
    """How a curated history is made to fit (``curation``): condensed (the default) or assembled (experimental)."""

    def __post_init__(self) -> None:
        if self.max_steps < 1:
            raise ValueError("max_steps must be at least 1")
        if self.max_stubs < 0:
            raise ValueError("max_stubs must not be negative")


@dataclass(frozen=True, slots=True)
class ModelCalling:
    """The harness is asking the model for step ``step`` of this run (not recorded: nothing happened yet)."""

    step: int
    context_tokens: int
    elided: int


@dataclass(frozen=True, slots=True)
class Curating:
    """The harness is asking the context curator for a view of the turn's history (not recorded: nothing happened
    yet; how it ends is, as ``Curated`` or ``CurationFailed``)."""


@dataclass(frozen=True, slots=True)
class Resuming:
    """A run continues a turn that had started (not recorded: it changes nothing)."""

    question: str
    tool_results: int
    """Recorded tool results, which are reused."""


AgentNotice = TurnEvent | ModelCalling | Curating | Resuming
Observer = Callable[[AgentNotice], None]


def never() -> bool:
    """No stop is ever requested: the default for runs nothing can stop."""
    return False


def no_notices(notice: AgentNotice) -> None:
    """The default ``Observer``: ignores everything."""


@dataclass(frozen=True, slots=True)
class TurnResult:
    """How a run of a turn ended."""

    outcome: Outcome
    """How the run ended (its execution): answered, or why it paused."""
    answer: str | None
    """The final answer, exactly as the model gave it, when the turn is finished."""
    citations: tuple[str, ...]
    """The FEU or block keys (S#) the answer cites, in order of first citation."""
    sources: tuple[Described, ...]
    """The citations that resolved, in order, each resolved from its entity (document, blocks, unit, pages)."""
    validation: final.Validation | None
    """How the answer's citations validate (``None`` when the turn is not finished)."""
    warnings: tuple[str, ...]
    """Why citations did not resolve, as facts."""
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
        notes: InvestigationMemory | None = None,
        earlier: Sequence[Turn] = (),
        stop_requested: Callable[[], bool] = never,
        rebudget: bool = False,
    ) -> TurnResult:
        """Start the turn in ``log`` with ``question``, or (``question`` ``None``) continue it where it stopped.

        ``stop_requested`` is asked before each model call and each tool call (and again after the context for a model
        call is prepared, which may have asked the curator): once it says so, the turn pauses (``Outcome.STOPPED``)
        before starting anything more. Work already started is finished and recorded first, and a final answer already
        given finishes the turn; resuming continues from there, as from any pause.

        ``refs`` holds the session's keys from before this turn; this turn's recorded keys are replayed
        into it. ``notes`` is the session's investigation memory from before this turn (a new, empty one when
        ``None``); this turn's recorded changes are replayed into it. ``earlier`` are the session's earlier turns in
        full: the model is given every one of them whole, as far as the context allows (``context``), and the event
        tools reach all of them (this turn follows the last). ``rebudget``: the budget recorded for the turn's next
        call (``pending_budget``) was recorded under another investigator configuration, so it is asked for again and
        recorded, not reused. Raises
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
        return _Run(self, log, refs, notes, retrieved, earlier, stop_requested, rebudget).go()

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
        earlier: Sequence[Turn] = (),
        stop_requested: Callable[[], bool] = never,
        rebudget: bool = False,
    ) -> None:
        self.agent, self.log, self.refs, self.notes = agent, log, refs, notes
        self.stop_requested = stop_requested
        self.rebudget = rebudget  # the recorded budget of the run's first call is not reused
        self.retrieved = retrieved
        self.earlier = tuple(earlier)
        self.events_before = sum(len(turn.events) for turn in self.earlier)  # events are numbered across the session
        self.first_event = len(log.events())  # events from here on are this run's
        self.steps = 0  # every model call of the run, as reported
        self.tools_run = 0
        self.input_tokens = self.output_tokens = 0
        self.calibration = 1.0
        self.bounds: LlmModel | None = None  # the model and its bounds, asked once per run

    def go(self) -> TurnResult:
        while True:
            events = list(self.log.events())
            finished = next((e for e in events if isinstance(e, TurnFinished)), None)
            if finished is not None:
                return self.result(Outcome.ANSWERED, events)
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
            elif response is not None and at == len(events) - 1 and response.message.content.strip():
                outcome = self.answer(response)  # a reply without tool calls: the final answer
            elif response is not None and at == len(events) - 1:  # neither text nor tool calls: asked once more
                outcome = Outcome.MODEL_FAILED if _empty_before(events, at, self.first_event) else self.ask(events)
            else:
                outcome = self.ask(events)
            if outcome is not None:
                if not outcome.finished:
                    self.agent._record(self.log, TurnPaused(outcome))
                return self.result(outcome, list(self.log.events()))

    def execute(self, calls: Sequence[ToolCall], events: Sequence[TurnEvent]) -> Outcome | None:
        """Run ``calls``, recording each before and after: a call started but not finished is run again."""
        started = {e.call.id for e in events if isinstance(e, ToolStarted)}
        for call in calls:
            if self.stop_requested():  # the calls left are made when the turn is resumed
                return Outcome.STOPPED
            if call.id not in started:
                self.agent._record(self.log, ToolStarted(call))
            if call.name in EVENT_TOOLS:
                self.event_tool(call)
                continue
            offered = [spec.name for spec in self.tools()]
            if call.name not in offered:  # one error for every unknown name, listing every tool offered
                self.tools_run += 1
                self.finish(call.id, unknown_tool(call.name, offered), True)
                continue
            self.refs.take_changes()  # nothing should be pending; start clean
            self.notes.take_changes()
            self.retrieved.take_changes()
            try:
                result = self.agent._toolbox.run(call, self.refs, self.notes, self.retrieved)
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
                self.refs.take_changes(),
                self.notes.take_changes(),
                self.retrieved.take_changes(),
            )
        return None

    def curation(self, events: Sequence[TurnEvent]) -> tuple[Curated | None, int]:
        """The turn's latest curation, and how many there have been."""
        curations = [e for e in events if isinstance(e, Curated)]
        return (curations[-1] if curations else None), len(curations)

    def view(self, events: Sequence[TurnEvent]) -> CuratedView | None:
        """The turn's latest curated view, reused until the history no longer fits again, or ``None`` (none yet)."""
        latest, _ = self.curation(events)
        if latest is None:
            return None
        return CuratedView(latest.covers, presented(latest.history, latest.references, latest.assembled))

    def history(self, events: Sequence[TurnEvent], curated: CuratedView | None) -> History:
        """The complete eligible history: every earlier turn and this turn's messages, ``curated`` shown if given."""
        return history([turn.events for turn in self.earlier], events[1:], self.stored(), curated)

    def assemble(
        self, events: Sequence[TurnEvent], prompt: Prompt, hist: History, view: Reduction | None = None
    ) -> Context:
        """The context of ``hist`` (as ``view``, if given) with the fixed parts: the system message, the tools, this
        turn's question and the investigation state."""
        started = events[0]
        assert isinstance(started, TurnStarted)
        return assemble_context(
            prompt.system, started.question, prompt.tools, hist, prompt.state, self.calibration, view
        )

    def remaining(self, events: Sequence[TurnEvent], prompt: Prompt, prompt_tokens: int) -> int:
        """The tokens the call's budget leaves for the history, beyond the fixed parts of its context."""
        return prompt_tokens - self.assemble(events, prompt, History((), (), 0, 0)).tokens

    def curate(self, events: Sequence[TurnEvent], prompt: Prompt, prompt_tokens: int, needed: int) -> Context | None:
        """Ask the curator for a view of the complete eligible history within the budget left for it, validate the
        view (``context.validate``) and record the outcome: ``Curated``, its context returned, or ``CurationFailed``
        (``None``: the user is told, and the call is compacted instead). The whole history is the curator's to reduce;
        ``needed`` is what the context needed unreduced."""
        curator = self.agent._curator
        started = events[0]
        assert isinstance(started, TurnStarted)
        log = self.event_log(events)
        if curator is None:  # an agent made without one (in tests): curating fails, as it would
            self.agent._record(self.log, CurationFailed(NO_CURATOR, needed, len(log.events), "", 0, 0.0, 0.0))
            return None
        self.agent._observer(Curating())
        revision = curator.revision()  # recorded with the outcome, as an analysing model's is with its response
        covers = turn_messages(events[1:], self.events_before + 2, self.stored())  # all of this turn's messages
        others = self.assemble(events, prompt, self.history(events, CuratedView(covers, ""))).tokens  # all but it
        calibration = self.calibration

        def measure(text: str) -> int:
            return round(approximate_tokens(text) * calibration)

        method = self.agent._limits.curation

        def budget_for(references: Sequence[str]) -> int:
            if method is CurationMethod.ASSEMBLY:  # the assembled view is shown as it is, its header its own
                return prompt_tokens - others
            return prompt_tokens - others - measure(present("", references))

        limit = self.agent._limits.max_steps
        try:
            outcome = curate(curator, started.question, log, budget_for, measure, limit, method)
        except YadaException as error:  # the curator's model unavailable or failing
            outcome = None
            failure = f"{type(error).__name__}: {error}"
        if isinstance(outcome, Curation):
            view = CuratedView(covers, presented(outcome.history, outcome.references, outcome.assembled))
            context = self.assemble(events, prompt, self.history(events, view))
            problems = validate(context, prompt_tokens)
            if not problems:
                curated = Curated(
                    covers,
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
                    curator.provider,
                    revision,
                    outcome.assembled,
                    outcome.omitted,
                )
                self.agent._record(self.log, curated)
                numbered = _numbered([*(turn.events for turn in self.earlier), self.log.events()])
                self.notes.apply(curated_shown(curated, numbered))  # derived from the log: replayed the same way
                return context
            failure = f"the curated view was rejected: {'; '.join(problems)}"
        if outcome is None or isinstance(outcome, Curation):
            failed = CurationFailed(
                failure,
                needed,
                len(log.events),
                curator.model,
                outcome.selection_steps if outcome is not None else 0,
                round(outcome.select_seconds, 1) if outcome is not None else 0.0,
                round(outcome.condense_seconds, 1) if outcome is not None else 0.0,
                outcome.usage if outcome is not None else NO_USAGE,
                curator.provider,
                revision,
            )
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
                curator.provider,
                revision,
            )
        self.agent._record(self.log, failed)
        return None

    def compact(self, events: Sequence[TurnEvent], prompt: Prompt, prompt_tokens: int) -> Context | None:
        """Ask the generic compactor for a view of the complete eligible history within the budget left for it, and
        validate it (``context.validate``): its context, or ``None`` when it made none that is valid (the turn
        pauses)."""
        hist = self.history(events, None)
        view = compact(
            hist, self.remaining(events, prompt, prompt_tokens), self.calibration, self.agent._limits.max_stubs
        )
        if view is None:
            return None
        context = self.assemble(events, prompt, hist, view)
        return None if validate(context, prompt_tokens) else context

    def finish(
        self,
        call_id: str,
        content: str,
        failed: bool,
        changes: RefChanges | None = None,
        notes: tuple[MemoryEntry, ...] = (),
        retrieved: tuple[Retrieved, ...] = (),
        read: EventRead | None = None,
    ) -> None:
        """Record a call's whole result, or the part of another result it read (``read``)."""
        finished = ToolFinished(call_id, content, failed, changes or RefChanges(), notes, retrieved, read)
        self.agent._record(self.log, finished)

    def call_budget(self) -> CallBudget:
        """The budget of the turn's next model call: as recorded (``CallBudgeted``, by an earlier run too; the latest
        for its step), or asked of the budget policy once and recorded. A run told to (``rebudget``) asks again for its
        first call rather than reuse what another configuration recorded. Steps are counted across the turn."""
        events = self.log.events()
        step = sum(isinstance(e, ModelResponded) for e in events) + 1
        recorded = _budgeted(events, step)
        rebudget, self.rebudget = self.rebudget, False
        if recorded is not None and not rebudget:
            return CallBudget(recorded.prompt_tokens, recorded.output_tokens)
        if self.bounds is None:
            self.bounds = self.agent._llm.model()
        budget = self.agent._limits.budget.budget(self.bounds, BudgetRequest(step))
        self.agent._record(self.log, CallBudgeted(step, budget.prompt_tokens, budget.output_tokens))
        return budget

    def stored(self) -> dict[str, LogEvent]:
        """The session's events so far, by key (what ``read_event`` parts are rebuilt from)."""
        return {e.key: e for e in log_events([*(turn.events for turn in self.earlier), self.log.events()])}

    def tools(self) -> list[ToolSpec]:
        return [*self.agent._toolbox.specs(), *event_specs(self.agent._limits.events)]

    def event_log(self, events: Sequence[TurnEvent]) -> EventLog:
        """The event tools over the session's events: its earlier turns', then ``events`` (this turn's)."""
        return event_log([*(turn.events for turn in self.earlier), events], self.agent._limits.events)

    def event_tool(self, call: ToolCall) -> None:
        """Run an event tool over the session's events, this turn's as recorded so far (changing nothing), as the
        curator does. ``read_event`` shows the part asked for, and records only which event and characters it showed:
        no new result, and nothing repeated."""
        log = self.event_log(self.log.events())
        self.tools_run += 1
        if call.name != READ_EVENT:
            content = log.run(call.name, call.arguments)
            self.finish(call.id, content, content.startswith("error:"))
            return
        try:
            read = log.read(call.arguments)
        except EventToolError as error:
            self.finish(call.id, f"error: {error}", True)
            return
        target = log.by_key[read.event]
        whole = read.start == 0 and read.end == len(target.content(read.mode))
        self.notes.take_changes()  # nothing should be pending; start clean
        for again in shown_again(target.event, whole):  # what it shows of the documents, again
            self.notes.record_shown(again.document_id, again.block_ids, again.extent)
        self.finish(call.id, "", False, notes=self.notes.take_changes(), read=read)

    def ask(self, events: Sequence[TurnEvent]) -> Outcome | None:
        """The model's next step, or the outcome that pauses the turn."""
        if self.steps >= self.agent._limits.max_steps:
            return Outcome.STEP_LIMIT
        if self.stop_requested():
            return Outcome.STOPPED
        started = events[0]
        assert isinstance(started, TurnStarted)
        budget = self.call_budget()
        tools = self.tools()
        state = self.state(events)
        prompt = assemble(started.documents, tools, state)
        context = self.fitted(events, prompt, budget.prompt_tokens)
        if context is None:
            return Outcome.CONTEXT_LIMIT
        if self.stop_requested():  # asked while the context was prepared (the curator may have been asked)
            return Outcome.STOPPED
        self.steps += 1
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
        used = min(self.steps, limit)
        steps = STEPS.format(used=used, limit=limit, remaining=limit - used)
        if not coverage and not any(isinstance(e, ToolFinished) and _shows(e) for e in events):
            return steps  # nothing shown yet this turn: no all-zero snapshot
        shown = self.agent._toolbox.content_coverage(self.refs, self.notes)
        return f"{steps}\n\n{shown}" if shown else steps

    def fitted(self, events: Sequence[TurnEvent], prompt: Prompt, prompt_tokens: int) -> Context | None:
        """The context for the next call (``context``, ADR 0004): the complete eligible history assembled with the
        fixed parts and sent unchanged when it fits; else the curator's view; when curating fails (recorded, and so
        told to the user), the compactor's view; ``None`` when that fails too (the turn pauses). The harness decides
        when; the curator and the compactor decide how, and the harness validates what they return."""
        context = self.assemble(events, prompt, self.history(events, self.view(events)))
        if context.tokens <= prompt_tokens:
            return context
        curated = self.curate(events, prompt, prompt_tokens, context.tokens)
        if curated is not None:
            return curated
        return self.compact(list(self.log.events()), prompt, prompt_tokens)

    def answer(self, response: ModelResponded) -> Outcome:
        """Finish the turn with the model's reply as its final answer, exactly as given, its citations extracted and
        validated (``final``): whatever the validation, the answer is kept."""
        answer = response.message.content
        cited = final.citations(answer)
        checked = final.check(cited.citations, self.unresolved, cited.reported, self.shown())
        self.agent._record(
            self.log, TurnFinished(answer, cited.citations, checked.sources, checked.validation, checked.warnings)
        )
        return Outcome.ANSWERED

    def shown(self) -> list[str]:
        """The keys of the FEUs and blocks shown in the session."""
        return self.refs.keys(RefKind.PASSAGE)

    def unresolved(self, key: str) -> str | None:
        """Why citation ``key`` does not resolve, or ``None`` when it does: it names an FEU or a block shown in the
        session, which can be resolved."""
        return unresolved(key, self.refs, self.agent._toolbox.describe)

    def result(self, outcome: Outcome, events: Sequence[TurnEvent]) -> TurnResult:
        finished = next((e for e in events if isinstance(e, TurnFinished)), None)
        response, _ = _last_response(events)
        sources: tuple[Described, ...] = ()
        validation: final.Validation | None = None
        warnings: tuple[str, ...] = ()
        if finished is not None:
            checked = answer_citations(finished, self.refs, self.agent._toolbox.describe)
            validation, warnings = checked.validation, checked.warnings
            refs = (self.refs.get(key) for key in checked.sources)
            sources = tuple(self.agent._toolbox.describe(ref) for ref in refs if ref is not None)
        return TurnResult(
            outcome,
            finished.answer if finished is not None else None,
            finished.citations if finished is not None else (),
            sources,
            validation,
            warnings,
            self.steps,
            self.tools_run,
            Usage(self.input_tokens, self.output_tokens),
            token_usage(events),
            response.model if response is not None else None,
        )


def unresolved(key: str, refs: References, describe: Callable[[Ref], Described]) -> str | None:
    """Why citation ``key`` does not resolve, or ``None`` when it does: it names an FEU or a block shown in the session
    (``refs``), which can still be resolved (``describe``)."""
    ref = refs.get(key)
    if ref is None or ref.kind is not RefKind.PASSAGE:
        return f"{key} was never shown in this session"
    try:
        describe(ref)
    except ToolError as error:
        return f"{key} could not be resolved: {error}"
    return None


def answer_citations(finished: TurnFinished, refs: References, describe: Callable[[Ref], Described]) -> final.Checked:
    """A final answer's resolved citations (``S#`` keys, in order of first citation), their validation and the
    warnings, as recorded when the answer was given; for a log from before validation statuses, checked now against
    the session's keys (``refs``)."""
    if finished.sources is not None and finished.validation is not None:
        return final.Checked(finished.sources, finished.validation, finished.warnings)
    checked = final.check(
        finished.citations, lambda key: unresolved(key, refs, describe), shown=refs.keys(RefKind.PASSAGE)
    )
    return final.Checked(
        checked.sources, checked.validation, tuple(dict.fromkeys((*finished.warnings, *checked.warnings)))
    )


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


def pending_budget(events: Sequence[TurnEvent]) -> int | None:
    """Where in a turn's ``events`` the budget of its next model call was recorded (the latest for that step), if
    one was and the call was not answered: an earlier run budgeted it, then ended before its response."""
    step = sum(isinstance(e, ModelResponded) for e in events) + 1
    found = [i for i, e in enumerate(events) if isinstance(e, CallBudgeted) and e.step == step]
    return found[-1] if found else None


def _budgeted(events: Sequence[TurnEvent], step: int) -> CallBudgeted | None:
    """The budget recorded for ``step``: the latest, should it have been asked for again (``rebudget``)."""
    return next((e for e in reversed(events) if isinstance(e, CallBudgeted) and e.step == step), None)


def _output_limit(events: Sequence[TurnEvent], at: int) -> int | None:
    """The output limit of the call whose response is at ``at``: its recorded budget, else what it generated."""
    step = sum(isinstance(e, ModelResponded) for e in events[: at + 1])
    budgeted = _budgeted(events[: at + 1], step)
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


def _empty_before(events: Sequence[TurnEvent], at: int, first_event: int) -> bool:
    """Whether the reply at ``at`` (neither text nor tool calls) answered a call made because this run's previous
    reply was empty too."""
    for index in range(at - 1, first_event - 1, -1):
        event = events[index]
        if isinstance(event, ModelResponded):
            return (
                not event.message.tool_calls
                and not event.message.content.strip()
                and (event.stop is not StopReason.LENGTH)
            )
        if not isinstance(event, CallBudgeted | Curated | CurationFailed):
            return False
    return False


def _unfinished(calls: Sequence[ToolCall], after: Sequence[TurnEvent]) -> list[ToolCall]:
    done = {e.call_id for e in after if isinstance(e, ToolFinished)}
    return [call for call in calls if call.id not in done]
