"""The agent harness: one turn of an investigation, driven by the model and recorded as it goes.

``Agent.run`` answers a question about a collection with an ``Llm`` and a ``Toolbox``, and depends on
nothing else: not the CLI, not a provider, not storage. Everything it does is recorded in a ``TurnLog``
(see ``events``) **before** it moves on: a tool call before it is executed, its result as soon as it
completes, each model response as it arrives. The run is a loop over that log; each pass looks at what
was recorded last and does the next unfinished thing:

- tool calls of the last model response without a recorded result are executed (one at a time, each
  recorded), and recorded results are reused, never executed again;
- a reply without tool calls ends the investigation: the harness records ``FinalRequested`` and asks
  for the final answer, without tools and constrained to ``final.SCHEMA``;
- the final response is validated against the session's keys (see ``final``): if it does not check out
  it is sent back once with its problems (``Corrected``); after that it is kept with them recorded. The
  structured result (answer, findings, citations, problems) is the ``TurnFinished``;
- otherwise the model is asked for its next step, with the working context (see ``context``), which the
  final call is built within too.

So ``run`` on a log that stopped anywhere, even partway through a response's tool calls and in another
process, continues exactly there. A run makes at most ``max_steps`` model calls. When that limit, the
context or the output limit is reached, the turn is paused, not forced to an answer: the run returns
that outcome and ``run`` on the same log continues it, with a fresh step allowance. Errors other than
the model's tool mistakes (the LLM or the search becoming unavailable) are raised, with the log intact
for a later run to resume.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from yada.agent import final
from yada.agent.context import ContextFullError, PriorTurn, build_context
from yada.agent.events import (
    Corrected,
    FinalRequested,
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
from yada.agent.refs import Ref, References, RefKind
from yada.agent.toolbox import Toolbox
from yada.llm import Llm, LlmModel, StopReason, ToolCall, Usage

SYSTEM_PROMPT = """You are YADA, a research assistant. You answer questions about a collection of documents \
using only what your tools show you.

The collection's documents:
{documents}

