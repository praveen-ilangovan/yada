"""The agent harness: one turn of an investigation, driven by the model and recorded as it goes.

``Agent.run`` answers a question about a collection with an ``Llm`` and a ``Toolbox``, and depends on
nothing else: not the CLI, not a provider, not storage. Everything it does is recorded in a ``TurnLog``
(see ``events``) **before** it moves on: a tool call before it is executed, its result as soon as it
completes, each model response as it arrives. The run is a loop over that log; each pass looks at what
was recorded last and does the next unfinished thing:

- tool calls of the last model response without a recorded result are executed (one at a time, each
  recorded), and recorded results are reused, never executed again;
- the model finishes by calling ``submit_answer`` (``final.SPEC``), which the harness offers with the
  toolbox's tools at every step: there is no separate phase without tools. The submission is validated
  against the session's keys (see ``final``). Accepted, it is the ``TurnFinished`` (answer, findings,
  citations, problems), and the turn is over; refused, its problems are the call's result and the model
  goes on with all its tools. A submission that is no answer at all is always refused; one whose
  citations do not check out is refused once, then accepted with its problems recorded;
- a reply without tool calls is not an answer: the model is told to submit or go on (``Corrected``);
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
shown to the model once, at the end of each call's context, rebuilt from the turn's recorded tool results for
that call (``retrieval``); tool results never carry it.

So ``run`` on a log that stopped anywhere, even partway through a response's tool calls and in another
process, continues exactly there. A run makes at most ``max_steps`` model calls. When that limit, the
context or the output limit is reached, the turn is paused, not forced to an answer: the run returns
that outcome and ``run`` on the same log continues it, with a fresh step allowance. Errors other than
the model's tool mistakes (the LLM or the search becoming unavailable) are raised, with the log intact
for a later run to resume.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from yada.agent import final
from yada.agent.context import ContextFullError, PriorTurn, build_context
from yada.agent.events import (
    Corrected,
    Finding,
    ModelResponded,
    Outcome,
    ToolFinished,
    ToolStarted,
    TurnEvent,
    TurnFinished,
    TurnLog,
    TurnPaused,
    TurnStarted,
)
from yada.agent.history import Turn
from yada.agent.recall import HISTORY, HistoryError, HistoryLimits, recall
from yada.agent.recall import spec as history_spec
from yada.agent.refs import Ref, RefChanges, References, RefKind
from yada.agent.retrieved import TurnRetrieval
from yada.agent.toolbox import Toolbox
from yada.investigation import InvestigationMemory, create_investigation_memory
from yada.llm import Llm, LlmModel, StopReason, ToolCall, Usage

SYSTEM_PROMPT = """You are YADA, a research assistant. You answer questions about a collection of documents \
using only what your tools show you.

The collection's documents:
{documents}

