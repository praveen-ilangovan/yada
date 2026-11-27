"""The agent harness: one turn of an investigation, driven by the model and recorded as it goes.

``Agent.run`` answers a question about a collection with an ``Llm`` and a ``Toolbox``, and depends on
nothing else: not the CLI, not a provider, not storage. Everything it does is recorded in a ``TurnLog``
(see ``events``) **before** it moves on: a tool call before it is executed, its result as soon as it
completes, each model response as it arrives. The run is a loop over that log; each pass looks at what
was recorded last and does the next unfinished thing:

- tool calls of the last model response without a recorded result are executed (one at a time, each
  recorded), and recorded results are reused, never executed again. Each call of the round is given an equal share
  of the room the next call has for results (``share``); its result is recorded whole, with how much of it fits that
  share (``results``), and ``read_result`` (run by the harness) reads any stored result again;
- the model finishes by calling ``submit_answer`` (``final.SPEC``), which the harness offers with the
  toolbox's tools at every step: there is no separate phase without tools. The submission is validated
  against the session's keys (see ``final``). Accepted, it is the ``TurnFinished`` (answer, findings,
  citations, problems), and the turn is over; refused, its problems are the call's result and the model
  goes on with all its tools. A submission that is no answer at all is always refused; one whose
  citations do not check out is refused once, then accepted with its problems recorded;
- a reply without tool calls is not an answer: the turn finalises (``Finalising``): the model is told to submit,
  and offered only ``submit_answer``, for at most ``finalisation_attempts`` calls (else the turn pauses
  ``UNSUBMITTED``). A refused submission returns it to investigating, with all its tools and the refusal's reasons;
- otherwise the model is asked for its next step, with the working context (see ``context``).

Logs from earlier versions may hold ``FinalRequested`` (the request for a final answer without tools):
it is shown to the model as it was sent, and the turn goes on as any other.

The investigation's memory (``yada.investigation.InvestigationMemory``: the session's notes and what was
examined) is changed only by tools, and each tool call's changes are recorded with its result, like the
keys it assigns: replaying the log rebuilds the memory exactly, and changes of a call that was not
recorded are discarded. The harness never puts notes into the model's context: the model reads them with
its tools when it chooses.

Retrieval coverage (``retrieved.TurnRetrieval``: the units the searches returned) belongs to the turn: each run
starts it empty and replays only this turn's recorded calls into it, so it resets with every question. It is
shown to the model once, as the investigation state ending each call's context (a message of its own), rebuilt
from the turn's recorded tool results for that call (``retrieval``); tool results never carry it. Until a search
or listing has returned something this turn, there is none.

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
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from functools import cache

from yada.agent import final, results
from yada.agent.budget import BudgetPolicy, BudgetRequest, CallBudget, FixedBudget
from yada.agent.context import (
    MAX_STUBS,
    MESSAGE_OVERHEAD,
    ContextFullError,
    PriorTurn,
    build_context,
    essential_tokens,
)
from yada.agent.events import (
    CallBudgeted,
    Finalising,
    Finding,
    ModelResponded,
    Outcome,
    ResultRead,
    ToolFinished,
    ToolStarted,
    TurnEvent,
    TurnFinished,
    TurnLog,
    TurnPaused,
    TurnStarted,
)
from yada.agent.history import Turn
from yada.agent.prompt import assemble
from yada.agent.recall import HISTORY, HistoryError, HistoryLimits, recall
from yada.agent.recall import spec as history_spec
from yada.agent.refs import Ref, RefChanges, References, RefKind
from yada.agent.retrieved import Retrieved, TurnRetrieval
from yada.agent.toolbox import Toolbox
from yada.investigation import InvestigationMemory, MemoryEntry, create_investigation_memory
from yada.llm import Llm, LlmModel, StopReason, ToolCall, ToolSpec, Usage

SHARE_SLACK = 64
"""Tokens of a round's room kept back from its shares: the investigation state's size changes a little with what the
round returns, and estimates are rounded."""


@dataclass(frozen=True, slots=True)
class AgentLimits:
    max_steps: int = 8
    """The most model calls one run makes investigating (a resumed run has its own allowance); finalising calls
    are not counted."""
    budget: BudgetPolicy = field(default_factory=FixedBudget)
    """How much each model call may send and receive, within the model's bounds (``yada.agent.budget``)."""
    history: HistoryLimits = field(default_factory=HistoryLimits)
    """How much one part of ``investigation_history`` holds."""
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
    """What the turn established, each with the passage keys the model gave for it."""
    citations: tuple[Ref, ...]
    """The cited passages that check out, each resolvable to its document, blocks and pages."""
    problems: tuple[str, ...]
    """What in the final answer did not validate (none when its citations check out)."""
    steps: int
    """Model calls this run made."""
    tools_run: int
    """Tool calls this run executed (results reused from the log are not executed again)."""
    usage: Usage
    """Tokens this run's model calls used, as the provider reported them."""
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
    ) -> None:
        self._llm = llm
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
        session's earlier turns in full, for ``investigation_history`` (this turn follows the last). Raises
        ``ValueError`` (a question for a started turn, or none for a new one), ``LlmError`` or errors of
        the tools' services; the log keeps everything recorded so far.
        """
        events = list(log.events())
        notes = notes if notes is not None else self._memories()
        retrieved = retrieval(events)  # this turn's alone: every turn starts with nothing returned
        if not events:
            if question is None or not question.strip():
                raise ValueError("a new turn needs a question")
            documents = self._toolbox.documents(refs)
            self._record(log, TurnStarted(question.strip(), documents, refs.take_changes()))
        elif question is not None:
            raise ValueError("this turn has started already: continue it without a question")
        else:
            for event in events:
                if isinstance(event, TurnStarted | ToolFinished):
                    refs.apply(event.changes)
                if isinstance(event, ToolFinished):
                    notes.apply(event.notes)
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
        self.results_before = sum(results.count(turn.events) for turn in self.earlier)  # the session's, numbered on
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
            outcome: Outcome | None
            if response is not None and response.stop is StopReason.LENGTH:
                # cut off in this run: pause rather than loop; cut off in an earlier run: ask again
                outcome = Outcome.TRUNCATED if at >= self.first_event else self.ask(events)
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
            if call.name == HISTORY:
                self.history(call, share)
                continue
            if call.name == results.READ_RESULT:
                self.read_result(call, share)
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
                share,
                self.refs.take_changes(),
                self.notes.take_changes(),
                self.retrieved.take_changes(),
            )
        return None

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
        state = self.agent._toolbox.retrieval_coverage(self.refs, retrieval(events))
        prompt = assemble(started.documents, tools, self.memory, state)
        essential = essential_tokens(
            prompt.system,
            started.question,
            events[1:],
            prompt.tools,
            self.calibration,
            prompt.state,
            prompt.summary,
            self.results_before + 1,
            round_calls,
            self.stored(),
            self.agent._limits.max_stubs,
        )
        overhead = math.ceil(len(round_calls) * MESSAGE_OVERHEAD * self.calibration) + SHARE_SLACK
        return max(0, (budget.prompt_tokens - essential - overhead) // len(round_calls))

    def finish(
        self,
        call_id: str,
        content: str,
        failed: bool,
        share: Callable[[], int],
        changes: RefChanges | None = None,
        notes: tuple[MemoryEntry, ...] = (),
        retrieved: tuple[Retrieved, ...] = (),
        read: ResultRead | None = None,
        keyed: bool = True,
    ) -> None:
        """Record a call's whole result, with how much of it the model is shown within its round's ``share`` (a keyed
        result), or the part of another result it read (``read``)."""
        tokens = share()
        shown = None
        if keyed and read is None:
            number = self.results_before + results.count(self.log.events()) + 1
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

    def stored(self) -> dict[str, results.StoredResult]:
        """The session's keyed results so far, by key."""
        return results.stored([*(turn.events for turn in self.earlier), self.log.events()])

    def tools(self, finalising: bool) -> list[ToolSpec]:
        if finalising:
            return [final.SPEC]  # finalising: only the submission
        return [*self.agent._toolbox.specs(), history_spec(self.agent._limits.history), results.spec(), final.SPEC]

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
        returned = retrieval(events)
        # nothing returned yet this turn: no all-zero snapshot
        state = "" if returned.empty else self.agent._toolbox.retrieval_coverage(self.refs, returned)
        prompt = assemble(started.documents, tools, self.memory, state)
        try:
            context = build_context(
                prompt.system,
                self.prior,
                started.question,
                events[1:],
                prompt.tools,
                budget.prompt_tokens,
                self.calibration,
                prompt.state,
                prompt.summary,
                self.results_before + 1,
                self.stored(),
                self.agent._limits.max_stubs,
            )
        except ContextFullError:
            return Outcome.CONTEXT_LIMIT
        self.steps += 1
        if finalisation is None:
            self.investigation_steps += 1
        self.agent._observer(ModelCalling(self.steps, context.tokens, context.elided))
        response = self.agent._llm.chat(context.messages, tools, budget.output_tokens)
        self.agent._record(self.log, ModelResponded(response.message, response.stop, response.usage, response.model))
        self.input_tokens += response.usage.input_tokens or 0
        self.output_tokens += response.usage.output_tokens or 0
        if response.usage.input_tokens and context.tokens:
            estimated = context.tokens / self.calibration
            self.calibration = max(1.0, response.usage.input_tokens / estimated)
        return None

    def history(self, call: ToolCall, share: Callable[[], int]) -> None:
        """Run ``investigation_history`` over the session's turns, this one as recorded so far (changing nothing)."""
        number = self.earlier[-1].number + 1 if self.earlier else 1
        current = Turn(number, tuple(self.log.events()))
        try:
            content = recall(call.arguments, [*self.earlier, current], self.refs, self.agent._limits.history)
            failed = False
        except HistoryError as error:
            content, failed = f"error: {error}", True
        self.tools_run += 1
        self.finish(call.id, content, failed, share)

    def read_result(self, call: ToolCall, share: Callable[[], int]) -> None:
        """Run ``read_result``: a part of one of the session's stored results, within ``share``. Only the result's key
        and the characters read are recorded: no new result, and nothing repeated."""
        turns = [*(turn.events for turn in self.earlier), self.log.events()]
        try:
            read = results.read(call.arguments, self.stored(), results.positions(turns), share(), self.calibration)
        except results.ResultError as error:
            self.tools_run += 1
            self.finish(call.id, f"error: {error}", True, share, keyed=False)
            return
        self.tools_run += 1
        self.finish(call.id, "", False, share, read=read, keyed=False)

    def submit(self, call: ToolCall, events: Sequence[TurnEvent], share: Callable[[], int]) -> Outcome | None:
        """Finish the turn with the submitted answer, or refuse it (the call's result says why): always if it
        is no answer at all, once if its citations do not check out."""
        answer = final.check_submission(call.arguments, self.refs)
        if not answer.usable or (answer.problems and not _refused(events)):
            self.tools_run += 1
            self.finish(call.id, final.rejection(answer.problems), True, share)
            return None
        finished = TurnFinished(answer.outcome, answer.answer, answer.findings, answer.citations, answer.problems)
        self.agent._record(self.log, finished)
        return answer.outcome

    def result(self, outcome: Outcome, events: Sequence[TurnEvent]) -> TurnResult:
        finished = next((e for e in events if isinstance(e, TurnFinished)), None)
        response, _ = _last_response(events)
        citations: tuple[Ref, ...] = ()
        if finished is not None:
            refs = (self.refs.get(key) for key in finished.citations)
            citations = tuple(ref for ref in refs if ref is not None and ref.kind is RefKind.PASSAGE)
        return TurnResult(
            outcome,
            finished.answer if finished is not None else None,
            finished.findings if finished is not None else (),
            citations,
            finished.problems if finished is not None else (),
            self.steps,
            self.tools_run,
            Usage(self.input_tokens, self.output_tokens),
            response.model if response is not None else None,
        )


def retrieval(events: Sequence[TurnEvent]) -> TurnRetrieval:
    """The turn's retrieval coverage as its recorded tool results leave it."""
    retrieved = TurnRetrieval()
    for event in events:
        if isinstance(event, ToolFinished):
            retrieved.apply(event.retrieved)
    return retrieved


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
