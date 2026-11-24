"""The agent harness: the tool loop, the structured final answer and its validation, resuming at the
tool-call level, pausing at limits, the working context, reference keys and the event log. The LLM is
scripted and the toolbox is a fake that counts what it executes, so what is (and is not) run again on
resume is known."""

import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

import pytest

from yada.agent import final
from yada.agent.context import ContextFullError, PriorTurn, build_context
from yada.agent.events import (
    Corrected,
    FinalRequested,
    Finding,
    MemoryTurnLog,
    ModelResponded,
    Outcome,
    ToolFinished,
    ToolStarted,
    TurnEvent,
    TurnFinished,
    TurnPaused,
    TurnStarted,
    from_json,
    to_json,
)
from yada.agent.harness import Agent, AgentLimits, ModelCalling
from yada.agent.refs import Cursor, RefChanges, References, RefKind
from yada.agent.toolbox import ToolResult
from yada.ids import BlockId, DocumentId, UnitId
from yada.llm import ChatResponse, LlmError, LlmModel, Message, Role, StopReason, ToolCall, ToolSpec, Usage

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
    citations: Sequence[str] = ("S1",),
    status: str = "answered",
) -> ChatResponse:
    """A structured final response."""
    data = {
        "status": status,
        "answer": answer,
        "findings": [{"statement": s, "citations": list(c)} for s, c in findings],
        "citations": list(citations),
    }
    return says(json.dumps(data))


def call(call_id: str, passage: str) -> ToolCall:
    return ToolCall(call_id, "lookup", {"passage": passage})


class ScriptedLlm:
    """Gives the scripted responses in order (raising any that is an exception); records what it is sent."""

    def __init__(self, *script: ChatResponse | BaseException, context_tokens: int = 32_768) -> None:
        self.script = list(script)
        self.sent: list[tuple[Message, ...]] = []
        self.tools: list[int] = []
        self.schemas: list[Mapping[str, Any] | None] = []
        self.context_tokens = context_tokens

    def model(self) -> LlmModel:
        return replace(MODEL, context_tokens=self.context_tokens)

    def chat(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] = (),
        max_output_tokens: int | None = None,
        response_schema: Mapping[str, Any] | None = None,
    ) -> ChatResponse:
        self.sent.append(tuple(messages))
        self.tools.append(len(tools))
        self.schemas.append(response_schema)
        if not self.script:
            raise AssertionError("the model was asked more than scripted")
        step = self.script.pop(0)
        if isinstance(step, BaseException):
            raise step
        return step


class FakeToolbox:
    """One tool, ``lookup(passage)``: shows passage ``passage`` (a key per passage name). Counts executions;
    ``fail_on`` names a passage whose lookup raises (an interruption), once."""

    def __init__(self, fail_on: str | None = None, text: str = "Some text.") -> None:
        self.executed: list[str] = []
        self.fail_on = fail_on
        self.text = text

    def specs(self) -> list[ToolSpec]:
        return [
            ToolSpec("lookup", "Look up a passage.", {"type": "object", "properties": {"passage": {"type": "string"}}})
        ]

    def documents(self, refs: References) -> str:
        document = refs.add(RefKind.DOCUMENT, DOC, "paper.pdf")
        refs.add(RefKind.SECTION, DOC, "Results", (BlockId("section-1"),))
        return f"[{document.key}] paper.pdf (pdf)"

    def run(self, call: ToolCall, refs: References) -> ToolResult:
        if call.name != "lookup":
            return ToolResult(f"error: there is no tool {call.name!r}", failed=True)
        name = str(call.arguments["passage"])
        ref = refs.add(RefKind.PASSAGE, DOC, name, (BlockId(f"block-{name}"),), pages=(3,))
        if self.fail_on == name:
            self.fail_on = None
            raise KeyboardInterrupt  # the process is stopped partway through the tool
        self.executed.append(call.id)
        return ToolResult(f"lookup {name}: [{ref.key}] {self.text}")


def run(agent: Agent, log: MemoryTurnLog, question: str | None = "What does the paper find?") -> Any:
    return agent.run(log, References(), question)


def restarted(log: MemoryTurnLog) -> MemoryTurnLog:
    """The log as a new process reads it back from storage: through its JSON form."""
    return MemoryTurnLog([from_json(json.loads(json.dumps(to_json(event)))) for event in log.events()])


def kinds(log: MemoryTurnLog) -> list[str]:
    return [type(e).__name__ for e in log.events()]


# --- the loop and the final answer ----------------------------------------------------------


