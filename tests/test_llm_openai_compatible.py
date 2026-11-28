"""The OpenAI-compatible LLM provider: configuration, model identity, the request (messages, tools, the investigation
state, reasoning, output limit), responses, errors and retries. Tested through a fake service; a live service is
checked by ``eval/llm_smoke.py``."""

import json
import threading
from collections.abc import Iterator, Mapping, Sequence
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, ClassVar

import pytest
from test_agent import FakeToolbox, answers, steps

from yada.agent.events import MemoryTurnLog, Outcome
from yada.agent.harness import Agent
from yada.agent.refs import References
from yada.llm import (
    LlmError,
    LlmGenerationError,
    LlmModelUnavailableError,
    Message,
    Role,
    StopReason,
    ToolCall,
    ToolSpec,
    Usage,
    create_llm,
)
from yada.model_profile import ModelProfileError, load_model_profile
from yada.providers.llm.ollama import OllamaLlm
from yada.providers.llm.openai_compatible import (
    ApiRequestError,
    ApiUnreachableError,
    OpenAiCompatibleLlm,
    http_transport,
)
from yada.settings import LlmOutputLimitParameter, LlmReasoningEffort, Settings

URL = "https://openrouter.ai/api/v1"
MODEL = "openai/gpt-oss-120b"
LISTED = {"id": MODEL, "context_length": 131072, "supported_parameters": ["tools", "reasoning", "max_tokens"]}
COUNT = ToolSpec(
    "count_letters",
    "Count a letter in a word.",
    {"type": "object", "properties": {"word": {"type": "string"}, "letter": {"type": "string"}}},
)


class FakeService:
    """Answers ``/models`` and ``/chat/completions`` with queued replies, and records the requests."""

    def __init__(self, models: Sequence[Mapping[str, Any]] | Exception = (LISTED,)) -> None:
        self.models = models
        self.replies: list[Any] = []
        self.requests: list[tuple[str, str, Any]] = []

    def __call__(self, method: str, path: str, body: Mapping[str, Any] | None) -> Any:
        self.requests.append((method, path, body))
        if path == "/models":
            if isinstance(self.models, Exception):
                raise self.models
            return {"object": "list", "data": list(self.models)}
        if path == "/chat/completions":
            reply = self.replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return reply
        raise AssertionError(f"unexpected request {method} {path}")

    def chats(self) -> list[Any]:
        return [body for _, path, body in self.requests if path == "/chat/completions"]


def completion(
    content: str | None = "", *, finish: str | None = "stop", model: str = MODEL, **message: Any
) -> dict[str, Any]:
    return {
        "id": "gen-1",
        "model": model,
        "choices": [
            {"index": 0, "finish_reason": finish, "message": {"role": "assistant", "content": content, **message}}
        ],
        "usage": {"prompt_tokens": 148, "completion_tokens": 52, "prompt_tokens_details": {"cached_tokens": 64}},
    }


def call(call_id: str, name: str, arguments: str) -> dict[str, Any]:
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": arguments}}


def llm(fake: FakeService, **options: Any) -> OpenAiCompatibleLlm:
    slept: list[float] = options.pop("slept", [])
    return OpenAiCompatibleLlm(
        options.pop("model", MODEL), url=options.pop("url", URL), transport=fake, sleep=slept.append, **options
    )


# --- configuration ------------------------------------------------------------------------


def profile(directory: Path, **fields: Any) -> Path:
    """A profile file in ``directory`` for the OpenAI-compatible provider, with ``fields`` added or replaced."""
    values = {
        "provider": "openai_compatible",
        "name": MODEL,
        "url": URL,
        "context_window": 131072,
        "max_output_tokens": 8192,
        **fields,
    }
    path = directory / "hosted.toml"
    path.write_text("".join(f"{k} = {json.dumps(v)}\n" for k, v in values.items()))
    return path


def test_the_provider_is_created_from_its_profile_with_the_key_from_the_environment_never_exposed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("YADA_LLM_PROFILE", str(profile(tmp_path)))
    monkeypatch.setenv("YADA_LLM_API_KEY", "sk-secret-123")
    settings = Settings(_env_file=None)

    created = create_llm(settings)

    assert isinstance(created, OpenAiCompatibleLlm)
    assert (created._name, created._url, created._context_tokens, created._max_output_tokens) == (
        MODEL,
        URL,
        131072,
        8192,
    )
    assert "sk-secret-123" not in repr(settings) and "sk-secret-123" not in str(settings.model_dump())


