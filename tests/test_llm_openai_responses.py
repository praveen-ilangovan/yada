"""The OpenAI Responses API provider: the request (input items, the investigation state, tools, reasoning, what is
sent only when configured), responses (text, function calls, reasoning summaries, stops, usage), the encrypted
reasoning sent back within a process, and a whole investigation through it. Tested through a fake service; a live
service is checked by ``eval/llm_smoke.py``."""

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest
from test_agent import FakeToolbox, answers, steps

from yada.agent.events import MemoryTurnLog, Outcome
from yada.agent.harness import Agent
from yada.agent.refs import References
from yada.llm import (
    LlmError,
    LlmGenerationError,
    Message,
    Role,
    StopReason,
    ToolCall,
    ToolSpec,
    Usage,
    create_llm,
    llm_for_profile,
)
from yada.model_profile import load_model_profile
from yada.providers.llm.openai_compatible import ApiRequestError
from yada.providers.llm.openai_responses import OpenAiResponsesLlm
from yada.settings import LlmReasoningEffort, Settings

URL = "https://api.openai.com/v1"
MODEL = "gpt-6.2-sol"
COUNT = ToolSpec(
    "count_letters",
    "Count a letter in a word.",
    {"type": "object", "properties": {"word": {"type": "string"}, "letter": {"type": "string"}}},
)


class FakeService:
    """Answers ``/models`` and ``/responses`` with queued replies, and records the requests."""

    def __init__(self, models: Sequence[Mapping[str, Any]] = ({"id": MODEL, "owned_by": "system"},)) -> None:
        self.models = models
        self.replies: list[Any] = []
        self.requests: list[tuple[str, str, Any]] = []

    def __call__(self, method: str, path: str, body: Mapping[str, Any] | None) -> Any:
        self.requests.append((method, path, json.loads(json.dumps(body)) if body is not None else None))
        if path == "/models":
            return {"object": "list", "data": list(self.models)}
        if path == "/responses":
            reply = self.replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return reply
        raise AssertionError(f"unexpected request {method} {path}")

    def sent(self) -> list[Any]:
        return [body for _, path, body in self.requests if path == "/responses"]


def reasoning(summary: str | None = "Count first.", item_id: str = "rs_1") -> dict[str, Any]:
    parts = [{"type": "summary_text", "text": summary}] if summary else []
    return {"type": "reasoning", "id": item_id, "summary": parts, "encrypted_content": f"enc-{item_id}"}


def text(content: str, item_id: str = "msg_1") -> dict[str, Any]:
    return {
        "type": "message",
        "id": item_id,
        "status": "completed",
        "role": "assistant",
        "content": [{"type": "output_text", "text": content, "annotations": []}],
    }


def function_call(call_id: str, name: str, arguments: str) -> dict[str, Any]:
    return {
        "type": "function_call",
        "id": f"fc_{call_id}",
        "status": "completed",
        "call_id": call_id,
        "name": name,
        "arguments": arguments,
    }


def response(*output: dict[str, Any], status: str = "completed", **extra: Any) -> dict[str, Any]:
    return {
        "id": "resp_1",
        "object": "response",
        "model": f"{MODEL}-2026-11-02",
        "status": status,
        "output": list(output),
        "usage": {
            "input_tokens": 120,
            "input_tokens_details": {"cached_tokens": 64},
            "output_tokens": 80,
            "output_tokens_details": {"reasoning_tokens": 50},
        },
        **extra,
    }


def llm(fake: FakeService, **options: Any) -> OpenAiResponsesLlm:
    return OpenAiResponsesLlm(options.pop("model", MODEL), url=URL, transport=fake, sleep=lambda _: None, **options)


# --- configuration ------------------------------------------------------------------------------


def test_a_shipped_profile_selects_the_provider_within_its_bounds_and_a_seed_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("YADA_LLM_PROFILE", "gpt-6.2-sol")
    monkeypatch.setenv("YADA_LLM_API_KEY", "sk-secret-123")

    created = create_llm(Settings(_env_file=None))

    assert isinstance(created, OpenAiResponsesLlm)
    assert (created._name, created._context_tokens, created._max_output_tokens, created._reasoning_effort) == (
        "gpt-6.2-sol",
        45_056,
        16_384,
        LlmReasoningEffort.HIGH,
    )
    (tmp_path / "seeded.toml").write_text(
        'provider = "openai_responses"\nname = "m"\ncontext_window = 8192\nmax_output_tokens = 1024\nseed = 7\n'
    )
    with pytest.raises(ValueError, match="takes no seed"):
        llm_for_profile(load_model_profile("seeded", tmp_path))


# --- the request --------------------------------------------------------------------------------