def test_a_turn_investigates_with_tools_then_gives_a_structured_final_answer() -> None:
    llm = ScriptedLlm(
        says("", call("c1", "a"), call("c2", "b"), reasoning="Look both up."),
        says("Draft: X and Y."),
        answers("The paper finds X and Y.", [("X holds.", ["S1"]), ("Y holds.", ["[S1]", "【S2】"])], ["S1", "S2"]),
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
    assert result.citations_valid and (result.steps, result.tools_run, result.usage) == (3, 2, Usage(300, 30))
    assert kinds(log) == [
        "TurnStarted",
        "ModelResponded",
        "ToolStarted",  # each call recorded before it runs...
        "ToolFinished",  # ...and its result as soon as it completes
        "ToolStarted",
        "ToolFinished",
        "ModelResponded",  # the draft: a reply without tool calls ends the investigation
        "FinalRequested",
        "ModelResponded",  # the structured final answer
        "TurnFinished",
    ]
    assert llm.tools == [1, 1, 0] and llm.schemas == [None, None, final.SCHEMA]  # tools, then the schema alone
    investigating, finalising = llm.sent[1], llm.sent[2]
    assert [m.role for m in investigating] == [Role.SYSTEM, Role.USER, Role.ASSISTANT, Role.TOOL, Role.TOOL]
    assert investigating[2].reasoning == "Look both up."  # the model's reasoning goes back while it calls tools
    assert [m.role for m in finalising[-2:]] == [Role.ASSISTANT, Role.USER]
    assert (finalising[-2].content, finalising[-1].content) == ("Draft: X and Y.", final.INSTRUCTION)
    finished = log.events()[-1]
    assert isinstance(finished, TurnFinished) and finished.citations == ("S1", "S2")
    assert [type(n).__name__ for n in notices].count("ModelCalling") == 3


def test_tool_mistakes_are_reported_to_the_model_and_not_found_answers_may_cite_what_was_checked() -> None:
    llm = ScriptedLlm(
        says("", ToolCall("c1", "delete", {})),
        says("", call("c2", "a")),
        says("Not in the documents."),
        answers("The documents do not say.", [("Only X is discussed.", ["S1"])], ["S1"], "not_found"),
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
    llm = ScriptedLlm(says("Nothing relevant."), answers("Nothing on this.", [], [], "not_found"))

    result = run(Agent(llm, FakeToolbox()), MemoryTurnLog())

    assert (result.outcome, result.findings, result.citations, result.citations_valid) == (
        Outcome.NOT_FOUND,
        (),
        (),
        True,
    )


# --- validation: sent back once, then kept with its problems --------------------------------


def test_a_final_answer_that_does_not_validate_is_sent_back_once_with_its_problems() -> None:
    llm = ScriptedLlm(
        says("", call("c1", "a")),
        says("Draft."),
        answers(findings=[("X holds.", ["S1", "S9"])], citations=["S1"]),
        answers(),
    )
    log = MemoryTurnLog()

    result = run(Agent(llm, FakeToolbox()), log)

    corrected = next(e for e in log.events() if isinstance(e, Corrected))
    assert "S9 was never shown" in corrected.message
    assert 'finding 1 cites S9, which "citations" does not list' in corrected.message
    assert llm.sent[3][-1] == Message.user(corrected.message) and llm.schemas[3] == final.SCHEMA
    assert result.outcome is Outcome.ANSWERED and result.citations_valid


def test_a_final_answer_still_invalid_after_correction_is_kept_with_its_problems_not_repaired() -> None:
    bad = answers("X [S7].", findings=[("X holds.", ["H1"])], citations=[])
    llm = ScriptedLlm(says("", call("c1", "a")), says("Draft."), bad, bad)
    log = MemoryTurnLog()

    result = run(Agent(llm, FakeToolbox()), log)

    finished = log.events()[-1]
    assert isinstance(finished, TurnFinished)
    assert finished.findings == (Finding("X holds.", ("H1",)),) and finished.citations == ()  # as given
    assert finished.problems == (
        "H1 is a section key, not a passage",
        'finding 1 cites H1, which "citations" does not list',
        "the answer's text cites S7, never shown in this conversation",
    )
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
            '{"status": "maybe", "answer": "", "findings": {}, "citations": "S1"}',
            False,
            (
                '"status" must be "answered" or "not_found"',
                '"answer" must be non-empty text',
                '"citations" must be a list of passage keys',
                '"findings" must be a list',
            ),
        ),
        (
            '{"status": "answered", "answer": "X", "findings": [], "citations": []}',
            False,
            ("an answered question needs at least one finding",),
        ),
        (
            '{"status": "answered", "answer": "X", "findings": [{"statement": " ", "citations": []}], "citations": []}',
            False,
            (
                "finding 1 has no statement",
                "finding 1 cites no passage",
            ),
        ),
        (
            '{"status": "answered", "answer": "X", "findings": [{"statement": "Y", "citations": ["D1"]}], '
            '"citations": ["D1"]}',
            False,
            ("D1 is a document key, not a passage",),
        ),
    ],
    ids=["not-json", "cut-off", "shapes", "no-findings", "empty-finding", "document-key"],
)
def test_final_answers_are_validated_against_the_sessions_keys(
    content: str, cut_off: bool, problems: tuple[str, ...]
) -> None:
    refs = References()
    refs.add(RefKind.DOCUMENT, DOC, "paper.pdf")
    refs.add(RefKind.PASSAGE, DOC, "a", (BlockId("b1"),))

    assert final.validate(content, cut_off, refs).problems == problems


