"""The agent harness: the tool loop, the structured final answer and its validation, resuming at the
tool-call level, pausing at limits, the working context, reference keys and the event log. The LLM is
scripted and the toolbox is a fake that counts what it executes, so what is (and is not) run again on
resume is known."""

import itertools
import json
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from typing import Any

import pytest

from yada.agent import final
from yada.agent.budget import BudgetRequest, CallBudget, FixedBudget
from yada.agent.context import ContextFullError, PriorTurn, build_context
from yada.agent.curation import (
    NOTICE,
    Condensed,
    Curation,
    CurationFailure,
    OllamaCurator,
    Selection,
    curate,
    tool_specs,
)
from yada.agent.eventlog import KINDS, EventLimits, EventLog, LogEvent, event_log, log_events
from yada.agent.eventlog import specs as event_specs
from yada.agent.events import (
    CallBudgeted,
    Corrected,
    Curated,
    CurationFailed,
    EventRead,
    Finalising,
    FinalRequested,
    Finding,
    MemoryTurnLog,
    ModelFailed,
    ModelResponded,
    Outcome,
    Retrying,
    ToolFinished,
    ToolStarted,
    TurnEvent,
    TurnFinished,
    TurnPaused,
    TurnStarted,
    from_json,
    to_json,
)
from yada.agent.harness import STEPS, Agent, AgentLimits, ModelCalling
from yada.agent.history import TokenUsage, Turn, curated_shown, replay_notes
from yada.agent.refs import Cursor, Entity, Ref, RefChanges, References, RefKind
from yada.agent.results import stub
from yada.agent.retrieved import Retrieved, TurnRetrieval
from yada.agent.toolbox import Described, ToolResult
from yada.ids import BlockId, DocumentId, UnitId
from yada.investigation import (
    Extent,
    InvestigationMemory,
    Note,
    NoteCreated,
    Shown,
    Source,
    create_investigation_memory,
)
from yada.llm import (
    NO_USAGE,
    ChatResponse,
    LlmError,
    LlmGenerationError,
    LlmModel,
    Message,
    Role,
    StopReason,
    ToolCall,
    ToolSpec,
    Usage,
)
from yada.providers.memory.journal import JournalMemory

MODEL = LlmModel("fake", "scripted", "0" * 64, 32_768, frozenset({"completion", "tools"}))
DOC = DocumentId("doc1")


def says(
    content: str = "", *calls: ToolCall, reasoning: str | None = None, stop: StopReason | None = None
) -> ChatResponse:
    reason = stop or (StopReason.TOOL_CALLS if calls else StopReason.END)
    return ChatResponse(Message(Role.ASSISTANT, content, calls, reasoning=reasoning), reason, Usage(100, 10), MODEL)


def answers(
    answer: str = "The paper finds X.",
    findings: Sequence[tuple[str, Sequence[str]]] = (("X holds.", ("S1",)),),
    status: str = "answered",
) -> ChatResponse:
    """The model submits its final answer (with the ``submit_answer`` tool)."""
    data = {
        "status": status,
        "answer": answer,
        "findings": [{"text": s, "citations": list(c)} for s, c in findings],
    }
    return says("", ToolCall(f"submit-{next(_SUBMISSIONS)}", final.SUBMIT, data))


_SUBMISSIONS = itertools.count(1)


def call(call_id: str, passage: str) -> ToolCall:
    return ToolCall(call_id, "lookup", {"passage": passage})


class ScriptedLlm:
    """Gives the scripted responses in order (raising any that is an exception); records what it is sent."""

    def __init__(
        self,
        *script: ChatResponse | BaseException,
        context_tokens: int = 32_768,
        max_output_tokens: int | None = None,
    ) -> None:
        self.script = list(script)
        self.sent: list[tuple[Message, ...]] = []
        self.tools: list[tuple[ToolSpec, ...]] = []
        self.schemas: list[Mapping[str, Any] | None] = []
        self.outputs: list[int | None] = []
        """The output limit each call asked for."""
        self.context_tokens = context_tokens
        self.max_output_tokens = max_output_tokens

    def model(self) -> LlmModel:
        return replace(MODEL, context_tokens=self.context_tokens, max_output_tokens=self.max_output_tokens)

    def chat(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] = (),
        max_output_tokens: int | None = None,
        response_schema: Mapping[str, Any] | None = None,
    ) -> ChatResponse:
        self.sent.append(tuple(messages))
        self.tools.append(tuple(tools))
        self.schemas.append(response_schema)
        self.outputs.append(max_output_tokens)
        if not self.script:
            raise AssertionError("the model was asked more than scripted")
        step = self.script.pop(0)
        if isinstance(step, BaseException):
            raise step
        return step


class FakeToolbox:
    """One tool, ``lookup(passage)``: shows passage ``passage`` (a key per passage name). Counts executions;
    ``fail_on`` names a passage whose lookup raises (an interruption), once."""

    def __init__(self, fail_on: str | None = None, text: str = "Some text.", coverage: bool = False) -> None:
        self.coverage = coverage
        """Whether it shows the turn's content coverage (``[coverage: N shown]``: how many blocks it showed)."""
        self.executed: list[str] = []
        self.returned: list[int] = []
        """How many units the turn had returned when each lookup finished (its own included)."""
        self.fail_on = fail_on
        self.text = text

    def specs(self) -> list[ToolSpec]:
        return [
            ToolSpec("lookup", "Look up a passage.", {"type": "object", "properties": {"passage": {"type": "string"}}}),
            ToolSpec(
                "note",
                "Note a passage.",
                {"type": "object", "properties": {"text": {"type": "string"}, "passage": {"type": "string"}}},
            ),
        ]

    def content_coverage(self, refs: References, notes: InvestigationMemory) -> str:
        return f"[coverage: {len(notes.shown(DOC, turn=True))} shown]" if self.coverage else ""

    def collection(self) -> str:
        return "Papers (1 document(s))"

    def describe(self, ref: Ref) -> Described:
        """A document ``paper.pdf``, section ``Results``, and passages (blocks) on page 3."""
        if ref.kind is RefKind.DOCUMENT:
            return Described(ref.key, ref.kind, DOC, "paper.pdf")
        if ref.kind is RefKind.SECTION:
            return Described(ref.key, ref.kind, DOC, "Results", (BlockId(ref.id),))
        return Described(ref.key, ref.kind, DOC, "paper.pdf > Results", (BlockId(ref.id),), pages=(3,))

    def run(self, call: ToolCall, refs: References, notes: InvestigationMemory, retrieved: TurnRetrieval) -> ToolResult:
        if call.name == "note":
            ref = refs.get(str(call.arguments["passage"]))
            assert ref is not None
            source = self.describe(ref)
            created = notes.create_note(
                str(call.arguments["text"]), sources=[Source(source.document_id, source.block_ids)]
            )
            if self.fail_on == call.arguments["text"]:
                self.fail_on = None
                raise KeyboardInterrupt  # stopped after noting, before the result is recorded
            self.executed.append(call.id)
            return ToolResult(f"created [{created.id}]")
        if call.name != "lookup":
            return ToolResult(f"error: there is no tool {call.name!r}", failed=True)
        name = str(call.arguments["passage"])
        refs.add(RefKind.DOCUMENT, Entity.DOCUMENT, DOC)  # shown with the passage, as its document and section
        refs.add(RefKind.SECTION, Entity.BLOCK, "section-1")
        ref = refs.add(RefKind.PASSAGE, Entity.BLOCK, f"block-{name}")
        retrieved.record(DOC, [UnitId(f"unit-{name}")])
        notes.record_shown(DOC, [BlockId(f"block-{name}")], Extent.COMPLETE)
        if self.fail_on == name:
            self.fail_on = None
            raise KeyboardInterrupt  # the process is stopped partway through the tool
        self.executed.append(call.id)
        self.returned.append(len(retrieved.returned(DOC)))
        return ToolResult(f"lookup {name}: [{ref.key}] {self.text}")


def steps(used: int, limit: int = 8) -> str:
    """The investigation state's line for a run that has used ``used`` of its ``limit`` investigation steps."""
    return STEPS.format(used=used, limit=limit, remaining=limit - used)


def run(agent: Agent, log: MemoryTurnLog, question: str | None = "What does the paper find?") -> Any:
    return agent.run(log, References(), question)


def restarted(log: MemoryTurnLog) -> MemoryTurnLog:
    """The log as a new process reads it back from storage: through its JSON form."""
    return MemoryTurnLog([from_json(json.loads(json.dumps(to_json(event)))) for event in log.events()])


def kinds(log: MemoryTurnLog) -> list[str]:
    """The log's events by kind, but the budgets (``CallBudgeted``), which are tested on their own."""
    return [type(e).__name__ for e in log.events() if not isinstance(e, CallBudgeted)]


# --- the loop and the final answer ----------------------------------------------------------


def test_a_turn_investigates_with_tools_then_submits_its_answer_keeping_its_tools_throughout() -> None:
    llm = ScriptedLlm(
        says("", call("c1", "a"), call("c2", "b"), reasoning="Look both up."),
        answers("The paper finds X and Y.", [("X holds.", ["S1"]), ("Y holds.", ["[S1]", "【S2】"])]),
    )
    toolbox = FakeToolbox()
    log = MemoryTurnLog()
    notices: list[Any] = []

    result = Agent(llm, toolbox, observer=notices.append).run(log, References(), "What does the paper find?")

    assert (result.outcome, result.answer, result.problems) == (Outcome.ANSWERED, "The paper finds X and Y.", ())
    assert result.findings == (Finding("X holds.", ("S1",)), Finding("Y holds.", ("S1", "S2")))  # keys read, not added
    assert [(r.key, r.block_ids, r.pages) for r in result.citations] == [
        ("S1", ("block-a",), (3,)),
        ("S2", ("block-b",), (3,)),
    ]
    assert result.citations_valid and (result.steps, result.tools_run, result.usage) == (2, 2, Usage(200, 20))
    assert kinds(log) == [
        "TurnStarted",
        "ModelResponded",
        "ToolStarted",  # each call recorded before it runs...
        "ToolFinished",  # ...and its result as soon as it completes
        "ToolStarted",
        "ToolFinished",
        "ModelResponded",  # submit_answer: the model decides it is done
        "ToolStarted",
        "TurnFinished",  # accepted: the turn is over
    ]
    assert [[spec.name for spec in specs] for specs in llm.tools] == [
        [
            "lookup",
            "note",
            "list_events",
            "read_event",
            "search_events",
            "submit_answer",
        ]
    ] * 2
    assert llm.schemas == [None, None]  # no separate, schema-constrained phase
    investigating = llm.sent[1]
    assert [m.role for m in investigating] == [Role.SYSTEM, Role.USER, Role.ASSISTANT, Role.TOOL, Role.TOOL, Role.STATE]
    assert investigating[2].reasoning == "Look both up."  # the model's reasoning goes back while it calls tools
    finished = log.events()[-1]
    assert isinstance(finished, TurnFinished)
    assert set(to_json(finished)) == {"type", "outcome", "answer", "findings", "problems"}  # no list of citations
    assert [type(n).__name__ for n in notices].count("ModelCalling") == 2


def test_tool_mistakes_are_reported_to_the_model_and_not_found_answers_may_cite_what_was_checked() -> None:
    llm = ScriptedLlm(
        says("", ToolCall("c1", "delete", {})),
        says("", call("c2", "a")),
        says("Not in the documents."),
        answers("The documents do not say.", [("Only X is discussed.", ["S1"])], "not_found"),
    )
    log = MemoryTurnLog()

    result = run(Agent(llm, FakeToolbox()), log)

    failed = next(e for e in log.events() if isinstance(e, ToolFinished))
    assert failed.failed and "no tool 'delete'" in failed.content
    assert (result.outcome, result.citations_valid, [r.key for r in result.citations]) == (
        Outcome.NOT_FOUND,
        True,
        ["S1"],
    )