def test_a_conversation_is_sent_whole_as_input_items_and_nothing_is_stored_by_the_service() -> None:
    fake = FakeService()
    fake.replies = [response(text("Three."))]
    lookup = ToolCall("call_1", "count_letters", {"word": "strawberry", "letter": "r"})
    conversation = [
        Message.system("You are YADA."),
        Message.user("How many r's?"),
        Message(Role.ASSISTANT, "Let me count.", (lookup,)),
        Message.tool_result(lookup, "3"),
        Message.state("Retrieval coverage: ..."),
    ]

    llm(fake, max_output_tokens=1024).chat(conversation, [COUNT])

    request = fake.sent()[0]
    assert request["input"] == [
        {"role": "system", "content": "You are YADA."},
        {"role": "user", "content": "How many r's?"},
        {"role": "assistant", "content": "Let me count."},
        {
            "type": "function_call",
            "call_id": "call_1",
            "name": "count_letters",
            "arguments": '{"word": "strawberry", "letter": "r"}',
        },
        {"type": "function_call_output", "call_id": "call_1", "output": "3"},
        {"role": "user", "content": "Retrieval coverage: ..."},  # the state answers no call
    ]
    assert request["tools"] == [
        {
            "type": "function",
            "name": COUNT.name,
            "description": COUNT.description,
            "parameters": COUNT.parameters,
            "strict": False,
        }
    ]
    assert (request["model"], request["max_output_tokens"], request["store"]) == (MODEL, 1024, False)
    assert "previous_response_id" not in request


def test_only_what_is_configured_is_sent_and_it_is_recorded_with_the_model() -> None:
    fake = FakeService()
    fake.replies = [response(text("ok")), response(reasoning(), text("ok"))]
    schema = {"type": "object", "properties": {"status": {"type": "string"}}}

    llm(fake).chat([Message.user("hi")], response_schema=schema)
    configured = llm(fake, temperature=0.0, reasoning_effort=LlmReasoningEffort.HIGH).chat([Message.user("hi")])

    plain, reasoned = fake.sent()
    assert not {"temperature", "reasoning", "include", "tools", "seed"} & plain.keys()
    assert plain["text"] == {"format": {"type": "json_schema", "name": "response", "schema": schema, "strict": False}}
    assert reasoned["temperature"] == 0.0
    assert reasoned["reasoning"] == {"effort": "high", "summary": "auto"}
    assert reasoned["include"] == ["reasoning.encrypted_content"]
    assert {"temperature": "0.0", "reasoning_effort": "high"}.items() <= configured.model.properties.items()


# --- the response -------------------------------------------------------------------------------


def test_reasoning_and_function_calls_come_back_with_the_summary_usage_and_the_snapshot_that_answered() -> None:
    fake = FakeService()
    fake.replies = [
        response(
            reasoning("Count the letters."),
            function_call("call_a", "count_letters", '{"word": "strawberry", "letter": "r"}'),
            function_call("call_b", "count_letters", ""),
        )
    ]

    answer = llm(fake).chat([Message.user("q")], [COUNT])

    assert answer.stop is StopReason.TOOL_CALLS
    assert answer.message.tool_calls == (
        ToolCall("call_a", "count_letters", {"word": "strawberry", "letter": "r"}),
        ToolCall("call_b", "count_letters", {}),
    )
    assert (answer.message.content, answer.message.reasoning) == ("", "Count the letters.")
    assert answer.usage == Usage(120, 80, 64)
    assert (answer.model.provider, answer.model.name, answer.model.revision) == (
        "openai_responses",
        MODEL,
        f"{MODEL}-2026-11-02",
    )
    assert answer.model.properties["reasoning_tokens"] == "50"


@pytest.mark.parametrize(
    ("reply", "stop", "content"),
    [
        (response(text("Done.")), StopReason.END, "Done."),
        (
            response(text("cut"), status="incomplete", incomplete_details={"reason": "max_output_tokens"}),
            StopReason.LENGTH,
            "cut",
        ),
        (
            response({"type": "message", "role": "assistant", "content": [{"type": "refusal", "refusal": "I can't."}]}),
            StopReason.END,
            "I can't.",
        ),
    ],
    ids=["end", "length", "refusal"],
)
def test_why_the_model_stopped(reply: dict[str, Any], stop: StopReason, content: str) -> None:
    fake = FakeService()
    fake.replies = [reply]

    answer = llm(fake).chat([Message.user("q")])

    assert (answer.stop, answer.message.content, answer.message.reasoning) == (stop, content, None)