# --- resuming at the tool-call level ----------------------------------------------------


def test_an_interruption_partway_through_a_responses_tool_calls_resumes_at_the_unfinished_call() -> None:
    finish = (says("Draft."), answers("X, Y, Z.", [("X, Y and Z hold.", ["S1", "S2", "S3"])], ["S1", "S2", "S3"]))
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
    assert [e.call.id for e in resumed_log.events() if isinstance(e, ToolStarted)] == ["c1", "c2", "c3"]
    assert result.outcome is Outcome.ANSWERED and [r.key for r in result.citations] == ["S1", "S2", "S3"]
    assert [r.block_ids for r in result.citations] == [("block-a",), ("block-b",), ("block-c",)]  # as uninterrupted
    assert (result.steps, result.tools_run) == (2, 2)


def test_an_interrupted_model_call_is_made_again_and_recorded_results_are_reused() -> None:
    log = MemoryTurnLog()
    with pytest.raises(LlmError):
        run(Agent(ScriptedLlm(says("", call("c1", "a")), LlmError("Ollama went away")), FakeToolbox()), log)

    toolbox, llm = FakeToolbox(), ScriptedLlm(says("Draft."), answers())
    result = run(Agent(llm, toolbox), restarted(log), question=None)

    assert toolbox.executed == [] and result.outcome is Outcome.ANSWERED
    assert [m.role for m in llm.sent[0]][-2:] == [Role.ASSISTANT, Role.TOOL]  # the recorded round, as before


def test_an_interruption_while_finalising_resumes_with_the_final_call() -> None:
    log = MemoryTurnLog()
    with pytest.raises(LlmError):
        run(Agent(ScriptedLlm(says("", call("c1", "a")), says("Draft."), LlmError("gone")), FakeToolbox()), log)
    assert kinds(log)[-1] == "FinalRequested"

    llm = ScriptedLlm(answers())
    result = run(Agent(llm, FakeToolbox()), restarted(log), question=None)

    assert result.outcome is Outcome.ANSWERED and llm.schemas == [final.SCHEMA] and llm.tools == [0]
    assert kinds(log).count("FinalRequested") == 1


def test_a_final_answer_recorded_but_not_yet_validated_is_finished_without_asking_the_model_again() -> None:
    log = MemoryTurnLog()
    run(Agent(ScriptedLlm(says("", call("c1", "a")), says("Draft."), answers()), FakeToolbox()), log)
    unfinished = MemoryTurnLog([e for e in log.events() if not isinstance(e, TurnFinished)])

    result = run(Agent(ScriptedLlm(), FakeToolbox()), restarted(unfinished), question=None)  # no model calls left

    assert (result.outcome, result.answer, result.steps) == (Outcome.ANSWERED, "The paper finds X.", 0)


def test_a_draft_recorded_before_the_final_request_goes_on_to_finalise() -> None:
    log = MemoryTurnLog()
    run(Agent(ScriptedLlm(says("Draft."), answers(findings=[], citations=[], status="not_found")), FakeToolbox()), log)
    draft_only = MemoryTurnLog([e for e in log.events() if not isinstance(e, FinalRequested | TurnFinished)][:2])

    llm = ScriptedLlm(answers(findings=[], citations=[], status="not_found"))
    result = run(Agent(llm, FakeToolbox()), restarted(draft_only), question=None)

    assert result.outcome is Outcome.NOT_FOUND and llm.schemas == [final.SCHEMA]