def test_a_not_found_answer_needs_no_findings() -> None:
    llm = ScriptedLlm(says("Nothing relevant."), answers("Nothing on this.", [], "not_found"))

    result = run(Agent(llm, FakeToolbox()), MemoryTurnLog())

    assert (result.outcome, result.findings, result.citations, result.citations_valid) == (
        Outcome.NOT_FOUND,
        (),
        (),
        True,
    )


# --- validation: refused once, then kept with its problems; no answer is always refused ----


def test_a_submission_that_does_not_validate_is_refused_once_and_the_model_goes_on_with_its_tools() -> None:
    llm = ScriptedLlm(
        says("", call("c1", "a")),
        answers(findings=[("X holds.", ["S1", "S9"])]),
        says("", call("c2", "b")),  # it can still investigate
        answers(),
    )
    log = MemoryTurnLog()

    result = run(Agent(llm, FakeToolbox()), log)

    refused = next(e for e in log.events() if isinstance(e, ToolFinished) and e.failed)
    assert refused.content.startswith("error: the answer was not accepted:\n- ")  # the facts, no instruction
    assert "S9 was never shown" in refused.content
    number = log.events().index(refused) + 1  # its key: its event's reference
    assert (llm.sent[2][-2].role, llm.sent[2][-2].content) == (Role.TOOL, f"[E{number}] " + refused.content)
    assert len(llm.tools[2]) == 6  # its tools, still
    assert result.outcome is Outcome.ANSWERED and result.citations_valid


def test_a_final_answer_still_invalid_after_correction_is_kept_with_its_problems_not_repaired() -> None:
    bad = answers("X [S7].", findings=[("X holds.", ["H1"])])  # keys written in the prose are not read
    llm = ScriptedLlm(says("", call("c1", "a")), bad, bad)
    log = MemoryTurnLog()

    result = run(Agent(llm, FakeToolbox()), log)

    finished = log.events()[-1]
    assert isinstance(finished, TurnFinished)
    assert (finished.answer, finished.findings) == ("X [S7].", (Finding("X holds.", ("H1",)),))  # as given
    assert finished.problems == ("H1 is a section key, not an FEU or block key",)
    assert result.outcome is Outcome.ANSWERED and not result.citations_valid and result.citations == ()


@pytest.mark.parametrize(
    ("content", "cut_off", "problems"),
    [
        ("not json", False, ("the response is not a JSON object",)),
        (
            '{"status": "answered", "answer": "X", "findi',
            True,
            ("the response was cut off at the output limit", "the response is not a JSON object"),
        ),
        (
            '{"status": "maybe", "answer": "", "findings": {}}',
            False,
            (
                '"status" must be "answered" or "not_found"',
                '"answer" must be non-empty text',
                '"findings" must be a list',
            ),
        ),
        ('{"status": "answered", "answer": "X", "findings": []}', False, ()),
        ('{"status": "answered", "answer": "X"}', False, ()),
        ('{"status": "answered", "answer": "X", "findings": [{"text": "Y", "citations": []}]}', False, ()),
        (
            '{"status": "answered", "answer": "X", "findings": [{"text": " ", "citations": []}]}',
            False,
            ("finding 1 has no text",),
        ),
        (
            '{"status": "answered", "answer": "X", "findings": [{"text": "Y", "citations": ["D1"]}]}',
            False,
            ("D1 is a document key, not an FEU or block key",),
        ),
        (
            '{"status": "answered", "answer": "X [S9]", "findings": [{"text": "Y", "citations": ["S9"]}]}',
            False,
            ("S9 was never shown in this conversation",),
        ),
    ],
    ids=[
        "not-json",
        "cut-off",
        "shapes",
        "no-findings-needed",
        "findings-left-out",
        "uncited-finding",
        "empty-finding",
        "document-key",
        "unknown-key",
    ],
)
def test_final_answers_are_validated_against_the_sessions_keys(
    content: str, cut_off: bool, problems: tuple[str, ...]
) -> None:
    refs = References()
    refs.add(RefKind.DOCUMENT, Entity.DOCUMENT, DOC)
    refs.add(RefKind.PASSAGE, Entity.BLOCK, "b1")

    assert final.validate(content, cut_off, refs).problems == problems


# --- resuming at the tool-call level ----------------------------------------------------


def test_an_interruption_partway_through_a_responses_tool_calls_resumes_at_the_unfinished_call() -> None:
    finish = (answers("X, Y, Z.", [("X, Y and Z hold.", ["S1", "S2", "S3"])]),)
    log = MemoryTurnLog()
    with pytest.raises(KeyboardInterrupt):
        run(
            Agent(ScriptedLlm(says("", call("c1", "a"), call("c2", "b"), call("c3", "c"))), FakeToolbox(fail_on="b")),
            log,
        )
    assert kinds(log)[-3:] == ["ToolStarted", "ToolFinished", "ToolStarted"]  # c2 requested, never finished

    toolbox = FakeToolbox()  # a new process: new objects, the log from storage
    resumed_log = restarted(log)
    result = run(Agent(ScriptedLlm(*finish), toolbox), resumed_log, question=None)

    assert toolbox.executed == ["c2", "c3"]  # c1's recorded result is reused, never executed again
    started = [e.call.id for e in resumed_log.events() if isinstance(e, ToolStarted) and e.call.name == "lookup"]
    assert started == ["c1", "c2", "c3"]
    assert result.outcome is Outcome.ANSWERED and [r.key for r in result.citations] == ["S1", "S2", "S3"]
    assert [r.block_ids for r in result.citations] == [("block-a",), ("block-b",), ("block-c",)]  # as uninterrupted
    assert (result.steps, result.tools_run) == (1, 2)


def test_an_interrupted_model_call_is_made_again_and_recorded_results_are_reused() -> None:
    log = MemoryTurnLog()
    with pytest.raises(LlmError):
        run(Agent(ScriptedLlm(says("", call("c1", "a")), LlmError("Ollama went away")), FakeToolbox()), log)

    toolbox, llm = FakeToolbox(), ScriptedLlm(answers())
    result = run(Agent(llm, toolbox), restarted(log), question=None)

    assert toolbox.executed == [] and result.outcome is Outcome.ANSWERED
    assert [m.role for m in llm.sent[0]][-3:-1] == [Role.ASSISTANT, Role.TOOL]  # the recorded round, as before


def test_a_turn_paused_by_an_earlier_version_while_finalising_goes_on_with_its_tools() -> None:
    log = MemoryTurnLog(
        [
            TurnStarted("Q?", "[D1] paper.pdf", RefChanges()),
            ModelResponded(says("Draft.").message, StopReason.END, Usage(1, 1), MODEL),
            FinalRequested("Now give your final answer as JSON."),
            TurnPaused(Outcome.STEP_LIMIT),
        ]
    )

    llm = ScriptedLlm(answers(findings=[], status="not_found"))
    result = run(Agent(llm, FakeToolbox()), restarted(log), question=None)

    assert result.outcome is Outcome.NOT_FOUND and len(llm.tools[0]) == 6
    assert llm.sent[0][-2] == Message.user("Now give your final answer as JSON.")  # shown as it was sent


def test_a_final_answer_recorded_but_not_yet_validated_is_finished_without_asking_the_model_again() -> None:
    log = MemoryTurnLog()
    run(Agent(ScriptedLlm(says("", call("c1", "a")), answers()), FakeToolbox()), log)
    unfinished = MemoryTurnLog([e for e in log.events() if not isinstance(e, TurnFinished)])

    result = run(Agent(ScriptedLlm(), FakeToolbox()), restarted(unfinished), question=None)  # no model calls left

    assert (result.outcome, result.answer, result.steps) == (Outcome.ANSWERED, "The paper finds X.", 0)


def test_a_reply_without_a_tool_call_finalises_offering_only_submit_answer() -> None:
    llm = ScriptedLlm(says("Draft: nothing here."), answers(findings=[], status="not_found"))
    log = MemoryTurnLog()

    result = run(Agent(llm, FakeToolbox()), log)

    assert kinds(log)[2] == "Finalising" and llm.sent[1][-2] == Message.user(final.FINALISE)
    assert llm.sent[1][-3].content == "Draft: nothing here."  # its reply, to submit
    assert [[spec.name for spec in tools] for tools in llm.tools] == [
        [
            "lookup",
            "note",
            "list_events",
            "read_event",
            "search_events",
            "submit_answer",
        ],
        ["submit_answer"],
    ]
    assert result.outcome is Outcome.NOT_FOUND


def test_a_submission_refused_while_finalising_returns_to_investigating_with_every_tool() -> None:
    llm = ScriptedLlm(
        says("", call("c1", "a")),
        says("A holds, I think."),
        answers("A holds.", [("A holds.", ["S9"])]),  # finalising: refused, S9 was never shown
        says("", call("c2", "b")),  # investigating again
        answers("A holds.", [("A holds.", ["S1"])]),
    )
    log = MemoryTurnLog()

    result = run(Agent(llm, FakeToolbox()), log)

    assert [len(tools) for tools in llm.tools] == [6, 6, 1, 6, 6]
    assert "S9 was never shown" in llm.sent[3][-2].content  # the refusal's reasons, then every tool again
    assert result.outcome is Outcome.ANSWERED and result.citations_valid


def test_finalisation_is_bounded_then_pauses_and_a_resumed_run_finalises_afresh() -> None:
    log = MemoryTurnLog()
    llm = ScriptedLlm(says("Draft."), says("Still a draft."), says("Draft again."))

    result = run(Agent(llm, FakeToolbox(), AgentLimits(finalisation_attempts=2)), log)

    assert result.outcome is Outcome.UNSUBMITTED and not result.finished
    assert [len(tools) for tools in llm.tools] == [6, 1, 1]  # two finalisation calls, no more
    assert kinds(log)[-2:] == ["Finalising", "TurnPaused"]
    resumed = ScriptedLlm(answers(findings=[], status="not_found"))
    assert run(Agent(resumed, FakeToolbox()), restarted(log), None).outcome is Outcome.NOT_FOUND
    assert [len(tools) for tools in resumed.tools] == [1]  # still finalising, with its own attempts


def test_the_investigation_state_follows_the_finalisation_instruction() -> None:
    llm = ScriptedLlm(says("", call("c1", "a")), says("Done."), answers())

    run(Agent(llm, FakeToolbox(coverage=True)), MemoryTurnLog())

    finalising = llm.sent[2]
    state = Message.state(f"{steps(2)}\n\n[coverage: 1 shown]")  # finalising uses no investigation step
    assert finalising[-2:] == (Message.user(final.FINALISE), state)


def test_other_tools_called_while_finalising_are_not_run() -> None:
    toolbox = FakeToolbox()
    llm = ScriptedLlm(says("Done."), says("", call("c1", "a")), answers(findings=[], status="not_found"))
    log = MemoryTurnLog()

    result = run(Agent(llm, toolbox), log)

    refused = next(e for e in log.events() if isinstance(e, ToolFinished))
    assert refused.failed and refused.content.startswith("error: lookup is not available while finalising")
    assert toolbox.executed == [] and [len(tools) for tools in llm.tools] == [6, 1, 1]
    assert result.outcome is Outcome.NOT_FOUND


def test_a_finished_turn_is_not_run_again() -> None:
    log = MemoryTurnLog()
    run(Agent(ScriptedLlm(answers(findings=[], status="not_found")), FakeToolbox()), log)

    result = run(Agent(ScriptedLlm(), FakeToolbox()), log, question=None)

    assert (result.outcome, result.steps, len(log.events())) == (Outcome.NOT_FOUND, 0, 5)


