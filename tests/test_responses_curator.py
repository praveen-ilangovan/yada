"""The context curator on OpenAI's Responses API (``ResponsesCurator``, decision of 2026-12-18): the same prompts, tools
and rules as the Ollama curator, each model call recorded when asked."""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from yada.agent import create_curator, curator_for_profile
from yada.agent.curation import (
    CONDENSE_SYSTEM_PROMPT,
    SELECT_SYSTEM_PROMPT,
    OllamaCurator,
    ResponsesCurator,
    call_log,
)
from yada.agent.eventlog import event_log
from yada.agent.events import ModelResponded, ToolFinished, ToolStarted, TurnEvent
from yada.agent.refs import RefChanges
from yada.llm import ChatResponse, LlmError, LlmModel, Message, Role, StopReason, ToolCall, ToolSpec, Usage
from yada.model_profile import CuratorProfile
from yada.settings import Settings

MODEL = LlmModel("openai_responses", "gpt-y", "gpt-y-2026", 8192, frozenset({"tools"}), {"reasoning_tokens": "7"})


def turn(*results: str) -> list[TurnEvent]:
    events: list[TurnEvent] = []
    for n, content in enumerate(results):
        call = ToolCall(f"c{n}", "x", {})
        events.append(ModelResponded(Message(Role.ASSISTANT, "", (call,)), StopReason.TOOL_CALLS, Usage(1, 1), MODEL))
        events.append(ToolStarted(call))
        events.append(ToolFinished(f"c{n}", content, False, RefChanges()))
    return events


class Scripted:
    """An ``Llm`` answering with the given messages in turn, keeping each conversation it was sent."""

    def __init__(self, *replies: Message | Exception) -> None:
        self.replies = list(replies)
        self.sent: list[tuple[list[Message], list[str]]] = []

    def model(self) -> LlmModel:
        return MODEL

    def chat(self, messages: Sequence[Message], tools: Sequence[ToolSpec] = (), **_: Any) -> ChatResponse:
        self.sent.append((list(messages), [t.name for t in tools]))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        stop = StopReason.TOOL_CALLS if reply.tool_calls else StopReason.END
        return ChatResponse(reply, stop, Usage(100, 5, 40), MODEL)


def calls(*tool_calls: ToolCall) -> Message:
    return Message(Role.ASSISTANT, "", tool_calls, reasoning="")


def test_the_selection_runs_the_event_tools_then_submits_with_the_ollama_curators_prompt_and_tools() -> None:
    llm = Scripted(
        calls(ToolCall("a", "list_events", {})),
        calls(ToolCall("b", "submit_selection", {"events": ["E1", "E3"]})),
    )
    records: list[dict[str, Any]] = []

    selection = ResponsesCurator(llm, "gpt-y", records.append).select("Q?", event_log([turn("x")]), 8)  # type: ignore[arg-type]

    assert selection.references == ("E1", "E3") and selection.steps == 2
    assert selection.usage == Usage(200, 10, 80)
    first, offered = llm.sent[0]
    assert first[0] == Message(Role.SYSTEM, SELECT_SYSTEM_PROMPT) and "3 events, E1 to E3" in first[1].content
    assert offered == ["list_events", "read_event", "search_events", "submit_selection"]
    result = llm.sent[1][0][-1]
    assert result.role is Role.TOOL and result.tool_call_id == "a" and "E1" in result.content
    assert [(r["stage"], r["step"], r["task"], r["usage"]) for r in records] == [
        ("select", 1, "Q?", {"input": 100, "cached": 40, "output": 5, "reasoning": 7}),
        ("select", 2, "Q?", {"input": 100, "cached": 40, "output": 5, "reasoning": 7}),
    ]
    assert records[1]["tool_calls"] == [{"name": "submit_selection", "arguments": {"events": ["E1", "E3"]}}]
    assert records[0]["revision"] == "gpt-y-2026" and records[0]["seconds"] >= 0


def test_a_reply_without_a_tool_call_ends_the_selection_unsubmitted_as_the_ollama_curators_does() -> None:
    llm = Scripted(Message(Role.ASSISTANT, "Here are the events: E1."))

    selection = ResponsesCurator(llm, "gpt-y").select("Q?", event_log([turn("x")]), 8)  # type: ignore[arg-type]

    assert (selection.references, selection.steps, selection.failure) == (None, 1, "replied without calling a tool")


def test_the_condensation_is_one_call_without_tools_with_the_condense_prompt(tmp_path: Path) -> None:
    llm = Scripted(Message(Role.ASSISTANT, "short"))
    log = tmp_path / "calls.jsonl"

    condensed = ResponsesCurator(llm, "gpt-y", call_log(log)).condense("long content", 10, 40)  # type: ignore[arg-type]

    assert condensed.text == "short" and condensed.usage == Usage(100, 5, 40)
    sent, offered = llm.sent[0]
    assert offered == [] and sent[0] == Message(Role.SYSTEM, CONDENSE_SYSTEM_PROMPT)
    assert "Token budget: 10 tokens (about 40 characters)" in sent[1].content and "long content" in sent[1].content
    (entry,) = [json.loads(line) for line in log.read_text().splitlines()]
    assert (entry["stage"], entry["content"], entry["stop"]) == ("condense", "short", "end")


def test_a_failed_call_is_recorded_and_raised() -> None:
    records: list[dict[str, Any]] = []
    curator = ResponsesCurator(Scripted(LlmError("timed out")), "gpt-y", records.append)  # type: ignore[arg-type]

    try:
        curator.condense("c", 10, 40)
    except LlmError:
        pass
    else:
        raise AssertionError("the error was not raised")

    assert records[0]["error"] == "LlmError: timed out" and "usage" not in records[0]


def test_a_responses_curator_table_builds_a_responses_curator_and_an_ollama_one_is_unchanged(tmp_path: Path) -> None:
    hosted = CuratorProfile(
        provider="openai_responses", name="gpt-y", context_window=8192, max_output_tokens=2048, reasoning_effort="low"
    )
    local = CuratorProfile(name="m:7b", context_window=8192, max_output_tokens=2048)

    built = curator_for_profile(hosted, "k", tmp_path / "calls.jsonl")

    assert isinstance(built, ResponsesCurator) and (built.model, built.provider) == ("gpt-y", "openai_responses")
    assert built.record is not None
    assert isinstance(curator_for_profile(local), OllamaCurator)


def test_the_settings_configure_a_responses_curator_without_ollama_sampling() -> None:
    settings = Settings(
        _env_file=None,
        curator_provider="openai_responses",
        curator_model="gpt-y",
        curator_context_window=32_768,
        curator_max_output_tokens=16_384,
        curator_reasoning_effort="low",
        curator_timeout=180,
    )

    curator = create_curator(settings)

    assert isinstance(curator, ResponsesCurator) and curator.model == "gpt-y" and curator.record is None