def test_a_key_left_configured_does_not_stop_a_local_profile_and_bad_provider_options_are_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("YADA_LLM_API_KEY", "sk-secret-123")
    assert isinstance(create_llm(Settings(_env_file=None)), OllamaLlm)  # the default profile

    for fields, message in [
        ({"reasoning_field": " "}, "reasoning_field must not be empty"),
        ({"reasoning_effort": "extreme"}, "reasoning_effort"),
    ]:
        with pytest.raises(ModelProfileError, match=message):
            load_model_profile(str(profile(tmp_path, **fields)), tmp_path)
    assert load_model_profile(str(profile(tmp_path, reasoning_effort="xhigh")), tmp_path).reasoning_effort is (
        LlmReasoningEffort.XHIGH
    )


@pytest.mark.parametrize(
    ("url", "parameter"),
    [
        ("https://api.openai.com/v1", "max_completion_tokens"),
        (URL, "max_tokens"),
        ("http://localhost:8000/v1", "max_tokens"),
    ],
)
def test_the_output_limit_goes_in_the_field_the_service_takes(url: str, parameter: str) -> None:
    fake = FakeService(models=[{"id": MODEL}])
    fake.replies = [completion("ok")]

    llm(fake, url=url, max_output_tokens=1024).chat([Message.user("hi")])

    request = fake.chats()[0]
    other = ({"max_tokens", "max_completion_tokens"} - {parameter}).pop()
    assert request[parameter] == 1024 and other not in request


def test_the_output_limit_field_can_be_configured() -> None:
    fake = FakeService()
    fake.replies = [completion("ok")]

    llm(fake, output_limit_parameter=LlmOutputLimitParameter.MAX_COMPLETION_TOKENS).chat([Message.user("hi")])

    assert fake.chats()[0]["max_completion_tokens"] == 4096 and "max_tokens" not in fake.chats()[0]


# --- the model --------------------------------------------------------------------------------


def test_the_model_is_identified_by_what_the_service_lists() -> None:
    model = llm(FakeService(), context_tokens=16_384).model()

    assert (model.provider, model.name, model.revision, model.context_tokens) == (
        "openai_compatible",
        MODEL,
        MODEL,  # no digest: until a response names the snapshot that answered
        16_384,
    )
    assert model.capabilities == {"completion", "tools", "thinking"}
    assert model.properties == {"url": URL, "native_context_tokens": "131072"}


@pytest.mark.parametrize(
    ("models", "options", "tools", "message"),
    [
        ([{"id": "other"}], {}, [], r"does not list model 'openai/gpt-oss-120b'.*does not download"),
        ([{**LISTED, "context_length": 8192}], {}, [], "at most 8192 tokens of context"),
        ([{**LISTED, "supported_parameters": ["max_tokens"]}], {}, [COUNT], "cannot call tools"),
    ],
    ids=["not-listed", "context", "no-tools"],
)
def test_a_model_that_cannot_be_used_is_reported_before_any_chat(
    models: list[dict[str, Any]], options: dict[str, Any], tools: list[ToolSpec], message: str
) -> None:
    fake = FakeService(models=models)

    with pytest.raises(LlmModelUnavailableError, match=message):
        llm(fake, **options).chat([Message.user("hi")], tools)
    assert fake.chats() == []


def test_a_service_that_lists_no_models_is_checked_by_the_chat_itself() -> None:
    fake = FakeService(models=ApiRequestError(404, "Not Found"))
    fake.replies = [completion("ok")]
    model = llm(fake)

    assert model.model().capabilities == {"completion", "tools"}
    assert model.chat([Message.user("hi")], [COUNT]).message.content == "ok"


def test_the_listing_is_checked_by_model_and_reused_by_each_chat() -> None:
    fake = FakeService()
    fake.replies = [completion("a"), completion("b")]
    model = llm(fake)

    model.model()
    model.chat([Message.user("1")])
    model.chat([Message.user("2")])

    assert [path for _, path, _ in fake.requests] == ["/models", "/chat/completions", "/chat/completions"]