def test_a_turn_needs_a_question_to_start_and_none_to_continue() -> None:
    log = MemoryTurnLog()
    with pytest.raises(ValueError, match="needs a question"):
        run(Agent(ScriptedLlm(), FakeToolbox()), log, question=" ")
    log.append(TurnStarted("Q?", "[D1] paper.pdf", RefChanges()))
    with pytest.raises(ValueError, match="started already"):
        run(Agent(ScriptedLlm(), FakeToolbox()), log, question="Another?")


# --- limits pause, resumable --------------------------------------------------------------


def test_the_step_limit_pauses_the_turn_and_a_new_run_continues_it() -> None:
    log = MemoryTurnLog()
    paused = Agent(ScriptedLlm(says("", call("c1", "a"))), FakeToolbox(), AgentLimits(max_steps=1))
    result = run(paused, log)

    assert (result.outcome, result.finished, result.answer) == (Outcome.STEP_LIMIT, False, None)
    assert kinds(log)[-2:] == ["ToolFinished", "TurnPaused"]  # the work done is kept, the pause recorded

    toolbox = FakeToolbox()
    resumed = run(Agent(ScriptedLlm(answers()), toolbox, AgentLimits(max_steps=2)), restarted(log), None)
    assert resumed.outcome is Outcome.ANSWERED and toolbox.executed == []


def test_finalising_has_its_own_budget_so_using_the_last_investigation_step_still_lets_it_submit() -> None:
    llm = ScriptedLlm(says("Draft."), answers(findings=[], status="not_found"))

    result = run(Agent(llm, FakeToolbox(), AgentLimits(max_steps=1)), MemoryTurnLog())

    assert result.outcome is Outcome.NOT_FOUND and result.steps == 2  # one investigating, one finalising
    assert [len(tools) for tools in llm.tools] == [6, 1]


def test_a_refused_submission_returns_to_investigating_with_the_steps_the_run_has_left() -> None:
    log = MemoryTurnLog()
    llm = ScriptedLlm(
        says("", call("c1", "a")),
        says("A holds."),
        answers("A holds.", [("A holds.", ["S9"])]),  # finalising (not an investigation step): refused
    )

    result = run(Agent(llm, FakeToolbox(), AgentLimits(max_steps=2)), log)

    assert result.outcome is Outcome.STEP_LIMIT and kinds(log)[-1] == "TurnPaused"  # its 2 steps were used
    resumed = ScriptedLlm(says("", call("c2", "b")), answers("A holds.", [("A holds.", ["S1"])]))
    assert run(Agent(resumed, FakeToolbox(), AgentLimits(max_steps=2)), restarted(log), None).finished
    assert [len(tools) for tools in resumed.tools] == [6, 6]  # investigating again, with a fresh allowance


def test_a_response_cut_off_at_the_output_limit_is_recorded_its_calls_not_run_and_the_model_asked_once_more() -> None:
    cut = says("Looking it up", call("c1", "a"), reasoning="Partial thou", stop=StopReason.LENGTH)
    llm = ScriptedLlm(cut, answers(findings=[], status="not_found"))
    toolbox = FakeToolbox()
    log = MemoryTurnLog()

    result = run(Agent(llm, toolbox), log)

    assert result.outcome is Outcome.NOT_FOUND and toolbox.executed == []  # the cut-off call was never run
    assert kinds(log)[:4] == ["TurnStarted", "ModelResponded", "Retrying", "ModelResponded"]
    recorded = next(e for e in log.events() if isinstance(e, ModelResponded))
    assert recorded.stop is StopReason.LENGTH and recorded.message == cut.message  # recorded as it came
    told = next(e for e in log.events() if isinstance(e, Retrying))
    assert told.instruction.startswith("Your last response reached the output limit (4096 tokens, reasoning included)")
    retry = llm.sent[1]
    assert all("Looking it up" not in m.content and m.reasoning != "Partial thou" for m in retry)  # not shown again
    assert (retry[-2].role, retry[-2].content) == (Role.USER, told.instruction)  # the model is told
    assert retry[-1] == Message.state(steps(1))  # the cut-off call used a step
    assert result.steps == 2  # the retry is a model call like any other


def test_a_retry_cut_off_too_pauses_and_a_resumed_run_tells_the_model_and_asks_once_more() -> None:
    log = MemoryTurnLog()
    cut = says("The paper fi", stop=StopReason.LENGTH)
    result = run(Agent(ScriptedLlm(cut, cut), FakeToolbox()), log)
    assert result.outcome is Outcome.TRUNCATED and log.events()[-1] == TurnPaused(Outcome.TRUNCATED)
    assert kinds(log)[-4:] == ["ModelResponded", "Retrying", "ModelResponded", "TurnPaused"]  # one retry, no more

    llm = ScriptedLlm(answers(findings=[], status="not_found"))
    restored = restarted(log)
    resumed = run(Agent(llm, FakeToolbox()), restored, None)

    assert resumed.outcome is Outcome.NOT_FOUND
    after = kinds(restored)[kinds(restored).index("TurnPaused") + 1 :]
    assert after[:2] == ["Retrying", "ModelResponded"] and after[-1] == "TurnFinished"  # told, then asked once more
    assert all("The paper fi" not in m.content for m in llm.sent[0])  # cut-off responses are not sent back


def test_a_retry_counts_toward_the_runs_steps_and_pauses_when_none_are_left() -> None:
    log = MemoryTurnLog()
    llm = ScriptedLlm(says("", call("c1", "a"), stop=StopReason.LENGTH))

    result = run(Agent(llm, FakeToolbox(), AgentLimits(max_steps=1)), log)

    assert result.outcome is Outcome.STEP_LIMIT and len(llm.sent) == 1  # told, but no step left to ask with
    assert kinds(log)[-2:] == ["Retrying", "TurnPaused"]


def test_a_response_that_cannot_be_used_is_recorded_and_the_model_asked_once_more() -> None:
    unusable = LlmGenerationError("tool call 'lookup' has arguments that are not JSON")
    llm = ScriptedLlm(unusable, answers(findings=[], status="not_found"))
    log = MemoryTurnLog()

    result = run(Agent(llm, FakeToolbox()), log)

    assert result.outcome is Outcome.NOT_FOUND and result.steps == 2  # the retry is a model call like any other
    assert kinds(log)[:3] == ["TurnStarted", "ModelFailed", "ModelResponded"]
    assert ModelFailed("tool call 'lookup' has arguments that are not JSON") in log.events()
    assert llm.sent[0][:-1] == llm.sent[1][:-1]  # asked again as before: nothing of the failure is shown
    assert [llm.sent[0][-1], llm.sent[1][-1]] == [Message.state(steps(0)), Message.state(steps(1))]  # a step used


def test_a_retry_that_fails_too_pauses_and_a_resumed_run_asks_once_more() -> None:
    unusable = LlmGenerationError("Ollama error 500: error parsing tool call")
    log = MemoryTurnLog()
    result = run(Agent(ScriptedLlm(unusable, unusable), FakeToolbox()), log)
    assert result.outcome is Outcome.MODEL_FAILED and kinds(log)[-3:] == ["ModelFailed", "ModelFailed", "TurnPaused"]

    restored = restarted(log)
    resumed = run(Agent(ScriptedLlm(answers(findings=[], status="not_found")), FakeToolbox()), restored, None)

    assert resumed.outcome is Outcome.NOT_FOUND and kinds(restored)[-3:] == [
        "ModelResponded",
        "ToolStarted",
        "TurnFinished",
    ]


def test_a_failed_call_counts_toward_the_runs_steps_and_pauses_when_none_are_left() -> None:
    log = MemoryTurnLog()
    llm = ScriptedLlm(LlmGenerationError("tool call 'lookup' has arguments that are not an object"))

    result = run(Agent(llm, FakeToolbox(), AgentLimits(max_steps=1)), log)

    assert result.outcome is Outcome.STEP_LIMIT and len(llm.sent) == 1
    assert kinds(log)[-2:] == ["ModelFailed", "TurnPaused"]


def test_any_other_model_error_is_raised_at_once_and_the_turn_resumes_from_its_log() -> None:
    log = MemoryTurnLog()
    with pytest.raises(LlmError, match="Ollama went away"):
        run(Agent(ScriptedLlm(says("", call("c1", "a")), LlmError("Ollama went away")), FakeToolbox()), log)
    assert not any(isinstance(e, ModelFailed | TurnPaused) for e in log.events())  # not retried, not paused

    toolbox = FakeToolbox()
    resumed = run(Agent(ScriptedLlm(answers()), toolbox), restarted(log), None)

    assert resumed.outcome is Outcome.ANSWERED and toolbox.executed == []  # its recorded result reused


def test_a_round_with_no_room_left_is_given_none_and_the_turn_pauses() -> None:
    # Recovering from it is AL-01's: here the context holds the first call's prompt and 20 tokens more, too few for
    # the model's message and any of its result.
    log = MemoryTurnLog()
    llm = ScriptedLlm(says("", call("c1", "a")), context_tokens=prompt_tokens() + 20 + 256 + 64)
    toolbox = FakeToolbox(text="word " * 2000)

    result = run(Agent(llm, toolbox, AgentLimits(budget=FixedBudget(fallback_output_tokens=256, margin=64))), log)

    finished = next(e for e in log.events() if isinstance(e, ToolFinished))
    assert (finished.share, finished.shown) == (0, 0)  # never more than there is: no forced minimum
    assert finished.content.endswith("word " * 2000)  # kept whole all the same
    assert result.outcome is Outcome.CONTEXT_LIMIT and not result.finished
    assert kinds(log)[-2:] == ["ToolFinished", "TurnPaused"]


def prompt_tokens() -> int:
    """The estimated size of a turn's first call (system message, question and tools), as the harness builds it."""
    notices: list[Any] = []
    probe = ScriptedLlm(answers(findings=[], status="not_found"))
    Agent(probe, FakeToolbox(), observer=notices.append).run(MemoryTurnLog(), References(), "Q?")
    return next(n for n in notices if isinstance(n, ModelCalling)).context_tokens


def test_the_final_call_is_built_within_the_context_budget() -> None:
    # Room beyond the prompt for one tool result of 900 words (about 1,150 tokens) and the model's messages, not
    # two: the final call must leave the earlier result out. Relative to the prompt, whatever its size.
    reserve = 256 + 64
    context = prompt_tokens() + reserve + 1700
    llm = ScriptedLlm(says("", call("c1", "a")), says("", call("c2", "b")), answers(), context_tokens=context)
    notices: list[Any] = []
    agent = Agent(
        llm,
        FakeToolbox(text="word " * 900),
        AgentLimits(budget=FixedBudget(fallback_output_tokens=256, margin=64)),
        notices.append,
    )

    result = run(agent, MemoryTurnLog())

    final_call = [n for n in notices if isinstance(n, ModelCalling)][-1]
    assert result.outcome is Outcome.ANSWERED
    assert final_call.elided >= 1 and final_call.context_tokens <= context - reserve  # earlier results left out
    assert llm.sent[-1][3].content.startswith("[E6 left out: lookup a: [S1] word")  # E6: the event of its result


class RecordingBudget:
    """A budget policy giving each call its own limits (as a dynamic policy would), recording what it was asked."""

    def __init__(self, *budgets: CallBudget) -> None:
        self.budgets = list(budgets)
        self.asked: list[tuple[LlmModel, BudgetRequest]] = []

    def budget(self, model: LlmModel, request: BudgetRequest) -> CallBudget:
        self.asked.append((model, request))
        return self.budgets[request.step - 1]