def test_a_finished_turn_is_not_run_again() -> None:
    log = MemoryTurnLog()
    run(Agent(ScriptedLlm(says("Draft."), answers(findings=[], citations=[], status="not_found")), FakeToolbox()), log)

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
    resumed = run(
        Agent(ScriptedLlm(says("Draft."), answers()), toolbox, AgentLimits(max_steps=2)), restarted(log), None
    )
    assert resumed.outcome is Outcome.ANSWERED and toolbox.executed == []


def test_the_step_limit_can_pause_before_the_final_call_which_a_resumed_run_makes() -> None:
    log = MemoryTurnLog()
    result = run(Agent(ScriptedLlm(says("Draft.")), FakeToolbox(), AgentLimits(max_steps=1)), log)

    assert result.outcome is Outcome.STEP_LIMIT and kinds(log)[-2:] == ["FinalRequested", "TurnPaused"]
    llm = ScriptedLlm(answers(findings=[], citations=[], status="not_found"))
    assert run(Agent(llm, FakeToolbox()), restarted(log), None).outcome is Outcome.NOT_FOUND
    assert llm.schemas == [final.SCHEMA]


def test_a_response_cut_off_at_the_output_limit_pauses_and_is_asked_again_on_resume() -> None:
    log = MemoryTurnLog()
    result = run(Agent(ScriptedLlm(says("The paper fi", stop=StopReason.LENGTH)), FakeToolbox()), log)
    assert result.outcome is Outcome.TRUNCATED and log.events()[-1] == TurnPaused(Outcome.TRUNCATED)

    llm = ScriptedLlm(says("Draft."), answers(findings=[], citations=[], status="not_found"))
    resumed = run(Agent(llm, FakeToolbox()), restarted(log), None)

    assert resumed.outcome is Outcome.NOT_FOUND
    assert all("The paper fi" not in m.content for m in llm.sent[0])  # the cut-off response is not sent back


def test_a_context_that_cannot_fit_pauses_the_turn() -> None:
    log = MemoryTurnLog()
    llm = ScriptedLlm(says("", call("c1", "a")), context_tokens=1400)
    toolbox = FakeToolbox(text="word " * 2000)  # its result alone is larger than the context

    result = run(Agent(llm, toolbox, AgentLimits(max_output_tokens=256, context_margin=64)), log)

    assert result.outcome is Outcome.CONTEXT_LIMIT and not result.finished
    assert kinds(log)[-2:] == ["ToolFinished", "TurnPaused"]


def test_the_final_call_is_built_within_the_context_budget() -> None:
    llm = ScriptedLlm(
        says("", call("c1", "a")), says("", call("c2", "b")), says("Draft."), answers(), context_tokens=3000
    )
    notices: list[Any] = []
    agent = Agent(
        llm, FakeToolbox(text="word " * 900), AgentLimits(max_output_tokens=256, context_margin=64), notices.append
    )

    result = run(agent, MemoryTurnLog())

    final_call = [n for n in notices if isinstance(n, ModelCalling)][-1]
    assert result.outcome is Outcome.ANSWERED
    assert final_call.elided >= 1 and final_call.context_tokens <= 3000 - 256 - 64  # earlier results left out
    assert "[result left out to save context" in llm.sent[-1][3].content


# --- the working context ------------------------------------------------------------------


def turn_events(*results: str) -> list[TurnEvent]:
    events: list[TurnEvent] = []
    for n, content in enumerate(results):
        message = says("", call(f"c{n}", "x"), reasoning=f"step {n}").message
        events.append(ModelResponded(message, StopReason.TOOL_CALLS, Usage(1, 1), MODEL))
        events.append(ToolStarted(call(f"c{n}", "x")))
        events.append(ToolFinished(f"c{n}", content, False, RefChanges()))
    return events


def test_the_context_compacts_older_tool_results_first_then_earlier_turns_never_the_latest_round() -> None:
    big = "read [H2] Results: [S4] " + "word " * 400
    events = turn_events(big, big, "latest [S9] " + "word " * 400)
    prior = [PriorTurn("Earlier?", "Earlier answer."), PriorTurn("Before?", "Before answer.")]

    roomy = build_context("system", prior, "Q?", events, [], budget=100_000)
    tight = build_context("system", prior, "Q?", events, [], budget=1000)

    assert (roomy.elided, roomy.left_out) == (0, 0)
    tools = [m for m in tight.messages if m.role is Role.TOOL]
    assert tools[0].content.startswith("[result left out to save context: read [H2] Results: [S4]")
    assert "keys shown: H2, S4" in tools[0].content
    assert tools[-1].content.startswith("latest [S9]")  # the model responds to it next: never left out
    assert tight.elided == 2 and tight.tokens <= 1000
    reasoning = [m.reasoning for m in tight.messages if m.role is Role.ASSISTANT and m.tool_calls]
    assert reasoning == [None, None, "step 2"]  # only the last model message keeps its reasoning