def test_each_response_records_the_model_that_answered_and_a_pinned_revision_is_enforced() -> None:
    fake = FakeService(models=[{"id": "gpt-4.1"}])
    fake.replies = [
        {**completion("ok", model="gpt-4.1-2025-04-14"), "system_fingerprint": "fp_1", "provider": "OpenAI"},
        completion("ok", model="gpt-4.1-2025-06-01"),
    ]
    model = llm(fake, model="gpt-4.1", revision="gpt-4.1-2025-04-14")

    first = model.chat([Message.user("hi")])
    assert (first.model.name, first.model.revision) == ("gpt-4.1", "gpt-4.1-2025-04-14")
    assert first.model.properties == {"url": URL, "system_fingerprint": "fp_1", "served_by": "OpenAI"}
    with pytest.raises(
        LlmModelUnavailableError, match=r"answered with 'gpt-4\.1-2025-06-01', not the revision its profile pins"
    ):
        model.chat([Message.user("hi")])


# --- the request -------------------------------------------------------------------------------


def test_a_conversation_keeps_its_roles_tool_calls_results_and_the_investigation_state() -> None:
    fake = FakeService()
    fake.replies = [completion("Three.")]
    lookup = ToolCall("call_1", "count_letters", {"word": "strawberry", "letter": "r"})
    conversation = [
        Message.system("You are YADA."),
        Message.system("Earlier in this conversation: ..."),  # the summary of earlier turns
        Message.user("How many r's?"),
        Message(Role.ASSISTANT, "", (lookup,), reasoning="Count them."),
        Message.tool_result(lookup, "3"),
        Message.state("Retrieval coverage: ..."),
    ]

    response = llm(fake, temperature=0.2, seed=7).chat(conversation, [COUNT])

    request = fake.chats()[0]
    assert request["messages"] == [
        {"role": "system", "content": "You are YADA."},
        {"role": "system", "content": "Earlier in this conversation: ..."},
        {"role": "user", "content": "How many r's?"},
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "count_letters", "arguments": '{"word": "strawberry", "letter": "r"}'},
                }
            ],
        },  # reasoning is not sent back unless configured
        {"role": "tool", "tool_call_id": "call_1", "content": "3"},
        {"role": "user", "content": "Retrieval coverage: ..."},  # the state answers no call: not a tool message
    ]
    assert request["tools"] == [
        {
            "type": "function",
            "function": {"name": COUNT.name, "description": COUNT.description, "parameters": COUNT.parameters},
        }
    ]
    assert (request["model"], request["temperature"], request["seed"]) == (MODEL, 0.2, 7)
    assert (response.stop, response.usage) == (StopReason.END, Usage(148, 52, 64))


def test_an_investigation_sends_its_state_last_as_a_user_message_after_the_tool_results_it_follows() -> None:
    fake = FakeService()
    submission = answers().message.tool_calls[0]
    fake.replies = [
        completion(None, finish="tool_calls", tool_calls=[call("c1", "lookup", '{"passage": "a"}')]),
        completion(None, finish="tool_calls", tool_calls=[call("c2", "lookup", '{"passage": "b"}')]),
        completion(
            None, finish="tool_calls", tool_calls=[call("c3", submission.name, json.dumps(submission.arguments))]
        ),
    ]

    result = Agent(llm(fake), FakeToolbox(coverage=True)).run(MemoryTurnLog(), References(), "What?")

    assert result.outcome is Outcome.ANSWERED
    first, second, third = [request["messages"] for request in fake.chats()]
    assert first[-2:] == [{"role": "user", "content": "What?"}, {"role": "user", "content": steps(0)}]  # steps only
    assert second[-2:] == [
        {"role": "tool", "tool_call_id": "c1", "content": second[-2]["content"]},
        {"role": "user", "content": f"{steps(1)}\n\n[coverage: 1 returned]"},
    ]
    assert third[-1] == {"role": "user", "content": f"{steps(2)}\n\n[coverage: 2 returned]"}  # the latest only
    assert [m.get("tool_call_id") for m in third if m["role"] == "tool"] == ["c1", "c2"]
    assert not any("coverage" in (m.get("content") or "") for m in third[:-1])


def test_reasoning_is_sent_back_in_the_configured_field() -> None:
    fake = FakeService()
    fake.replies = [completion("ok")]
    turn = Message(Role.ASSISTANT, "Thinking done.", reasoning="Because.")

    llm(fake, reasoning_field="reasoning").chat([Message.user("q"), turn, Message.user("and?")])

    assert fake.chats()[0]["messages"][1] == {"role": "assistant", "content": "Thinking done.", "reasoning": "Because."}