def test_every_call_is_budgeted_by_the_policy_within_the_models_bounds_and_its_limits_enforced() -> None:
    llm = ScriptedLlm(says("", call("c1", "a")), says("Done."), answers(), max_output_tokens=2048)
    policy = RecordingBudget(CallBudget(20_000, 1000), CallBudget(19_000, 900), CallBudget(18_000, 800))
    notices: list[Any] = []

    result = run(Agent(llm, FakeToolbox(), AgentLimits(budget=policy), notices.append), MemoryTurnLog())

    assert result.outcome is Outcome.ANSWERED
    assert llm.outputs == [1000, 900, 800]  # each call's own output limit reaches the model
    calls = [n for n in notices if isinstance(n, ModelCalling)]
    assert all(c.context_tokens <= b.prompt_tokens for c, b in zip(calls, policy.budgets, strict=True))
    assert [r for _, r in policy.asked] == [BudgetRequest(1), BudgetRequest(2), BudgetRequest(3)]  # once a call
    assert {m.context_tokens for m, _ in policy.asked} == {32_768}  # the model's bounds, asked once per run
    assert {m.max_output_tokens for m, _ in policy.asked} == {2048}


def test_a_calls_prompt_budget_is_enforced_by_compaction_and_pausing() -> None:
    llm = ScriptedLlm(says("", call("c1", "a")), says("", call("c2", "b")))
    notices: list[Any] = []
    tight = RecordingBudget(CallBudget(100_000, 256), CallBudget(prompt_tokens() + 10, 256))

    result = run(
        Agent(llm, FakeToolbox(text="word " * 2000), AgentLimits(budget=tight), notices.append), MemoryTurnLog()
    )

    assert result.outcome is Outcome.CONTEXT_LIMIT  # the second call's budget cannot hold the latest result
    assert len(llm.sent) == 1


def test_by_default_a_calls_output_limit_is_the_models_own_bound() -> None:
    stated = ScriptedLlm(answers(findings=[], status="not_found"), max_output_tokens=16_384)
    unstated = ScriptedLlm(answers(findings=[], status="not_found"))

    run(Agent(stated, FakeToolbox()), MemoryTurnLog())
    run(Agent(unstated, FakeToolbox()), MemoryTurnLog())

    assert (stated.outputs, unstated.outputs) == ([16_384], [4096])  # the fallback only when the model does not say


# --- the working context ------------------------------------------------------------------


def turn_events(*results: str) -> list[TurnEvent]:
    events: list[TurnEvent] = []
    for n, content in enumerate(results):
        message = says("", call(f"c{n}", "x"), reasoning=f"step {n}").message
        events.append(ModelResponded(message, StopReason.TOOL_CALLS, Usage(1, 1), MODEL))
        events.append(ToolStarted(call(f"c{n}", "x")))
        events.append(ToolFinished(f"c{n}", content, False, RefChanges()))
    return events


def test_every_model_message_goes_back_with_its_reasoning_on_every_call() -> None:
    llm = ScriptedLlm(
        says("", call("c1", "a"), reasoning="First, a."),
        says("", call("c2", "b"), reasoning="Then b."),
        answers(),
    )

    run(Agent(llm, FakeToolbox()), MemoryTurnLog())

    sent = [[m.reasoning for m in context if m.role is Role.ASSISTANT] for context in llm.sent]
    assert sent == [[], ["First, a."], ["First, a.", "Then b."]]  # none of the turn's reasoning filtered out


def test_the_context_compacts_older_tool_results_first_then_earlier_turns_never_the_latest_round() -> None:
    big = "read [H2] Results: [S4] " + "word " * 400
    events = turn_events(big, big, "latest [S9] " + "word " * 400)
    prior = [PriorTurn("Earlier?", "Earlier answer."), PriorTurn("Before?", "Before answer.")]

    roomy = build_context("system", prior, "Q?", events, [], budget=100_000)
    tight = build_context("system", prior, "Q?", events, [], budget=1000)

    assert (roomy.elided, roomy.left_out) == (0, 0) and roomy.messages[-1].role is Role.TOOL  # no note: nothing out
    tools = [m for m in tight.messages if m.role is Role.TOOL]
    # each result is keyed by its event (E1 the first of ``events``: a step is its message, call and result)
    assert tools[0].content == stub(3, big) and tools[0].content.startswith("[E3 left out: read [H2] Results: [S4]")
    assert tools[-1].content.startswith("[E9] latest [S9]")  # the model responds to it next: never left out
    assert tight.elided == 2 and tight.tokens <= 1000
    reasoning = [m.reasoning for m in tight.messages if m.role is Role.ASSISTANT and m.tool_calls]
    assert reasoning == ["step 0", "step 1", "step 2"]  # compacted or not, every model message keeps its reasoning
    assert tight.messages[-1] == Message.state(
        "Tool results left out to save context are kept whole. list_events, search_events and read_event reach every "
        "event of the session by its key [E#]."
    )  # what was left out can be found and read again
    status = build_context("system", prior, "Q?", events, [], budget=1000, status="[coverage]")
    assert status.messages[-1].role is Role.STATE and status.messages[-1].content.startswith("[coverage]\n\nTool")
    assert status.messages[-2].content.startswith("[E9] latest [S9]")  # the latest result, as it is
    assert sum("[coverage]" in m.content for m in status.messages) == 1


def test_at_most_a_bounded_number_of_stubs_is_kept_the_earliest_steps_left_out_beyond_them() -> None:
    events = turn_events(*[f"result {n} [S{n}] " + "word " * 300 for n in range(6)])

    context = build_context("system", [], "Q?", events, [], budget=900, max_stubs=2)

    calls = [c.id for m in context.messages if m.role is Role.ASSISTANT for c in m.tool_calls]
    tools = [m.content for m in context.messages if m.role is Role.TOOL]
    assert calls == ["c3", "c4", "c5"] and context.steps_left_out == 3  # each step whole: its message, its result
    assert tools[0].startswith("[E12 left out: result 3 [S3] word") and tools[0].endswith("…]")
    assert tools[1].startswith("[E15 left out: ") and tools[2].startswith("[E18] result 5 [S5]")
    assert "earliest steps of this turn are left out of the conversation, with their results (E3-E9)" in (
        context.messages[-1].content
    )
    assert context.elided == 5 and context.tokens <= 900


def test_earlier_turns_are_left_out_oldest_first_when_compaction_is_not_enough() -> None:
    prior = [PriorTurn(f"Q{n}?", "answer " * 200) for n in range(3)]

    context = build_context("system", prior, "Now?", [], [], budget=500)
    with_status = build_context("system", prior, "Now?", [], [], budget=500, status="[status]")

    questions = [m.content for m in context.messages if m.role is Role.USER]
    assert questions == ["Q2?", "Now?"] and context.left_out == 2
    assert with_status.messages[-2:] == (Message.user("Now?"), Message.state("[status]"))
    assert with_status.tokens > context.tokens  # counted in the budget
    with pytest.raises(ContextFullError):
        build_context("system " * 1000, [], "Now?", [], [], budget=500)


def test_the_summary_of_earlier_turns_follows_the_system_message_and_is_never_left_out() -> None:
    prior = [PriorTurn(f"Q{n}?", "answer " * 200) for n in range(3)]

    without = build_context("system", prior, "Now?", [], [], budget=500)
    context = build_context("system", prior, "Now?", [], [], budget=500, summary="Earlier: Q0, Q1, Q2.")

    roles = [m.role for m in context.messages]
    assert roles[:2] == [Role.SYSTEM, Role.SYSTEM] and context.messages[1].content == "Earlier: Q0, Q1, Q2."
    assert [m.content for m in context.messages if m.role is Role.USER] == ["Q2?", "Now?"]  # Q0, Q1 left out
    assert context.left_out == without.left_out == 2 and context.tokens > without.tokens  # counted, always kept


# --- reference keys -----------------------------------------------------------------------


def test_a_key_always_names_the_same_entity_holds_only_its_id_and_replays_exactly() -> None:
    refs = References()
    first = refs.add(RefKind.PASSAGE, Entity.UNIT, "u1")
    again = refs.add(RefKind.PASSAGE, Entity.UNIT, "u1")  # the same FEU, by whichever tool: the same key
    block = refs.add(RefKind.PASSAGE, Entity.BLOCK, "b1")  # a block (its content may overlap the FEU's): its own key
    section = refs.add(RefKind.SECTION, Entity.BLOCK, "s1")
    refs.set_cursor(section.key, 2, "cursor-2")
    changes = refs.take_changes()

    replayed = References()
    replayed.apply(changes)

    assert (first.key, again, block.key, section.key) == ("S1", first, "S2", "H1")
    assert first == Ref("S1", RefKind.PASSAGE, Entity.UNIT, "u1")  # the entity's ID only: nothing copied
    assert replayed.get("S1") == first and replayed.cursor("H1", 2) == "cursor-2"
    assert replayed.add(RefKind.PASSAGE, Entity.BLOCK, "b2").key == "S3"  # numbering continues
    with pytest.raises(ValueError, match="names something else"):
        replayed.apply(RefChanges((replace(first, id="u2"),)))


def test_unrecorded_changes_can_be_discarded() -> None:
    refs = References()
    kept = refs.add(RefKind.PASSAGE, Entity.BLOCK, "b1")
    refs.set_cursor("H1", 2, "c1")
    refs.take_changes()
    refs.add(RefKind.PASSAGE, Entity.BLOCK, "b2")
    refs.set_cursor("H1", 2, "c2")

    refs.discard_changes()

    assert refs.get("S2") is None and refs.cursor("H1", 2) == "c1"
    assert refs.add(RefKind.PASSAGE, Entity.BLOCK, "b3").key == "S2" and refs.get("S1") == kept


# --- tool results: shares of the room, kept whole, read again (AL-02) ---------------------------------

LINES = "".join(f"line {n} " + "word " * 15 + "\n" for n in range(400))  # about 36,000 characters
SMALL = AgentLimits(budget=FixedBudget(fallback_output_tokens=256, margin=64))  # with an 8,192-token window


class SizedToolbox(FakeToolbox):
    """``lookup`` shows each passage with its own text."""

    def __init__(self, **texts: str) -> None:
        super().__init__()
        self.texts = texts

    def run(self, call: ToolCall, refs: References, notes: InvestigationMemory, retrieved: TurnRetrieval) -> ToolResult:
        self.text = self.texts[str(call.arguments["passage"])]
        return super().run(call, refs, notes, retrieved)


def round_of(*passages: str) -> tuple[list[ToolFinished], ScriptedLlm, list[Any]]:
    """One round looking up ``passages`` (each ``LINES`` but ``small``), then a submission, in an 8,192 window."""
    calls = [call(f"c{n}", p) for n, p in enumerate(passages, start=1)]
    llm = ScriptedLlm(says("", *calls), answers(), context_tokens=8192)
    notices: list[Any] = []
    log = MemoryTurnLog()
    toolbox = SizedToolbox(**{p: "small" if p == "small" else LINES for p in passages})

    result = run(Agent(llm, toolbox, SMALL, notices.append), log)

    assert result.outcome is Outcome.ANSWERED
    return [e for e in log.events() if isinstance(e, ToolFinished)][: len(passages)], llm, notices