@pytest.mark.parametrize(
    ("reply", "message"),
    [
        (response(status="incomplete", incomplete_details={"reason": "content_filter"}), "content filter"),
        (response(status="failed", error={"code": "server_error", "message": "boom"}), "failed.*boom"),
        (response(status="in_progress"), "does not know how to read"),
        ({**response(), "output": None}, "has no output"),
        (response(function_call("c", "count_letters", "{not json")), "not JSON"),
        (response(function_call("c", "count_letters", "[1]")), "not an object"),
    ],
    ids=["filtered", "failed", "unknown-status", "no-output", "bad-json", "not-object"],
)
def test_an_unusable_response_is_an_llm_error(reply: dict[str, Any], message: str) -> None:
    fake = FakeService()
    fake.replies = [reply]

    with pytest.raises(LlmError, match=message) as raised:
        llm(fake).chat([Message.user("q")], [COUNT])
    generation = message in ("failed.*boom", "not JSON", "not an object")  # a failed generation, or the output: retried
    assert isinstance(raised.value, LlmGenerationError) is generation


def test_service_errors_and_retries_are_the_chat_completions_providers() -> None:
    fake = FakeService()
    fake.replies = [ApiRequestError(503, "unavailable"), ApiRequestError(400, "bad request")]

    with pytest.raises(LlmError, match="error 400: bad request"):
        llm(fake, max_retries=2).chat([Message.user("q")])
    assert len(fake.sent()) == 2  # the 503 retried, the 400 not


# --- reasoning sent back ------------------------------------------------------------------------


def test_a_model_message_goes_back_as_the_model_sent_it_with_its_encrypted_reasoning() -> None:
    fake = FakeService()
    fake.replies = [
        response(reasoning(), function_call("call_1", "count_letters", '{"word": "strawberry"}')),
        response(text("Three.")),
    ]
    model = llm(fake, reasoning_effort=LlmReasoningEffort.LOW)
    question = Message.user("How many r's?")

    first = model.chat([question], [COUNT])
    model.chat([question, first.message, Message.tool_result(first.message.tool_calls[0], "3")], [COUNT])

    assert fake.sent()[1]["input"][1:] == [
        {"type": "reasoning", "id": "rs_1", "summary": [{"type": "summary_text", "text": "Count first."}],
         "encrypted_content": "enc-rs_1"},
        {"type": "function_call", "id": "fc_call_1", "call_id": "call_1", "name": "count_letters",
         "arguments": '{"word": "strawberry"}'},
        {"type": "function_call_output", "call_id": "call_1", "output": "3"},
    ]  # fmt: skip


def test_a_message_without_its_reasoning_or_from_another_process_is_sent_as_yada_recorded_it() -> None:
    fake = FakeService()
    fake.replies = [response(reasoning(summary=None), function_call("call_1", "count_letters", "{}"))] + [
        response(text("ok"))
    ] * 2
    model = llm(fake, reasoning_effort=LlmReasoningEffort.LOW)
    question = Message.user("q")
    first = model.chat([question], [COUNT])
    result = Message.tool_result(first.message.tool_calls[0], "3")
    recorded = [
        {"type": "function_call", "call_id": "call_1", "name": "count_letters", "arguments": "{}"},
        {"type": "function_call_output", "call_id": "call_1", "output": "3"},
    ]

    assert first.message.reasoning == ""  # reasoned without a summary: still the model's reasoning
    model.chat([question, Message(Role.ASSISTANT, "", first.message.tool_calls), result], [COUNT])  # dropped
    llm(fake).chat([question, first.message, result], [COUNT])  # a new process: nothing kept

    assert [request["input"][1:] for request in fake.sent()[1:]] == [recorded, recorded]


# --- a whole investigation ----------------------------------------------------------------------


def test_an_investigation_runs_through_the_responses_api_with_its_state_and_reasoning() -> None:
    fake = FakeService()
    submission = answers().message.tool_calls[0]
    fake.replies = [
        response(reasoning("Look it up.", "rs_1"), function_call("c1", "lookup", '{"passage": "a"}')),
        response(reasoning("Then b.", "rs_2"), function_call("c2", "lookup", '{"passage": "b"}')),
        response(reasoning("Submit.", "rs_3"), function_call("c3", submission.name, json.dumps(submission.arguments))),
    ]
    log = MemoryTurnLog()

    result = Agent(llm(fake, reasoning_effort=LlmReasoningEffort.MEDIUM), FakeToolbox(coverage=True)).run(
        log, References(), "What?"
    )

    assert result.outcome is Outcome.ANSWERED
    first, second, third = [request["input"] for request in fake.sent()]
    assert first[-2:] == [{"role": "user", "content": "What?"}, {"role": "user", "content": steps(0)}]
    assert [item.get("type") or item["role"] for item in second[-4:]] == [
        "reasoning",  # the model's own output, as it came
        "function_call",
        "function_call_output",
        "user",  # the investigation state, last
    ]
    assert (
        second[-4]["encrypted_content"] == "enc-rs_1"
        and second[-1]["content"] == f"{steps(1)}\n\n[coverage: 1 returned]"
    )
    reasoned = [item["encrypted_content"] for item in third if item.get("type") == "reasoning"]
    assert reasoned == ["enc-rs_1", "enc-rs_2"]  # every model message's reasoning goes back, not only the latest