def test_the_models_own_sampling_defaults_are_kept_and_a_response_schema_is_a_json_schema_format() -> None:
    fake = FakeService()
    fake.replies = [completion('{"status": "answered"}')]
    schema = {"type": "object", "properties": {"status": {"type": "string"}}}

    llm(fake).chat([Message.user("Answer as JSON.")], response_schema=schema)

    request = fake.chats()[0]
    assert not {"temperature", "seed", "reasoning_effort", "tools"} & request.keys()
    assert request["response_format"] == {"type": "json_schema", "json_schema": {"name": "response", "schema": schema}}


def test_configured_sampling_and_reasoning_effort_are_sent_and_recorded_with_the_model() -> None:
    fake = FakeService()
    fake.replies = [completion("ok")]
    model = llm(fake, temperature=0.0, seed=7, reasoning_effort=LlmReasoningEffort.NONE)

    response = model.chat([Message.user("hi")])

    request = fake.chats()[0]
    assert (request["temperature"], request["seed"], request["reasoning_effort"]) == (0.0, 7, "none")
    configured = {"temperature": "0.0", "seed": "7", "reasoning_effort": "none"}
    assert configured.items() <= response.model.properties.items()
    assert configured.items() <= model.model().properties.items()
    assert not configured.keys() & llm(FakeService()).model().properties.keys()  # unset: the model's defaults


def test_a_malformed_conversation_or_output_limit_is_refused_before_any_request() -> None:
    fake = FakeService()
    orphan = Message.tool_result(ToolCall("call_9", "count_letters", {}), "3")

    with pytest.raises(ValueError, match="answers call 'call_9'"):
        llm(fake).chat([Message.user("q"), orphan])
    with pytest.raises(ValueError, match="max_output_tokens must be from 1 to 4096"):
        llm(fake).chat([Message.user("q")], max_output_tokens=5000)
    assert fake.chats() == []


# --- the response ------------------------------------------------------------------------------


def test_tool_calls_come_back_with_their_arguments_reasoning_and_ids() -> None:
    fake = FakeService()
    fake.replies = [
        completion(
            None,
            finish="tool_calls",
            reasoning_content="Count, then look up.",
            tool_calls=[
                call("call_a", "count_letters", '{"word": "strawberry", "letter": "r"}'),
                {"type": "function", "function": {"name": "count_letters", "arguments": ""}},  # no ID, no arguments
            ],
        )
    ]

    response = llm(fake).chat([Message.user("q")], [COUNT])

    first, second = response.message.tool_calls
    assert response.stop is StopReason.TOOL_CALLS
    assert first == ToolCall("call_a", "count_letters", {"word": "strawberry", "letter": "r"})
    assert second.id.startswith("call_") and second.arguments == {}
    assert (response.message.content, response.message.reasoning) == ("", "Count, then look up.")


@pytest.mark.parametrize(
    ("reply", "stop"),
    [
        (completion("cut", finish="length"), StopReason.LENGTH),
        (completion(None, finish="stop", tool_calls=[call("c", "count_letters", "{}")]), StopReason.TOOL_CALLS),
        (completion(None, finish=None, tool_calls=[call("c", "count_letters", "{}")]), StopReason.TOOL_CALLS),
        (completion("done", reasoning="r"), StopReason.END),
    ],
    ids=["length", "stop-with-calls", "no-reason-with-calls", "end"],
)
def test_why_the_model_stopped(reply: dict[str, Any], stop: StopReason) -> None:
    fake = FakeService()
    fake.replies = [reply]

    assert llm(fake).chat([Message.user("q")], [COUNT]).stop is stop