def test_a_rounds_calls_share_its_room_equally_and_a_result_larger_than_its_share_is_shown_in_part() -> None:
    finished, llm, notices = round_of("a", "b", "small")

    assert len({e.share for e in finished}) == 1  # one share for every call of the round
    share = finished[0].share
    assert share is not None and 3 * share < 8192 - 256 - 64  # within the next call's prompt budget
    assert all(e.content.endswith(LINES) for e in finished[:2])  # kept whole in the log
    assert finished[0].shown is not None and finished[2].shown is None  # the small one shown whole
    shown = [m.content for m in llm.sent[1] if m.role is Role.TOOL]
    # each keyed by its event: the turn's question, a budget, the model's message, then each call and its result
    assert shown[0].startswith("[E6] lookup a: [S1] line 0 ") and shown[2] == "[E10] lookup small: [S3] small"
    assert shown[0].endswith(f"([E6] continues at character {finished[0].shown} of {len(finished[0].content)})")
    assert shown[0].split("\n")[-2].startswith("line ")  # cut at a line end
    assert all(math.ceil(len(m) / 4) <= share for m in shown)
    calling = [n for n in notices if isinstance(n, ModelCalling)]
    assert calling[1].elided == 0 and calling[1].context_tokens <= 8192 - 256 - 64  # the round fits as it is


def test_a_share_is_the_rooms_equal_part_and_one_left_unused_is_not_given_to_another() -> None:
    two, _, _ = round_of("a", "b")
    three, _, _ = round_of("a", "b", "small")

    assert two[0].share is not None and three[0].share is not None
    assert abs(2 * two[0].share - 3 * three[0].share) <= 40  # the same room, in two parts or three
    shown = [e.shown or 0 for e in (three[0], three[1], two[0])]
    assert 0 < shown[0] == shown[1] < shown[2]  # the small result's unused share is not given to the others


def read_call(call_id: str, event: str, **arguments: Any) -> ToolCall:
    return ToolCall(call_id, "read_event", {"event": event, **arguments})


def test_read_event_reads_a_result_from_an_offset_without_calling_its_tool_again_or_making_a_new_result() -> None:
    llm = ScriptedLlm(
        says("", call("c1", "a")),
        says(
            "",
            read_call("r1", "E6", chars=100),
            read_call("r2", "E6", offset=100, chars=100),
            read_call("r3", "E6", chars=60, mode="source"),
            read_call("r4", "E99"),
        ),
        says("", call("c2", "b")),
        answers(),
        context_tokens=8192,
    )
    log = MemoryTurnLog()
    toolbox = SizedToolbox(a=LINES, b="small")

    run(Agent(llm, toolbox, SMALL), log)

    stored, first, second, source, refused, after = [e for e in log.events() if isinstance(e, ToolFinished)]
    assert toolbox.executed == ["c1", "c2"]  # the lookup was not run again
    assert (first.content, first.read, second.read) == ("", EventRead("E6", 0, 100), EventRead("E6", 100, 200))
    assert source.read == EventRead("E6", 0, 60, "source")
    assert log.events().index(stored) + 1 == 6  # its key, E6: its event's reference
    assert refused.failed and refused.content == "error: there is no event E99"
    shown = [m.content for m in llm.sent[2] if m.role is Role.TOOL]
    header = (
        f'read_event [E6] turn 1 · tool_finished · lookup {{"passage": "a"}}, characters 0-100 of {len(stored.content)}'
    )
    assert shown[1] == (
        f"{header}; more follow\n{stored.content[:100]}\n(more: read_event with the same arguments and offset 100)"
    )
    assert shown[2].startswith("read_event [E6] turn 1 · tool_finished · lookup") and "characters 100-200" in shown[2]
    assert shown[3].split("\n")[1] == json.dumps(to_json(stored), ensure_ascii=False)[:60]  # its stored form
    assert "original source, characters 0-60" in shown[3]
    last = f"[E{log.events().index(after) + 1}] lookup b: [S2] small"  # reads take no key: the next result is keyed
    assert [m.content for m in llm.sent[3] if m.role is Role.TOOL][-1] == last
    assert after.read is None


class ItemsToolbox(FakeToolbox):
    """``lookup`` shows three blocks as a read shows them, each item from its key: a short one, a long one, a short
    one; it records all three as shown whole (``complete``) or partially."""

    def __init__(self, long: str, complete: bool = True) -> None:
        super().__init__()
        self.long, self.complete = long, complete

    def run(self, call: ToolCall, refs: References, notes: InvestigationMemory, retrieved: TurnRetrieval) -> ToolResult:
        keys = [refs.add(RefKind.PASSAGE, Entity.BLOCK, f"block-{n}").key for n in (1, 2, 3)]
        extent = Extent.COMPLETE if self.complete else Extent.PARTIAL
        notes.record_shown(DOC, [BlockId(f"block-{n}") for n in (1, 2, 3)], extent)
        texts = ["The first block.", self.long, "The third block."]
        items = [f"  [{key}] body\n{text}" for key, text in zip(keys, texts, strict=True)]
        return ToolResult("read [H1] Results, part 1; no more\n[H1] Results\n" + "\n".join(items))


def test_a_result_shown_in_part_counts_each_block_as_far_as_it_was_shown() -> None:
    llm = ScriptedLlm(says("", call("c1", "a")), answers(findings=[]), context_tokens=8192)
    log = MemoryTurnLog()
    notes = create_investigation_memory()

    run_with = Agent(llm, ItemsToolbox(LINES), SMALL)
    run_with.run(log, References(), "What?", notes=notes)

    finished = next(e for e in log.events() if isinstance(e, ToolFinished))
    assert finished.shown is not None and finished.content.index("The third") > finished.shown  # cut in block 2
    assert notes.shown(DOC) == {BlockId("block-1"): Extent.COMPLETE, BlockId("block-2"): Extent.PARTIAL}
    assert finished.notes == (
        Shown(DOC, (BlockId("block-1"),), Extent.COMPLETE),
        Shown(DOC, (BlockId("block-2"),), Extent.PARTIAL),
    )  # the third block, past the cut, did not reach the model: uncovered


def test_a_result_shown_whole_counts_its_blocks_as_its_tool_recorded_them() -> None:
    for complete, extent in ((True, Extent.COMPLETE), (False, Extent.PARTIAL)):
        notes = create_investigation_memory()
        llm = ScriptedLlm(says("", call("c1", "a")), answers(findings=[]))

        Agent(llm, ItemsToolbox("A short second block.", complete)).run(
            MemoryTurnLog(), References(), "Q?", notes=notes
        )

        assert notes.shown(DOC) == {BlockId(f"block-{n}"): extent for n in (1, 2, 3)}  # as recorded: nothing was cut


def test_a_read_part_fits_its_share_and_is_rebuilt_from_the_event_across_a_resume() -> None:
    llm = ScriptedLlm(says("", call("c1", "a")), says("", read_call("r1", "E6", chars=24_000)), context_tokens=8192)
    log = MemoryTurnLog()
    limits = AgentLimits(max_steps=2, budget=FixedBudget(fallback_output_tokens=256, margin=64))

    first = run(Agent(llm, SizedToolbox(a=LINES * 3), limits), log)  # pauses after its read
    resumed = ScriptedLlm(answers(), context_tokens=8192)
    run(Agent(resumed, SizedToolbox(a=LINES * 3), limits), restarted(log), None)

    finished = [e for e in log.events() if isinstance(e, ToolFinished)][-1]
    assert first.outcome is Outcome.STEP_LIMIT and finished.read is not None and finished.share is not None
    assert 0 < finished.read.end < 24_000  # no more than the call's share holds
    shown = [m.content for m in resumed.sent[0] if m.role is Role.TOOL][-1]
    assert shown.startswith("read_event [E6]") and shown.endswith(f"offset {finished.read.end})")  # rebuilt
    assert math.ceil(len(shown) / 4) <= finished.share


def test_results_are_keyed_across_the_session_and_an_earlier_turns_can_be_read() -> None:
    first = MemoryTurnLog()
    run(Agent(ScriptedLlm(says("", call("c1", "a")), answers()), SizedToolbox(a="first text")), first)
    read = read_call("r1", "E6")  # the first turn's lookup: its sixth event
    llm = ScriptedLlm(says("", call("c2", "b"), read), answers())
    second = MemoryTurnLog()

    Agent(llm, SizedToolbox(b="second text")).run(
        second, References(), "And b?", earlier=[Turn(1, tuple(first.events()))]
    )

    shown = [m.content for m in llm.sent[1] if m.role is Role.TOOL]
    assert len(first.events()) == 9  # events are numbered across the session: this turn's begin at E10
    assert shown[0] == "[E15] lookup b: [S1] second text"
    assert shown[1] == (
        'read_event [E6] turn 1 · tool_finished · lookup {"passage": "a"}, characters 0-25 of 25; no more\n'
        "lookup a: [S1] first text"
    )


def test_a_calls_budget_is_decided_once_recorded_and_kept_across_resumes_with_steps_counted_across_the_turn() -> None:
    policy = RecordingBudget(*(CallBudget(20_000 - 1000 * n, 1000) for n in range(4)))
    llm = ScriptedLlm(says("", call("c1", "a")), says("", call("c2", "b")))
    log = MemoryTurnLog()

    first = run(Agent(llm, FakeToolbox(), AgentLimits(max_steps=1, budget=policy)), log)  # pauses after a round
    resumed = ScriptedLlm(says("", call("c2", "b")), answers())
    second = run(Agent(resumed, FakeToolbox(), AgentLimits(max_steps=2, budget=policy)), restarted(log), None)

    assert (first.outcome, second.outcome) == (Outcome.STEP_LIMIT, Outcome.ANSWERED)
    assert [r for _, r in policy.asked] == [BudgetRequest(1), BudgetRequest(2), BudgetRequest(3)]  # once a call
    budgeted = [e for e in log.events() if isinstance(e, CallBudgeted)]
    assert budgeted == [CallBudgeted(1, 20_000, 1000), CallBudgeted(2, 19_000, 1000)]  # step 2's, before it paused
    finished = next(e for e in log.events() if isinstance(e, ToolFinished))
    assert finished.share is not None and finished.share < 19_000  # the round's room came from step 2's budget
    assert resumed.outputs[0] == 1000  # the resumed run's first call is step 2: its recorded budget, not asked again


# --- the log's JSON form ------------------------------------------------------------------


def test_usages_add_up_each_count_over_the_responses_that_report_it() -> None:
    assert Usage(100, 10, 40) + Usage(50, None, None) == Usage(150, 10, 40)
    assert NO_USAGE + NO_USAGE == NO_USAGE  # nothing reported: unknown, not zero


def test_a_turns_token_usage_is_its_model_calls_and_curations_across_every_run() -> None:
    first, second = Usage(1000, 50, 0), Usage(1200, 60, 900)
    events: list[TurnEvent] = [
        ModelResponded(says("", call("c1", "a")).message, StopReason.TOOL_CALLS, first, MODEL),
        TurnPaused(Outcome.STEP_LIMIT),  # a resumed run's calls count too
        Curated(1, "h", (), 1, 0, 1, 1, 1, 1, (), "m", 1, 0.0, 0.0, Usage(3000, 200, 0)),
        CurationFailed("no selection", 1, 1, "m", 2, 0.0, 0.0, Usage(500, 20, None)),
        ModelResponded(says("Done.").message, StopReason.END, second, MODEL),
    ]

    used = Turn(1, (TurnStarted("Q?", "", RefChanges()), *events)).usage

    assert used == TokenUsage(Usage(2200, 110, 900), Usage(3500, 220, 0))
    assert used + used == TokenUsage(Usage(4400, 220, 1800), Usage(7000, 440, 0))  # a session's: its turns'


def test_the_ollama_curator_reports_the_tokens_of_its_calls() -> None:
    replies = iter(
        [
            {"message": {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "list_events"}}]},
             "prompt_eval_count": 900, "eval_count": 30, "prompt_eval_cached_count": 600},
            {"message": {"role": "assistant", "content": "",
                         "tool_calls": [{"function": {"name": "submit_selection", "arguments": {"events": []}}}]},
             "prompt_eval_count": 950, "eval_count": 20},
            {"message": {"role": "assistant", "content": "short"}, "prompt_eval_count": 400, "eval_count": 80},
        ]
    )  # fmt: skip
    curator = OllamaCurator(lambda method, path, body: next(replies), "gemma4:31b", {})
    events = log_events([turn_events("x")])

    selection = curator.select("Q?", EventLog(events), 8)
    condensed = curator.condense("long", 10, 40)

    assert selection.usage == Usage(1850, 50, 600) and condensed == Condensed("short", Usage(400, 80, None))