def test_earlier_turns_are_left_out_oldest_first_when_compaction_is_not_enough() -> None:
    prior = [PriorTurn(f"Q{n}?", "answer " * 200) for n in range(3)]

    context = build_context("system", prior, "Now?", [], [], budget=500)

    questions = [m.content for m in context.messages if m.role is Role.USER]
    assert questions == ["Q2?", "Now?"] and context.left_out == 2
    with pytest.raises(ContextFullError):
        build_context("system " * 1000, [], "Now?", [], [], budget=500)


# --- reference keys -----------------------------------------------------------------------


def test_a_key_always_names_the_same_thing_and_replays_exactly() -> None:
    refs = References()
    first = refs.add(RefKind.PASSAGE, DOC, "a", (BlockId("b1"),), UnitId("u1"))
    again = refs.add(RefKind.PASSAGE, DOC, "a, shown again", (BlockId("b1"),), UnitId("u1"))
    section = refs.add(RefKind.SECTION, DOC, "Results", (BlockId("s1"),))
    refs.set_cursor(section.key, 2, "cursor-2")
    changes = refs.take_changes()

    replayed = References()
    replayed.apply(changes)

    assert (first.key, again, section.key) == ("S1", first, "H1")
    assert replayed.get("S1") == first and replayed.cursor("H1", 2) == "cursor-2"
    assert replayed.add(RefKind.PASSAGE, DOC, "new", (BlockId("b2"),)).key == "S2"  # numbering continues
    with pytest.raises(ValueError, match="names something else"):
        replayed.apply(RefChanges((replace(first, document_id=DocumentId("other")),)))


def test_unrecorded_changes_can_be_discarded() -> None:
    refs = References()
    kept = refs.add(RefKind.PASSAGE, DOC, "a", (BlockId("b1"),))
    refs.set_cursor("H1", 2, "c1")
    refs.take_changes()
    refs.add(RefKind.PASSAGE, DOC, "b", (BlockId("b2"),))
    refs.set_cursor("H1", 2, "c2")

    refs.discard_changes()

    assert refs.get("S2") is None and refs.cursor("H1", 2) == "c1"
    assert refs.add(RefKind.PASSAGE, DOC, "c", (BlockId("b3"),)).key == "S2" and refs.get("S1") == kept


def test_keys_cited_in_text_are_the_shown_passages_and_the_unknown_keys() -> None:
    refs = References()
    refs.add(RefKind.PASSAGE, DOC, "a", (BlockId("b1"),))
    refs.add(RefKind.SECTION, DOC, "Results", (BlockId("s1"),))

    cited, unknown = refs.citations("X [S1]; Y [S1, S7]; Z [S2]; in section [H1] of [D4].")

    assert [r.key for r in cited] == ["S1"]  # H1 is shown, a reference but not evidence
    assert unknown == ("S7", "S2", "D4")  # never shown


# --- the log's JSON form ------------------------------------------------------------------


def test_every_event_reads_back_from_its_json_form() -> None:
    ref = References().add(
        RefKind.PASSAGE, DOC, "a", (BlockId("b1"), BlockId("b2")), UnitId("u1"), (2, 3), BlockId("s1")
    )
    message = says("", call("c1", "a"), reasoning="r").message
    events: list[TurnEvent] = [
        TurnStarted("Q?", "[D1] paper.pdf", RefChanges((ref,), (Cursor("H1", 2, "cur"),))),
        ModelResponded(message, StopReason.TOOL_CALLS, Usage(5, None, 1), MODEL),
        ToolStarted(call("c1", "a")),
        ToolFinished("c1", "content", True, RefChanges()),
        FinalRequested(final.INSTRUCTION),
        Corrected("Fix it."),
        TurnPaused(Outcome.STEP_LIMIT),
        TurnFinished(Outcome.ANSWERED, "A.", (Finding("X.", ("S1",)),), ("S1",), ("S9 was never shown",)),
    ]

    assert [from_json(json.loads(json.dumps(to_json(e)))) for e in events] == events
    with pytest.raises(ValueError, match="not a turn event"):
        from_json({"type": "mystery"})