How to work:
- Your tools: search_passages finds the passages closest in meaning to a query (a few, ranked); search_text \
finds every passage containing given words or a phrase, exactly (optionally with grammatical or spelling \
variants), and counts them: for names, terms, quotations, citations and every mention of something; \
list_passages lists a document's passages in document order. The latest message always ends with the \
retrieval coverage: how many of each document's passages your searches and listings have returned during \
this question (only what was returned, not whether it was relevant or read). document_info describes the \
documents (pages, sections, tables, images, what can be searched); outline_document lists a document's \
sections (all of them, in parts) and find_section locates one by heading or position; list_blocks lists \
every block of a document or section (optionally only tables, images, code..., which searches do not \
search); navigate moves to a section's or passage's parent, children, neighbours, or the block before or \
after it; read_section reads a section; read_from reads on in document order from any passage, section or \
document start, across sections, as far as you choose; read_page reads a page of a document by its number; \
reads can show the original source instead of readable text (mode "source"). investigation_history shows \
this session's earlier questions and everything any turn did, with full tool results, including results \
left out of the conversation to save space. Decide how to investigate and how much to read; investigate in \
several steps when needed.
- You have a notebook for this session: create_note, search_notes, read_note, update_note and delete_note \
keep whatever you choose, optionally with the passages [S#] it refers to. Notes last for the whole session, \
also when older tool results are left out of the conversation to save space, but you see a note only when \
you read it. reading_coverage shows what you have read in full, what you have only glimpsed (search \
results, previews) and what remains unread.
- Everything the tools show has a key: [D#] documents, [H#] sections, [S#] passages. Keys stay valid \
for the whole conversation, so earlier questions, answers and keys can be referred to.
- Base every statement on the passages, not on prior knowledge, and note which [S#] passages support it.
- When you have investigated enough, call submit_answer with your answer, its findings and citations; until \
then you keep all your tools. If your answer does not check out, you are told why and can fix it and submit \
again.{memory}"""

MEMORY = """

Earlier in this conversation (their keys are still valid; read a passage again for its details):
{turns}"""


@dataclass(frozen=True, slots=True)
class AgentLimits:
    max_steps: int = 8
    """The most model calls one run makes (a resumed run has its own allowance)."""
    max_output_tokens: int | None = None
    """The output limit of each model call; the LLM's own when ``None``."""
    context_margin: int = 1024
    """Tokens of the context kept free besides the output limit, for the estimate's error."""
    history: HistoryLimits = field(default_factory=HistoryLimits)
    """How much one part of ``investigation_history`` holds."""

    def __post_init__(self) -> None:
        if self.max_steps < 1:
            raise ValueError("max_steps must be at least 1")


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
        self.memory = MEMORY.format(turns=memory) if memory else ""
        self.first_event = len(log.events())  # events from here on are this run's
        self.steps = 0
        self.tools_run = 0
        self.input_tokens = self.output_tokens = 0
        self.calibration = 1.0
        self.context_tokens = 0  # the model's, asked once per run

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
                self.agent._record(self.log, Corrected(final.NO_SUBMISSION))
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
        for call in calls:
            if call.id not in started:
                self.agent._record(self.log, ToolStarted(call))
            if call.name == final.SUBMIT:
                outcome = self.submit(call, events)
                if outcome is not None:
                    return outcome
                continue
            if call.name == HISTORY:
                self.history(call)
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
            finished = ToolFinished(
                call.id,
                result.content,
                result.failed,
                self.refs.take_changes(),
                self.notes.take_changes(),
                self.retrieved.take_changes(),
            )
            self.agent._record(self.log, finished)
        return None

    def ask(self, events: Sequence[TurnEvent]) -> Outcome | None:
        """The model's next step, or the outcome that pauses the turn."""
        if self.steps >= self.agent._limits.max_steps:
            return Outcome.STEP_LIMIT
        started = events[0]
        assert isinstance(started, TurnStarted)
        if not self.context_tokens:
            self.context_tokens = self.agent._llm.model().context_tokens
        context_tokens = self.context_tokens
        output = self.agent._limits.max_output_tokens
        reserve = (output if output is not None else context_tokens // 8) + self.agent._limits.context_margin
        tools = [*self.agent._toolbox.specs(), history_spec(self.agent._limits.history), final.SPEC]
        system = SYSTEM_PROMPT.format(documents=started.documents, memory=self.memory)
        coverage = self.agent._toolbox.retrieval_coverage(self.refs, retrieval(events))
        try:
            context = build_context(
                system,
                self.prior,
                started.question,
                events[1:],
                tools,
                context_tokens - reserve,
                self.calibration,
                coverage,
            )
        except ContextFullError:
            return Outcome.CONTEXT_LIMIT
        self.steps += 1
        self.agent._observer(ModelCalling(self.steps, context.tokens, context.elided))
        response = self.agent._llm.chat(context.messages, tools, output)
        self.agent._record(self.log, ModelResponded(response.message, response.stop, response.usage, response.model))
        self.input_tokens += response.usage.input_tokens or 0
        self.output_tokens += response.usage.output_tokens or 0
        if response.usage.input_tokens and context.tokens:
            estimated = context.tokens / self.calibration
            self.calibration = max(1.0, response.usage.input_tokens / estimated)
        return None

    def history(self, call: ToolCall) -> None:
        """Run ``investigation_history`` over the session's turns, this one as recorded so far (changing nothing)."""
        number = self.earlier[-1].number + 1 if self.earlier else 1
        current = Turn(number, tuple(self.log.events()))
        try:
            content = recall(call.arguments, [*self.earlier, current], self.refs, self.agent._limits.history)
            failed = False
        except HistoryError as error:
            content, failed = f"error: {error}", True
        self.tools_run += 1
        self.agent._record(self.log, ToolFinished(call.id, content, failed, RefChanges()))

    def submit(self, call: ToolCall, events: Sequence[TurnEvent]) -> Outcome | None:
        """Finish the turn with the submitted answer, or refuse it (the call's result says why): always if it
        is no answer at all, once if its citations do not check out."""
        answer = final.check_submission(call.arguments, self.refs)
        if not answer.usable or (answer.problems and not _refused(events)):
            self.tools_run += 1
            self.agent._record(self.log, ToolFinished(call.id, final.rejection(answer.problems), True, RefChanges()))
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