def test_every_event_reads_back_from_its_json_form() -> None:
    ref = References().add(RefKind.PASSAGE, Entity.UNIT, "u1")
    message = says("", call("c1", "a"), reasoning="r").message
    events: list[TurnEvent] = [
        TurnStarted("Q?", "[D1] paper.pdf", RefChanges((ref,), (Cursor("H1", 2, "cur"),))),
        ModelResponded(message, StopReason.TOOL_CALLS, Usage(5, None, 1), MODEL),
        ToolStarted(call("c1", "a")),
        ToolFinished("c1", "content", True, RefChanges()),
        ToolFinished(
            "c2",
            "created [N1]",
            False,
            RefChanges(),
            (NoteCreated(Note("N1", "X.", "", (Source(DOC, (BlockId("b1"),)),))),),
            (Retrieved(DOC, (UnitId("u1"), UnitId("u2"))),),
        ),
        ToolFinished("c3", "a long result", False, RefChanges(), shown=6, share=256),
        CallBudgeted(2, 27_648, 4096),
        ToolFinished("c4", "", False, RefChanges(), share=300, read=EventRead("E3", 6, 13, "source")),
        FinalRequested("Now give your final answer as JSON."),
        Corrected(final.NO_SUBMISSION),
        Finalising(final.FINALISE),
        Retrying("Your last response reached the output limit."),
        ModelFailed("tool call 'lookup' has arguments that are not JSON"),
        Curated(2, "h", ("E3",), 50, 1, 80, 40, 900, 9, (), "m", 2, 1.5, 2.5, Usage(3000, 200, 1200)),
        CurationFailed("no selection", 900, 9, "m", 8, 3.0, 0.0, Usage(500, None, None)),
        TurnPaused(Outcome.STEP_LIMIT),
        TurnFinished(Outcome.ANSWERED, "A.", (Finding("X.", ("S1",)),), ("S9 was never shown",)),
    ]

    assert [from_json(json.loads(json.dumps(to_json(e)))) for e in events] == events
    curated = next(e for e in events if isinstance(e, Curated))
    earlier = {k: v for k, v in to_json(curated).items() if k != "usage"}  # recorded before usage was
    assert from_json(earlier) == replace(curated, usage=NO_USAGE)  # unknown, not zero
    with pytest.raises(ValueError, match="not a turn event"):
        from_json({"type": "mystery"})


# --- the investigation's notes ---------------------------------------------------------------


def note(call_id: str, text: str, passage: str = "S1") -> ToolCall:
    return ToolCall(call_id, "note", {"text": text, "passage": passage})


def test_notes_are_recorded_with_tool_results_and_rebuilt_on_resume_never_put_into_the_context() -> None:
    llm = ScriptedLlm(says("", call("c1", "a")), says("", note("c2", "A holds.")))
    log = MemoryTurnLog()

    paused = Agent(llm, FakeToolbox(), AgentLimits(max_steps=2)).run(log, References(), "What holds?")

    noted = [e for e in log.events() if isinstance(e, ToolFinished)][-1]
    assert paused.outcome is Outcome.STEP_LIMIT
    assert [type(n).__name__ for n in noted.notes] == ["NoteCreated"]  # recorded with the call's result

    notes = JournalMemory()
    resumed_llm = ScriptedLlm(answers("A holds.", [("A holds.", ["S1"])]))
    result = Agent(resumed_llm, FakeToolbox()).run(restarted(log), References(), None, notes=notes)

    assert [n.text for n in notes.notes()] == ["A holds."]  # replayed from the log
    sent = [m for context in resumed_llm.sent for m in context]
    assert not any("A holds." in m.content for m in sent if m.role is not Role.TOOL)  # only the tool result shows it
    assert result.outcome is Outcome.ANSWERED


def test_notes_of_an_interrupted_tool_call_are_discarded_then_made_once_on_resume() -> None:
    log = MemoryTurnLog()
    script = (says("", call("c1", "a"), note("c2", "A holds.")),)
    with pytest.raises(KeyboardInterrupt):
        run(Agent(ScriptedLlm(*script), FakeToolbox(fail_on="A holds.")), log)

    notes = JournalMemory()
    toolbox = FakeToolbox()
    finish = (answers("A holds.", [("A holds.", ["S1"])]),)
    Agent(ScriptedLlm(*finish), toolbox).run(restarted(log), References(), None, notes=notes)

    assert toolbox.executed == ["c2"] and [n.id for n in notes.notes()] == ["N1"]  # once, not N1 and N2


def test_a_turn_adds_to_the_sessions_earlier_notes() -> None:
    notes = JournalMemory()
    notes.create_note("Earlier.")
    notes.take_changes()
    llm = ScriptedLlm(says("", call("c1", "z"), note("c2", "Later.")), answers())

    Agent(llm, FakeToolbox()).run(MemoryTurnLog(), References(), "More?", notes=notes)

    assert [(n.id, n.text) for n in notes.notes()] == [("N1", "Earlier."), ("N2", "Later.")]


# --- content coverage and FEUs returned --------------------------------------------------------


def test_the_feus_returned_are_the_turns_own_and_start_empty_with_every_question() -> None:
    toolbox = FakeToolbox()
    first = ScriptedLlm(says("", call("c1", "a"), call("c2", "b"), call("c3", "a")), answers())
    second = ScriptedLlm(says("", call("c1", "a")), answers())

    Agent(first, toolbox).run(MemoryTurnLog(), References(), "First?")
    log = MemoryTurnLog()
    Agent(second, toolbox).run(log, References(), "Second?")

    assert toolbox.returned == [1, 2, 2, 1]  # unique units, counted afresh for the second question
    recorded = [e.retrieved for e in log.events() if isinstance(e, ToolFinished)]
    assert recorded[0] == (Retrieved(DOC, (UnitId("unit-a"),)),)


def test_the_feus_returned_are_rebuilt_on_resume_without_what_an_interrupted_call_returned() -> None:
    log = MemoryTurnLog()
    with pytest.raises(KeyboardInterrupt):
        run(Agent(ScriptedLlm(says("", call("c1", "a"), call("c2", "b"))), FakeToolbox(fail_on="b")), log)

    toolbox, resumed = FakeToolbox(), restarted(log)
    Agent(ScriptedLlm(says("", call("c3", "a")), answers()), toolbox).run(resumed, References(), None)

    assert toolbox.executed == ["c2", "c3"] and toolbox.returned == [2, 2]  # a replayed, b returned once
    recorded = [
        (e.call_id, [u for r in e.retrieved for u in r.unit_ids])
        for e in resumed.events()
        if isinstance(e, ToolFinished)
    ]
    assert recorded == [("c1", ["unit-a"]), ("c2", ["unit-b"]), ("c3", [])]


def test_content_coverage_ends_each_context_once_as_its_own_message_once_something_was_shown() -> None:
    llm = ScriptedLlm(says("", call("c1", "a"), call("c2", "b")), says("", call("c3", "a")), answers())
    log = MemoryTurnLog()

    Agent(llm, FakeToolbox(coverage=True)).run(log, References(), "What?")

    first, second, third = llm.sent
    assert first[-2:] == (Message.user("What?"), Message.state(steps(0)))  # nothing shown yet: steps only
    coverage = [Message.state(f"{steps(n)}\n\n[coverage: 2 shown]") for n in (1, 2)]
    assert [second[-1], third[-1]] == coverage
    assert second[-2].role is Role.TOOL and "coverage" not in second[-2].content  # results as they are
    assert all(sum(m.content.count("[coverage:") for m in context) <= 1 for context in llm.sent)
    assert not any("coverage" in e.content for e in log.events() if isinstance(e, ToolFinished))


def test_content_coverage_is_rebuilt_from_the_log_for_a_resumed_turn() -> None:
    log = MemoryTurnLog()
    Agent(ScriptedLlm(says("", call("c1", "a"), call("c2", "b"))), FakeToolbox(), AgentLimits(max_steps=1)).run(
        log, References(), "What?"
    )

    resumed = ScriptedLlm(answers())
    Agent(resumed, FakeToolbox(coverage=True)).run(restarted(log), References(), None)

    assert resumed.sent[0][-1] == Message.state(f"{steps(0)}\n\n[coverage: 2 shown]")  # a fresh allowance


def test_content_coverage_is_kept_for_the_turn_and_for_the_session() -> None:
    notes = create_investigation_memory()
    toolbox = FakeToolbox(coverage=True)
    first = ScriptedLlm(says("", call("c1", "a"), call("c2", "b")), answers())
    second = ScriptedLlm(says("", call("c1", "a")), says("", call("c2", "a")), answers())

    Agent(first, toolbox).run(MemoryTurnLog(), References(), "First?", notes=notes)
    log = MemoryTurnLog()
    Agent(second, toolbox).run(log, References(), "Second?", notes=notes)

    assert second.sent[0][-1] == Message.state(steps(0))  # nothing shown yet this turn
    assert second.sent[1][-1] == Message.state(f"{steps(1)}\n\n[coverage: 1 shown]")  # a, shown again this turn
    assert set(notes.shown(DOC)) == {BlockId("block-a"), BlockId("block-b")}  # the session's
    assert set(notes.shown(DOC, turn=True)) == {BlockId("block-a")}
    shown = [e.notes for e in log.events() if isinstance(e, ToolFinished)]
    assert shown == [(Shown(DOC, (BlockId("block-a"),), Extent.COMPLETE),), ()]  # new to the turn, then nothing new


# --- the session's events -------------------------------------------------------------------------


def first_turn() -> tuple[Turn, References]:
    """A finished turn 1: it looked up a and b, and answered."""
    log, refs = MemoryTurnLog(), References()
    llm = ScriptedLlm(says("", call("c1", "a"), call("c2", "b")), answers("A and B.", [("A holds.", ["S1"])]))
    Agent(llm, FakeToolbox(text="First text.")).run(log, refs, "What about a?")
    refs.take_changes()
    return Turn(1, tuple(log.events())), refs


def results(log: MemoryTurnLog) -> list[str]:
    return [e.content for e in log.events() if isinstance(e, ToolFinished)]


def events_call(call_id: str, name: str, **arguments: Any) -> ToolCall:
    return ToolCall(call_id, name, arguments)


def test_list_events_lists_the_sessions_events_and_each_turns_question_and_outcome() -> None:
    earlier, refs = first_turn()
    turns = ["turn_started", "turn_finished", "turn_paused"]
    llm = ScriptedLlm(
        says(
            "",
            call("c3", "c"),
            events_call("l1", "list_events", kinds=turns),
            events_call("l2", "list_events", turn=1, limit=3),
            events_call("l3", "list_events", turn=1, limit=3, part=2),
            events_call("s1", "search_events", query="FIRST text", turn=1),
        ),
        answers(),
    )
    log = MemoryTurnLog()

    Agent(llm, FakeToolbox()).run(log, refs, "And c?", earlier=[earlier])

    overview, first, second, found = results(log)[1:5]
    assert overview.splitlines() == [
        "list_events: 3 event(s) in all; part 1: 3 returned (1-3); no more",
        "[E1] turn 1 · turn_started · 13 chars: What about a?",
        "[E11] turn 1 · turn_finished · 43 chars: Answer (answered): A and B. - A holds. [S1]",
        "[E12] turn 2 · turn_started · 6 chars: And c?",
    ]
    assert first.splitlines()[0] == "list_events turn 1: 11 event(s) in all; part 1: 3 returned (1-3); more follow"
    assert first.splitlines()[-1] == "(more: list_events with the same arguments and part 2)"
    assert second.splitlines()[1].startswith("[E4] turn 1 · tool_started")
    assert (
        found.splitlines()[0]
        == 'search_events "FIRST text" in turn 1: 2 event(s) in all; part 1: 2 returned (1-2); no more'
    )
    assert found.splitlines()[1].startswith("[E6] turn 1 · tool_finished · 26 chars: …")  # around the first word
    assert found.splitlines()[1].endswith("lookup a: [S1] First text.")