How to work:
- Find relevant passages with search_passages, then read the sections around promising ones ([H#] or \
[S#]) with read_section for context. Use outline_document to see a document's sections. Investigate in \
several steps when needed.
- Everything the tools show has a key: [D#] documents, [H#] sections, [S#] passages. Keys stay valid \
for the whole conversation, so earlier questions, answers and keys can be referred to.
- Base every statement on the passages, not on prior knowledge, and note which [S#] passages support it.
- When you have investigated enough, reply with a short draft answer and no tool call; you will then \
be asked for the final answer with its findings and citations.{memory}"""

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
    finalising: bool
    """Whether the turn had already asked for its final answer."""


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
        self, llm: Llm, toolbox: Toolbox, limits: AgentLimits = AgentLimits(), observer: Observer = no_notices
    ) -> None:
        self._llm = llm
        self._toolbox = toolbox
        self._limits = limits
        self._observer = observer

    def run(
        self,
        log: TurnLog,
        refs: References,
        question: str | None = None,
        prior: Sequence[PriorTurn] = (),
        memory: str = "",
    ) -> TurnResult:
        """Start the turn in ``log`` with ``question``, or (``question`` ``None``) continue it where it stopped.

        ``refs`` holds the session's keys from before this turn; this turn's recorded keys are replayed
        into it. ``prior`` are the session's recent earlier turns, given to the model verbatim (as far as
        the context allows); ``memory`` summarises its earlier turns (their questions and findings) in
        the system prompt. Raises
        ``ValueError`` (a question for a started turn, or none for a new one), ``LlmError`` or errors of
        the tools' services; the log keeps everything recorded so far.
        """
        events = list(log.events())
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
            started = events[0]
            if isinstance(started, TurnStarted) and not any(isinstance(e, TurnFinished) for e in events):
                self._observer(
                    Resuming(
                        started.question,
                        sum(isinstance(e, ToolFinished) for e in events),
                        any(isinstance(e, FinalRequested) for e in events),
                    )
                )
        return _Run(self, log, refs, prior, memory).go()

    def _record(self, log: TurnLog, event: TurnEvent) -> None:
        log.append(event)
        self._observer(event)


class _Run:
    """One run of a turn: the loop over its log."""

    def __init__(self, agent: Agent, log: TurnLog, refs: References, prior: Sequence[PriorTurn], memory: str) -> None:
        self.agent, self.log, self.refs, self.prior = agent, log, refs, prior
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
            final_at = _last_index(events, (FinalRequested,))
            outcome: Outcome | None
            if final_at >= 0:  # finalising: the investigation is over
                if response is not None and at > final_at and at == _last_index(events, (ModelResponded, Corrected)):
                    outcome = self.check(response, events[final_at:])
                else:
                    outcome = self.ask(events, finalising=True)
            elif response is not None and response.stop is StopReason.LENGTH:
                # cut off in this run: pause rather than loop; cut off in an earlier run: ask again
                outcome = Outcome.TRUNCATED if at >= self.first_event else self.ask(events)
            elif response is not None and response.message.tool_calls:
                pending = _unfinished(response.message.tool_calls, events[at + 1 :])
                outcome = self.execute(pending, events[at + 1 :]) if pending else self.ask(events)
            elif response is not None and at == len(events) - 1:  # replied without tools: its draft
                self.agent._record(self.log, FinalRequested(final.INSTRUCTION))
                outcome = None
            else:
                outcome = self.ask(events)
            if outcome is not None:
                if not outcome.finished:
                    self.agent._record(self.log, TurnPaused(outcome))
                return self.result(outcome, list(self.log.events()))

    def execute(self, calls: Sequence[ToolCall], after: Sequence[TurnEvent]) -> Outcome | None:
        """Run ``calls``, recording each before and after: a call started but not finished is run again."""
        started = {e.call.id for e in after if isinstance(e, ToolStarted)}
        for call in calls:
            if call.id not in started:
                self.agent._record(self.log, ToolStarted(call))
            self.refs.take_changes()  # nothing should be pending; start clean
            try:
                result = self.agent._toolbox.run(call, self.refs)
            except BaseException:
                self.refs.discard_changes()  # keys not recorded must not exist: a resumed run assigns them again
                raise
            self.tools_run += 1
            self.agent._record(self.log, ToolFinished(call.id, result.content, result.failed, self.refs.take_changes()))
        return None

    def ask(self, events: Sequence[TurnEvent], finalising: bool = False) -> Outcome | None:
        """The model's next step (``finalising``: its final answer, without tools, structured), or the outcome
        that pauses the turn."""
        if self.steps >= self.agent._limits.max_steps:
            return Outcome.STEP_LIMIT
        started = events[0]
        assert isinstance(started, TurnStarted)
        if not self.context_tokens:
            self.context_tokens = self.agent._llm.model().context_tokens
        context_tokens = self.context_tokens
        output = self.agent._limits.max_output_tokens
        reserve = (output if output is not None else context_tokens // 8) + self.agent._limits.context_margin
        tools = [] if finalising else self.agent._toolbox.specs()
        system = SYSTEM_PROMPT.format(documents=started.documents, memory=self.memory)
        try:
            context = build_context(
                system, self.prior, started.question, events[1:], tools, context_tokens - reserve, self.calibration
            )
        except ContextFullError:
            return Outcome.CONTEXT_LIMIT
        self.steps += 1
        self.agent._observer(ModelCalling(self.steps, context.tokens, context.elided))
        schema = final.SCHEMA if finalising else None
        response = self.agent._llm.chat(context.messages, tools, output, schema)
        self.agent._record(self.log, ModelResponded(response.message, response.stop, response.usage, response.model))
        self.input_tokens += response.usage.input_tokens or 0
        self.output_tokens += response.usage.output_tokens or 0
        if response.usage.input_tokens and context.tokens:
            estimated = context.tokens / self.calibration
            self.calibration = max(1.0, response.usage.input_tokens / estimated)
        return None

    def check(self, response: ModelResponded, finalising: Sequence[TurnEvent]) -> Outcome | None:
        """Finish the turn with the validated final answer, or send it back once with its problems."""
        answer = final.validate(response.message.content, response.stop is StopReason.LENGTH, self.refs)
        if answer.problems and not any(isinstance(e, Corrected) for e in finalising):
            self.agent._record(self.log, Corrected(final.correction(answer.problems)))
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


def _last_response(events: Sequence[TurnEvent]) -> tuple[ModelResponded | None, int]:
    for index in range(len(events) - 1, -1, -1):
        event = events[index]
        if isinstance(event, ModelResponded):
            return event, index
    return None, -1


def _last_index(events: Sequence[TurnEvent], kinds: tuple[type, ...]) -> int:
    return max((i for i, e in enumerate(events) if isinstance(e, kinds)), default=-1)


def _unfinished(calls: Sequence[ToolCall], after: Sequence[TurnEvent]) -> list[ToolCall]:
    done = {e.call_id for e in after if isinstance(e, ToolFinished)}
    return [call for call in calls if call.id not in done]