@pytest.mark.parametrize(
    ("reply", "message"),
    [
        (completion("x", finish="content_filter"), "content filter"),
        (completion("x", finish="error"), "reason YADA does not know: 'error'"),
        ({"error": {"message": "upstream overloaded", "code": 502}}, "upstream overloaded"),
        ({"choices": []}, "no assistant message"),
        (completion(None, tool_calls=[call("c", "count_letters", "{not json")]), "arguments that are not JSON"),
        (completion(None, tool_calls=[call("c", "count_letters", "[1]")]), "arguments that are not an object"),
        (completion(None, finish="tool_calls"), "stopped for tool calls but sent none"),
    ],
    ids=["filtered", "unknown-reason", "error-in-200", "no-choice", "bad-json", "not-object", "no-calls"],
)
def test_an_unusable_response_is_an_llm_error(reply: dict[str, Any], message: str) -> None:
    fake = FakeService()
    fake.replies = [reply]

    with pytest.raises(LlmError, match=message) as raised:
        llm(fake).chat([Message.user("q")], [COUNT])
    generation = message in (
        "arguments that are not JSON",
        "arguments that are not an object",
        "stopped for tool calls but sent none",
    )  # the model's own output: may be retried
    assert isinstance(raised.value, LlmGenerationError) is generation


# --- errors and retries ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("error", "kind", "message"),
    [
        (ApiRequestError(401, "Invalid API key"), LlmModelUnavailableError, "check llm_api_key"),
        (ApiRequestError(404, "model not found"), LlmModelUnavailableError, "does not download models"),
        (ApiRequestError(400, "bad request"), LlmError, "error 400: bad request"),
    ],
    ids=["auth", "missing", "bad-request"],
)
def test_service_errors_say_what_to_do(error: Exception, kind: type[Exception], message: str) -> None:
    fake = FakeService()
    fake.replies = [error]

    with pytest.raises(kind, match=message):
        llm(fake).chat([Message.user("q")])
    assert len(fake.chats()) == 1  # not retried


def test_rate_limits_and_transient_failures_are_retried_as_the_service_asks() -> None:
    fake = FakeService()
    fake.replies = [ApiRequestError(429, "slow down", retry_after=3), ApiUnreachableError("reset"), completion("ok")]
    slept: list[float] = []

    response = llm(fake, slept=slept).chat([Message.user("q")])

    assert response.message.content == "ok" and slept == [3, 2.0]  # Retry-After, then 1, 2, 4... by attempt


def test_retries_are_bounded() -> None:
    fake = FakeService()
    fake.replies = [ApiRequestError(503, "unavailable")] * 3
    slept: list[float] = []

    with pytest.raises(LlmError, match="error 503"):
        llm(fake, slept=slept, max_retries=2).chat([Message.user("q")])
    assert len(fake.chats()) == 3 and slept == [1.0, 2.0]


# --- over HTTP ---------------------------------------------------------------------------------


class Service(BaseHTTPRequestHandler):
    seen: ClassVar[list[tuple[str, str | None, Any]]] = []

    def do_GET(self) -> None:
        self.seen.append((self.path, self.headers.get("Authorization"), None))
        self._send(200, {"data": [{"id": "local-model"}]})

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.seen.append((self.path, self.headers.get("Authorization"), body))
        if body["messages"][0]["content"] == "fail":
            self._send(429, {"error": {"message": "rate limited", "type": "requests"}}, {"Retry-After": "0"})
        else:
            self._send(200, completion("hello", model="local-model"))

    def _send(self, status: int, body: Any, headers: Mapping[str, str] | None = None) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        for name, value in {"Content-Type": "application/json", **(headers or {})}.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args: Any) -> None:
        pass


@pytest.fixture
def service() -> Iterator[str]:
    Service.seen = []
    server = HTTPServer(("127.0.0.1", 0), Service)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    server.shutdown()


def test_requests_are_authorised_with_the_key_and_error_messages_are_the_services(service: str) -> None:
    model = OpenAiCompatibleLlm("local-model", url=service, api_key="sk-local", max_retries=0)

    assert model.chat([Message.user("hi")]).message.content == "hello"
    with pytest.raises(LlmError, match="error 429: rate limited") as raised:
        model.chat([Message.user("fail")])

    assert [(path, auth) for path, auth, _ in Service.seen] == [
        ("/v1/models", "Bearer sk-local"),
        ("/v1/chat/completions", "Bearer sk-local"),
        ("/v1/chat/completions", "Bearer sk-local"),
    ]
    assert "sk-local" not in str(raised.value)


def test_a_server_that_is_not_there_is_unreachable() -> None:
    send = http_transport("http://127.0.0.1:9/v1", None, 2)

    with pytest.raises(ApiUnreachableError, match="not reachable"):
        send("GET", "/models", None)