def test_event_tool_mistakes_are_reported_as_facts() -> None:
    earlier, refs = first_turn()
    llm = ScriptedLlm(
        says(
            "",
            events_call("l1", "list_events", turn=9),
            events_call("l2", "list_events", kinds=["mystery"]),
            events_call("l3", "list_events", since="yesterday"),
            events_call("s1", "search_events", query=" "),
            read_call("r1", "E6", offset=999),
            read_call("r2", "E6", mode="raw"),
        ),
        answers(),
    )
    log = MemoryTurnLog()

    Agent(llm, FakeToolbox()).run(log, refs, "And c?", earlier=[earlier])

    assert results(log)[:6] == [
        "error: there is no turn 9: the turns are 1 to 2",
        "error: 'kinds' must be some of " + ", ".join(KINDS),
        "error: list_events has no argument 'since' (it was not run); its arguments are: turn, kinds, limit, part",
        "error: 'query' must be a non-empty string",
        "error: 'offset' 999 is past E6's 26 characters",
        "error: 'mode' must be one of text, source",
    ]
    assert all(e.failed for e in log.events() if isinstance(e, ToolFinished))


def test_an_empty_reply_is_not_an_answer_and_finalises() -> None:
    llm = ScriptedLlm(says("", call("c1", "a")), says("  "), answers())
    log = MemoryTurnLog()

    result = run(Agent(llm, FakeToolbox()), log)

    finalising = next(e for e in log.events() if isinstance(e, Finalising))
    assert finalising.instruction == final.FINALISE and result.outcome is Outcome.ANSWERED
    assert [len(t) for t in llm.tools] == [6, 6, 1]  # only submit_answer after the empty reply


def test_a_submission_that_is_no_answer_is_always_refused() -> None:
    empty = says("", ToolCall("s1", final.SUBMIT, {"status": "answered", "answer": " ", "findings": []}))
    extra = says(
        "",
        ToolCall("s2", final.SUBMIT, {"status": "maybe", "answer": "X.", "findings": [], "confidence": 1}),
    )
    llm = ScriptedLlm(says("", call("c1", "a")), empty, extra, answers())
    log = MemoryTurnLog()

    result = run(Agent(llm, FakeToolbox()), log)

    refusals = [e.content for e in log.events() if isinstance(e, ToolFinished) and e.failed]
    assert len(refusals) == 2 and '"answer" must be non-empty text' in refusals[0]
    assert "submit_answer has no argument 'confidence'" in refusals[1]
    assert '"status" must be "answered" or "not_found"' in refusals[1]
    assert result.outcome is Outcome.ANSWERED and result.answer == "The paper finds X."


def test_an_accepted_submission_ends_the_turn_and_calls_after_it_are_not_run() -> None:
    toolbox = FakeToolbox()
    submission = answers(findings=[], status="not_found")
    llm = ScriptedLlm(says("", *submission.message.tool_calls, call("c9", "z")))
    log = MemoryTurnLog()

    result = run(Agent(llm, toolbox), log)

    assert result.outcome is Outcome.NOT_FOUND and toolbox.executed == []
    assert kinds(log)[-1] == "TurnFinished"


def test_a_finding_with_fields_of_its_own_says_what_a_finding_has() -> None:
    refs = References()
    refs.add(RefKind.PASSAGE, Entity.BLOCK, "b1")
    content = '{"status": "answered", "answer": "X.", "findings": [{"fact": "X", "passage": "S1"}]}'

    problems = final.validate(content, False, refs).problems

    assert "finding 1 has 'fact', 'passage': a finding has only 'text' and 'citations' (a list)" in problems


# --- context curation ---------------------------------------------------------------------


def every_entry(events: list[LogEvent]) -> list[str]:
    return [event.key for event in events]


class FakeCurator:
    """Selects as ``choose`` decides, given the log's entries (``None``: no submission), exploring through the tools as
    a model would; condenses to the next of ``condensed``. Records what it was given."""

    model = "fake-curator"

    def __init__(
        self,
        choose: Callable[[list[LogEvent]], Sequence[str] | None] = every_entry,
        condensed: Sequence[str] = ("condensed",),
    ) -> None:
        self.choose = choose
        self.condensed = list(condensed)
        self.given: list[list[LogEvent]] = []
        self.condensing: list[tuple[str, int]] = []

    def select(self, task: str, tools: EventLog, max_steps: int) -> Selection:
        self.given.append(list(tools.events))
        chosen = self.choose(list(tools.events))
        if chosen is None:
            return Selection(None, max_steps, f"no selection submitted within {max_steps} steps", SELECTING)
        return Selection(tuple(chosen), 1, usage=SELECTING)

    def condense(self, content: str, budget: int, chars: int) -> Condensed:
        self.condensing.append((content, budget))
        return Condensed(self.condensed.pop(0) if len(self.condensed) > 1 else self.condensed[0], CONDENSING)


SELECTING = Usage(1000, 50, 400)
"""What the fake curator's selection reports using."""
CONDENSING = Usage(800, 100, 0)
"""What each of its condensations reports using."""


def test_the_curators_events_are_the_sessions_original_events_whole_its_own_records_left_out() -> None:
    earlier = turn_events("earlier result")
    current = [*turn_events("x " * 5000), Curated(1, "h", (), 1, 0, 1, 1, 1, 1, (), "m", 1, 0.0, 0.0)]

    events = log_events([earlier, current])

    assert [e.key for e in events] == [f"E{n}" for n in range(1, 7)]  # E7, the curation, left out
    assert [e.turn for e in events] == [1, 1, 1, 2, 2, 2]
    assert [from_json(json.loads(e.source)) for e in events] == [*earlier, *current[:3]]  # nothing lost
    assert events[0].kind == "model_responded" and '"reasoning": "step 0"' in events[0].source
    assert events[0].text == 'Reasoning: step 0\n→ lookup {"passage": "x"}'  # readable
    assert (events[2].title, events[2].text) == ('lookup {"passage": "x"}', "earlier result")
    curation = event_log([earlier, current]).run("read_event", {"event": "E7"})
    assert curation == "error: E7 is not an event of the log (a curation record)"


def test_the_curator_and_the_investigator_have_the_same_event_tools() -> None:
    log = event_log([turn_events("x")])

    names = [spec["function"]["name"] for spec in tool_specs(log)]

    assert names == ["list_events", "read_event", "search_events", "submit_selection"]


def test_the_submission_tools_follow_the_definition_contract_in_the_agreed_vocabulary() -> None:
    submit_selection = tool_specs(event_log([turn_events("x")]))[-1]["function"]

    for description in (final.SPEC.description, submit_selection["description"]):
        assert "\n\nUse it: " in description and "\n\nReturns: " in description
        assert "passage" not in description and "entr" not in description
    assert "is refused once, then accepted with its problems recorded" in final.SPEC.description  # retrying: usage
    assert submit_selection["parameters"]["required"] == ["events"]
    assert "an empty list selects none" in submit_selection["description"]
    assert "left out of the selection, and recorded" in submit_selection["description"]


def test_a_finding_may_be_uncited_and_a_refusal_states_only_what_did_not_check_out() -> None:
    refs = References()
    refs.add(RefKind.PASSAGE, Entity.BLOCK, "b1")

    uncited = final.check_submission({"status": "answered", "answer": "X.", "findings": [{"text": "X."}]}, refs)
    extra = final.check_submission({"status": "answered", "answer": "X.", "confidence": 1}, refs)

    assert uncited.usable and uncited.problems == () and uncited.findings == (Finding("X.", ()),)
    assert final.SCHEMA["properties"]["findings"]["items"]["required"] == ["text"]  # as validation accepts
    assert extra.problems == (
        "submit_answer has no argument 'confidence'; its arguments are: status, answer, findings",
    )
    assert final.rejection(extra.problems) == (
        "error: the answer was not accepted:\n"
        "- submit_answer has no argument 'confidence'; its arguments are: status, answer, findings"
    )


def test_the_curator_submits_its_selection_as_events_and_is_told_when_it_is_not_a_list() -> None:
    replies = iter(
        [
            {"message": {"role": "assistant", "content": "",
                         "tool_calls": [{"function": {"name": "submit_selection", "arguments": {"events": "E1"}}}]}},
            {"message": {"role": "assistant", "content": "",
                         "tool_calls": [{"function": {"name": "submit_selection", "arguments": {"events": []}}}]}},
        ]
    )  # fmt: skip
    sent: list[Any] = []

    def transport(method: str, path: str, body: Any) -> Any:
        sent.append(body)
        return next(replies)

    selection = OllamaCurator(transport, "m", {}).select("Q?", event_log([turn_events("x")]), 8)

    assert selection.references == () and selection.steps == 2  # an empty selection: none selected
    assert sent[1]["messages"][-1]["content"] == "error: 'events' must be a list of event keys (E#)"
    assert "3 events, E1 to E3" in sent[0]["messages"][1]["content"]  # the agreed vocabulary


def test_a_read_recorded_by_read_result_reads_back_as_a_read_of_the_results_text() -> None:
    finished = {
        "type": "tool_finished",
        "call_id": "r",
        "content": "",
        "failed": False,
        "changes": {"refs": [], "cursors": []},
    }
    earlier = from_json({**finished, "read": {"result": "E3", "start": 6, "end": 13}})  # before read_event

    assert isinstance(earlier, ToolFinished) and earlier.read == EventRead("E3", 6, 13, "text")
    event = log_events([turn_events("a long result")])[2]
    assert event.content("text") == "a long result"  # a tool result's text is its result, as read_result read it


def test_the_event_tools_take_their_limits_and_parts_as_the_other_tools_do() -> None:
    limits = EventLimits(
        events_listed=4, events_listed_max=6, events_found=2, events_found_max=3, read_chars=5, read_chars_max=8
    )
    log = EventLog(log_events([turn_events(*(f"result {n}" for n in range(10)))]), limits)

    default = log.run("list_events", {}).splitlines()
    most = log.run("list_events", {"limit": 50}).splitlines()
    found = log.run("search_events", {"query": "result", "limit": 50, "part": 2}).splitlines()
    past = log.run("search_events", {"query": "result", "part": 9})
    schema = {spec.name: spec.parameters["properties"] for spec in event_specs(limits)}

    assert default[0] == "list_events: 30 event(s) in all; part 1: 4 returned (1-4); more follow"
    assert most[0] == "list_events: 30 event(s) in all; part 1: 6 returned (1-6); more follow"  # the maximum
    assert found[0] == 'search_events "result": 10 event(s) in all; part 2: 3 returned (4-6); more follow'
    assert found[-1] == "(more: search_events with the same arguments and part 3)"
    assert past == 'search_events "result": 10 event(s) in all; part 9: 0 returned; no more'
    assert log.read({"event": "E3"}) == EventRead("E3", 0, 5) and log.read({"event": "E3", "chars": 99}).end == 8
    assert (schema["list_events"]["limit"]["maximum"], schema["search_events"]["limit"]["maximum"]) == (6, 3)
    assert schema["read_event"]["chars"]["maximum"] == 8


def test_read_event_reads_any_event_in_full_as_readable_text() -> None:
    finished = TurnFinished(Outcome.ANSWERED, "A.", (Finding("X.", ("S1",)),), ("S9 was never shown",))
    log = event_log([[TurnStarted("Q?", "[D1] paper.pdf", RefChanges()), finished]])

    read = log.run("read_event", {"event": "E2"})

    text = "Answer (answered): A.\n- X. [S1]\nCitation problems: S9 was never shown"
    assert read == f"read_event [E2] turn 1 · turn_finished, characters 0-{len(text)} of {len(text)}; no more\n{text}"


def test_an_unknown_tool_is_refused_alike_for_the_investigator_and_the_curator() -> None:
    llm = ScriptedLlm(says("", ToolCall("c1", "lookupp", {})), answers(findings=[]))
    log = MemoryTurnLog()
    replies = iter(
        [
            {"message": {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "list_entries"}}]}},
            {"message": {"role": "assistant", "content": "",
                         "tool_calls": [{"function": {"name": "submit_selection", "arguments": {"events": []}}}]}},
        ]
    )  # fmt: skip
    sent: list[Any] = []

    def transport(method: str, path: str, body: Any) -> Any:
        sent.append(body)
        return next(replies)

    run(Agent(llm, FakeToolbox()), log)
    OllamaCurator(transport, "m", {}).select("Q?", event_log([turn_events("x")]), 8)

    refused = next(e for e in log.events() if isinstance(e, ToolFinished))
    assert refused.failed and refused.content == (
        "error: there is no tool 'lookupp'; the tools are: lookup, note, list_events, read_event, search_events, "
        "submit_answer"
    )
    assert sent[1]["messages"][-1]["content"] == (
        "error: there is no tool 'list_entries'; the tools are: list_events, read_event, search_events, "
        "submit_selection"
    )


def test_a_result_read_again_counts_toward_the_turns_coverage_whole_or_in_part() -> None:
    notes = create_investigation_memory()
    first = MemoryTurnLog()
    Agent(ScriptedLlm(says("", call("c1", "a")), answers()), FakeToolbox()).run(first, References(), "A?", notes=notes)
    llm = ScriptedLlm(
        says("", read_call("r1", "E6", chars=3), read_call("r2", "E3")),
        says("", read_call("r3", "E6")),
        answers(findings=[]),
    )
    log = MemoryTurnLog()

    Agent(llm, FakeToolbox()).run(log, References(), "B?", notes=notes, earlier=[Turn(1, tuple(first.events()))])

    reads = [e.notes for e in log.events() if isinstance(e, ToolFinished)]
    assert reads == [
        (Shown(DOC, (BlockId("block-a"),), Extent.PARTIAL),),  # part of the result
        (),  # a model response shows nothing of the documents
        (Shown(DOC, (BlockId("block-a"),), Extent.COMPLETE),),  # all of it: as its call recorded it
    ]
    assert notes.shown(DOC, turn=True) == {BlockId("block-a"): Extent.COMPLETE}


def test_a_curated_history_counts_what_it_shows_again_whole_unless_condensed() -> None:
    lookup = ToolFinished("c1", "text", False, RefChanges(), (Shown(DOC, (BlockId("b1"),), Extent.COMPLETE),))
    read = ToolFinished(
        "r1", "", False, RefChanges(), (Shown(DOC, (BlockId("b2"),), Extent.COMPLETE),), read=EventRead("E1", 0, 4)
    )
    events: dict[str, TurnEvent] = {"E1": lookup, "E2": read}
    curated = Curated(1, "h", ("E1", "E2", "E9"), 50, 0, 80, 40, 900, 9, (), "m", 2, 1.5, 2.5)

    assert curated_shown(curated, events) == (Shown(DOC, (BlockId("b1"),), Extent.COMPLETE),)  # not the read's
    assert curated_shown(replace(curated, condensed=1), events) == (Shown(DOC, (BlockId("b1"),), Extent.PARTIAL),)
    memory = JournalMemory()
    replay_notes(
        [Turn(1, (TurnStarted("Q?", "", RefChanges()), lookup)), Turn(2, (replace(curated, references=("E2",)),))],
        memory,
    )
    memory.begin_turn()
    replay_notes([Turn(2, (lookup, curated))], memory)  # a later turn: its curation shows E1 again
    assert memory.shown(DOC, turn=True) == {BlockId("b1"): Extent.COMPLETE}


def test_the_event_tools_list_read_in_parts_losslessly_and_search_the_whole_log() -> None:
    events = log_events([turn_events("alpha " * 3000, "beta gamma")])
    tools = EventLog(events)

    listed = tools.run("list_events", {"limit": 2, "part": 2})
    texts, sources = "", ""
    for mode, into in (("text", "texts"), ("source", "sources")):
        offset, whole = 0, ""
        while True:
            part = tools.run("read_event", {"event": "E3", "offset": offset, "chars": 5000, "mode": mode})
            lines = part.split("\n", 1)[1].rsplit("\n(more: ", 1)
            whole += lines[0]
            if len(lines) == 1:
                break
            assert lines[1] == f"read_event with the same arguments and offset {offset + len(lines[0])})"
            offset += len(lines[0])
        if into == "texts":
            texts = whole
        else:
            sources = whole
    found = tools.run("search_events", {"query": "GAMMA beta"})

    assert listed.startswith("list_events: 6 event(s) in all; part 2: 2 returned (3-4); more follow\n[E3] turn 1")
    assert texts == "alpha " * 3000 and sources == events[2].source  # read back whole, exactly, in either form
    assert (
        found.startswith('search_events "GAMMA beta": 1 event(s) in all') and "\n[E6] turn 1 · tool_finished" in found
    )
    assert tools.run("read_event", {"event": "E99"}) == "error: there is no event E99"


def measured(text: str) -> int:
    return len(text) // 4


def test_curation_returns_the_selected_entries_unchanged_when_they_fit_else_condenses_until_they_do() -> None:
    log = EventLog(log_events([turn_events("small", "big " * 400)]))
    entries = log.events
    pick = FakeCurator(lambda es: ["E3", "E1", "E99"])
    over = FakeCurator(lambda es: ["E6"], condensed=["still " * 200, "short"])

    fits = curate(pick, "Q?", log, lambda refs: 1000, measured, 8)
    condensed = curate(over, "Q?", log, lambda refs: 50, measured, 8)
    failing = curate(FakeCurator(lambda es: ["E6"], condensed=["long " * 200]), "Q?", log, lambda r: 50, measured, 2)

    assert isinstance(fits, Curation) and fits.condensed == 0 and fits.unknown == ("E99",)
    assert fits.references == ("E1", "E3") and fits.history == f"{entries[0].source}\n\n{entries[2].source}"
    assert isinstance(condensed, Curation) and (condensed.history, condensed.condensed) == ("short", 2)
    assert over.condensing[1][0] == ("still " * 200).strip()  # condensed again: its own output, not reselected
    assert condensed.references == ("E6",)  # kept by the harness, whatever the condenser wrote
    assert isinstance(failing, CurationFailure) and failing.reason.startswith("condensed 2 time(s)")
    assert (fits.usage, condensed.usage, failing.usage) == (  # every model call's tokens, selecting and condensing
        SELECTING,
        SELECTING + CONDENSING + CONDENSING,
        SELECTING + CONDENSING + CONDENSING,
    )


def test_with_a_curator_an_input_that_does_not_fit_is_curated_from_the_original_log_every_time() -> None:
    passages = ["a", "b", "c", "d", "e"]
    llm = ScriptedLlm(*(says("", call(f"c{n}", p)) for n, p in enumerate(passages, 1)), answers(), context_tokens=8192)
    curator = FakeCurator(lambda es: [e.key for e in es if e.kind == "tool_finished"][:1], ["condensed history"])
    log = MemoryTurnLog()

    result = run(Agent(llm, SizedToolbox(**dict.fromkeys(passages, LINES)), SMALL, curator=curator), log)

    assert result.outcome is Outcome.ANSWERED
    events = list(log.events())
    curations = [e for e in events if isinstance(e, Curated)]
    assert len(curations) >= 2 and not any(isinstance(e, CurationFailed) for e in events)
    curator_used = sum((c.usage for c in curations), NO_USAGE)
    assert result.turn_usage.curator == curator_used and curator_used.input_tokens  # recorded with each curation
    assert result.turn_usage.investigator.input_tokens == 100 * result.steps  # each response's, as reported
    first = events.index(curations[0])
    result_entry = next(e for e in curator.given[0] if e.kind == "tool_finished")
    assert curations[0].references == (result_entry.key,) and curations[0].history == "condensed history"
    assert curations[0].condensed == 1 and 0 < curations[0].history_tokens <= curations[0].budget
    assert curations[0].selected_tokens > curations[0].budget  # the whole result did not fit: condensed
    assert json.loads(curator.condensing[0][0])["content"].endswith(LINES)  # the whole result, not what was shown
    later = curator.given[1]
    assert all(e.kind != "curated" for e in later)  # never an earlier curation
    assert [e.key for e in later][: len(curator.given[0])] == [e.key for e in curator.given[0]]
    assert later[0].kind == "turn_started"  # the original log, from its start
    sent = llm.sent[sum(isinstance(e, ModelResponded) for e in events[:first])]
    assert sent[2].role is Role.USER and sent[2].content.startswith(NOTICE)
    assert f"Drawn from events: {result_entry.key}." in sent[2].content and sent[2].content.endswith(
        "condensed history"
    )
    assert sent[3].role is Role.ASSISTANT and sent[4].role is Role.TOOL  # the latest round, as it is
    replayed = ScriptedLlm(context_tokens=8192)
    again = run(Agent(replayed, SizedToolbox(), SMALL, curator=FakeCurator()), restarted(log), None)
    assert again.outcome is Outcome.ANSWERED and not replayed.sent


def test_a_curation_that_fails_is_recorded_and_the_call_compacted_instead() -> None:
    passages = ["a", "b", "c"]
    llm = ScriptedLlm(*(says("", call(f"c{n}", p)) for n, p in enumerate(passages, 1)), answers(), context_tokens=8192)
    log = MemoryTurnLog()
    notices: list[Any] = []

    result = run(
        Agent(
            llm,
            SizedToolbox(**dict.fromkeys(passages, LINES)),
            SMALL,
            notices.append,
            curator=FakeCurator(lambda es: None),
        ),
        log,
    )

    assert result.outcome is Outcome.ANSWERED
    failures = [e for e in log.events() if isinstance(e, CurationFailed)]
    assert failures and failures[0].reason == "no selection submitted within 8 steps"
    assert not any(isinstance(e, Curated) for e in log.events())
    calling = [n for n in notices if isinstance(n, ModelCalling)]
    assert any(n.elided > 0 for n in calling)  # compacted, as without a curator


@pytest.mark.parametrize("curator", [FakeCurator(), None])
def test_the_model_reads_the_original_event_log_by_reference_whether_curating_or_compacting(
    curator: FakeCurator | None,
) -> None:
    read = read_call("r1", "E3", mode="source")
    llm = ScriptedLlm(says("", call("c1", "a")), says("", read), answers())
    log = MemoryTurnLog()

    result = run(Agent(llm, FakeToolbox(), curator=curator), log)

    assert result.outcome is Outcome.ANSWERED
    assert {"list_events", "read_event", "search_events"} <= {t.name for t in llm.tools[0]}  # in both modes
    event = log_events([list(log.events())])[2]
    finished = next(e for e in log.events() if isinstance(e, ToolFinished) and e.call_id == "r1")
    assert event.key == "E3" and finished.read == EventRead("E3", 0, len(event.source), "source")  # in full
    shown = [m.content for m in llm.sent[2] if m.role is Role.TOOL][-1]
    assert shown.endswith(event.source)
