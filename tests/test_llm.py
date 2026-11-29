"""The LLM contract and its Ollama provider: model identity, the chat request, tool-call round trips,
responses, and errors. The provider is tested through a fake transport; the live model is checked by
``eval/llm_smoke.py``."""

import socket
import threading
import time
from collections.abc import Iterator, Mapping, Sequence
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest

from yada.llm import (
    LlmError,
    LlmGenerationError,
    LlmModel,
    LlmModelUnavailableError,
    Message,
    Role,
    StopReason,
    ToolCall,
    ToolSpec,
    Usage,
    create_llm,
)
from yada.providers.llm.ollama import OllamaLlm
from yada.providers.ollama import OllamaRequestError
from yada.settings import Settings

DIGEST = "17052f91a42e97930aa6e28a6c6c06a983e6a58dbb00434885a0cf5313e376e7"
GPT_OSS = {
    "name": "gpt-oss:20b",
    "digest": DIGEST,
    "details": {"format": "gguf", "family": "gptoss", "parameter_size": "20.9B", "quantization_level": "MXFP4"},
}
COUNT = ToolSpec(
    "count_letters",
    "Count a letter in a word.",
    {"type": "object", "properties": {"word": {"type": "string"}, "letter": {"type": "string"}}},
)


class FakeOllama:
    """Answers the API paths the provider uses with queued chat responses, and records the requests."""

    def __init__(self, models: Sequence[Mapping[str, Any]] = (GPT_OSS,), capabilities: Sequence[str] = ()) -> None:
        self.models = list(models)
        self.capabilities = list(capabilities or ("completion", "tools", "thinking"))
        self.info = {"gptoss.context_length": 131072}
        self.replies: list[Any] = []
        self.requests: list[tuple[str, str, Any]] = []

    def __call__(self, method: str, path: str, body: Mapping[str, Any] | None) -> Any:
        self.requests.append((method, path, body))
        if path == "/api/tags":
            return {"models": self.models}
        if path == "/api/show":
            return {"capabilities": self.capabilities, "model_info": self.info}
        if path == "/api/chat":
            reply = self.replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return reply
        raise AssertionError(f"unexpected request {method} {path}")

    def chats(self) -> list[Any]:
        return [body for _, path, body in self.requests if path == "/api/chat"]


def answer(content: str = "", *, reason: str = "stop", **message: Any) -> dict[str, Any]:
    return {
        "message": {"role": "assistant", "content": content, **message},
        "done": True,
        "done_reason": reason,
        "prompt_eval_count": 148,
        "prompt_eval_cached_count": 0,
        "eval_count": 152,
    }


def llm(fake: FakeOllama, **options: Any) -> OllamaLlm:
    return OllamaLlm(options.pop("model", "gpt-oss:20b"), transport=fake, **options)


# --- the model --------------------------------------------------------------------------


def test_the_model_is_identified_by_the_servers_digest_capabilities_and_details() -> None:
    model = llm(FakeOllama(), context_tokens=16_384).model()

    assert model == LlmModel(
        provider="ollama",
        name="gpt-oss:20b",
        revision=DIGEST,
        context_tokens=16_384,  # as it is run, not the model's maximum
        capabilities=frozenset({"completion", "tools", "thinking"}),
        properties={
            "family": "gptoss",
            "parameter_size": "20.9B",
            "quantization_level": "MXFP4",
            "format": "gguf",
            "native_context_tokens": "131072",
        },
        max_output_tokens=4096,  # its bound, as configured
    )


@pytest.mark.parametrize(
    ("fake", "options", "message"),
    [
        (FakeOllama(models=[]), {}, r"does not download models: run `ollama pull gpt-oss:20b`.*llm_profile"),
        (FakeOllama(), {"revision": "0123456789ab"}, "revision 17052f91a42e, not the configured 0123456789ab"),
        (FakeOllama(capabilities=["embedding"]), {}, "cannot chat"),
        (FakeOllama(), {"context_tokens": 262_144}, "at most 131072 tokens of context"),
    ],
    ids=["missing", "revision", "not-chat", "context"],
)
def test_a_model_that_cannot_be_used_is_reported_and_never_downloaded(
    fake: FakeOllama, options: dict[str, Any], message: str
) -> None:
    with pytest.raises(LlmModelUnavailableError, match=message):
        llm(fake, **options).chat([Message.user("hi")])
    assert "/api/pull" not in [path for _, path, _ in fake.requests]


# --- chatting ---------------------------------------------------------------------------


def test_a_chat_request_runs_the_model_with_the_configured_context_and_output_limit() -> None:
    fake = FakeOllama()
    fake.replies = [answer("Hello."), answer("Hi.")]
    model = llm(fake, context_tokens=8192, max_output_tokens=1024, temperature=0.2, seed=7)

    response = model.chat([Message.system("Be brief."), Message.user("Say hello.")])
    model.chat([Message.user("Again.")], max_output_tokens=64)

    first, second = fake.chats()
    assert first == {
        "model": "gpt-oss:20b",
        "messages": [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "Say hello."}],
        "stream": False,
        "options": {"num_ctx": 8192, "num_predict": 1024, "temperature": 0.2, "seed": 7},
    }  # no tools: none sent
    assert second["options"]["num_predict"] == 64
    assert response.message == Message(Role.ASSISTANT, "Hello.")
    assert (response.stop, response.usage) == (StopReason.END, Usage(148, 152, 0))
    assert response.model.revision == DIGEST


def test_a_response_schema_constrains_the_output_as_ollamas_format() -> None:
    fake = FakeOllama()
    fake.replies = [answer('{"status": "answered"}')]
    schema = {"type": "object", "properties": {"status": {"type": "string"}}, "required": ["status"]}

    response = llm(fake).chat([Message.user("Answer as JSON.")], response_schema=schema)

    assert fake.chats()[0]["format"] == schema and "tools" not in fake.chats()[0]
    assert response.message.content == '{"status": "answered"}'


def test_the_models_own_sampling_defaults_are_kept_unless_configured() -> None:
    fake = FakeOllama()
    fake.replies = [answer("ok")]

    llm(fake).chat([Message.user("hi")])

    assert fake.chats()[0]["options"] == {"num_ctx": 32_768, "num_predict": 4096}


def test_a_tool_call_round_trip_keeps_the_calls_reasoning_and_results() -> None:
    fake = FakeOllama()
    fake.replies = [
        answer(
            thinking="Call count_letters.",
            tool_calls=[
                {
                    "id": "call_1",
                    "function": {"index": 0, "name": "count_letters", "arguments": {"word": "berry", "letter": "r"}},
                }
            ],
        ),
        answer("There are 2."),
    ]
    model = llm(fake)
    conversation = [Message.user("How many r in berry?")]

    asked = model.chat(conversation, [COUNT])
    (call,) = asked.message.tool_calls
    conversation += [asked.message, Message.tool_result(call, "2")]
    answered = model.chat(conversation, [COUNT])

    assert asked.stop is StopReason.TOOL_CALLS  # Ollama says "stop"
    assert call == ToolCall("call_1", "count_letters", {"word": "berry", "letter": "r"})
    assert asked.message.reasoning == "Call count_letters."
    first, second = fake.chats()
    assert first["tools"] == [
        {
            "type": "function",
            "function": {
                "name": "count_letters",
                "description": "Count a letter in a word.",
                "parameters": COUNT.parameters,
            },
        }
    ]
    assert second["messages"][1:] == [
        {
            "role": "assistant",
            "content": "",
            "thinking": "Call count_letters.",  # sent back: gpt-oss needs it while calling tools
            "tool_calls": [
                {"id": "call_1", "function": {"name": "count_letters", "arguments": {"word": "berry", "letter": "r"}}}
            ],
        },
        {"role": "tool", "content": "2", "tool_call_id": "call_1", "tool_name": "count_letters"},
    ]
    assert (answered.stop, answered.message.content) == (StopReason.END, "There are 2.")


def test_an_investigation_state_is_sent_as_a_named_tool_message_after_results_else_as_a_user_message() -> None:
    fake = FakeOllama()
    fake.replies = [answer("A."), answer("B.")]
    model = llm(fake)
    call = ToolCall("call_1", "count_letters", {"word": "berry", "letter": "r"})
    results = [Message.user("Q?"), Message(Role.ASSISTANT, "", (call,)), Message.tool_result(call, "2")]

    model.chat([*results, Message.state("[state]")], [COUNT])
    model.chat([*results, Message.user("Submit now."), Message.state("[state]")], [COUNT])

    after_results, after_correction = (chat["messages"] for chat in fake.chats())
    assert after_results[-2:] == [
        {"role": "tool", "content": "2", "tool_call_id": "call_1", "tool_name": "count_letters"},  # as it is
        {"role": "tool", "content": "[state]", "tool_name": "investigation_state"},
    ]
    assert after_correction[-2:] == [{"role": "user", "content": "Submit now."}, {"role": "user", "content": "[state]"}]


def test_tool_calls_with_json_text_arguments_or_no_id_are_read() -> None:
    fake = FakeOllama()
    fake.replies = [answer(tool_calls=[{"function": {"name": "count_letters", "arguments": '{"word": "a"}'}}])]

    (call,) = llm(fake).chat([Message.user("go")], [COUNT]).message.tool_calls

    assert call.arguments == {"word": "a"} and call.id.startswith("call_")


@pytest.mark.parametrize(
    ("reply", "message", "generation"),
    [
        (answer(tool_calls=[{"function": {"arguments": {}}}]), "without a function name", True),
        (answer(tool_calls=[{"function": {"name": "f", "arguments": "{not json"}}]), "not JSON", True),
        (answer(tool_calls=[{"function": {"name": "f", "arguments": [1]}}]), "not an object", True),
        (answer(reason="unload"), "reason YADA does not know: 'unload'", False),
        ({"message": {"role": "user", "content": "x"}}, "no assistant message", False),
        ({"done": True}, "no assistant message", False),
        (answer(content=5), "not text", False),  # type: ignore[arg-type]
    ],
    ids=["no-name", "bad-json", "not-object", "stop-reason", "wrong-role", "no-message", "not-text"],
)
def test_every_response_is_checked(reply: Any, message: str, generation: bool) -> None:
    fake = FakeOllama()
    fake.replies = [reply]

    with pytest.raises(LlmError, match=message) as raised:
        llm(fake).chat([Message.user("go")], [COUNT])
    assert isinstance(raised.value, LlmGenerationError) is generation  # only the model's own output may be retried


def test_a_cut_short_answer_says_so_and_missing_counts_are_unknown() -> None:
    fake = FakeOllama()
    fake.replies = [{"message": {"role": "assistant", "content": "Partial"}, "done_reason": "length"}]

    response = llm(fake).chat([Message.user("Write a lot.")])

    assert response.stop is StopReason.LENGTH
    assert response.usage == Usage(None, None, None)  # not counted by the provider: not guessed


def test_tools_are_refused_for_a_model_that_cannot_call_them() -> None:
    fake = FakeOllama(capabilities=["completion"])
    fake.replies = [answer("fine")]
    model = llm(fake)

    with pytest.raises(LlmModelUnavailableError, match="cannot call tools"):
        model.chat([Message.user("go")], [COUNT])
    assert model.chat([Message.user("go")]).message.content == "fine"  # it can still chat


@pytest.mark.parametrize(
    ("error", "raised", "message"),
    [
        (OllamaRequestError(404, "model 'gpt-oss:20b' not found"), LlmModelUnavailableError, "ollama pull"),
        (OllamaRequestError(500, "out of memory"), LlmError, "Ollama error 500: out of memory"),
        (OllamaRequestError(500, "error parsing tool call: raw='{', err=EOF"), LlmGenerationError, "parsing tool call"),
    ],
)
def test_ollamas_errors_are_the_contracts(error: Exception, raised: type[Exception], message: str) -> None:
    fake = FakeOllama()
    fake.replies = [error]

    with pytest.raises(raised, match=message):
        llm(fake).chat([Message.user("go")])


# --- the conversation -------------------------------------------------------------------


def test_malformed_conversations_and_requests_are_refused_before_anything_is_sent() -> None:
    fake = FakeOllama()
    model = llm(fake, max_output_tokens=1024)
    stray = ToolCall("call_9", "count_letters", {})

    with pytest.raises(ValueError, match="answers call 'call_9', which no earlier message made"):
        model.chat([Message.user("go"), Message.tool_result(stray, "1")])
    with pytest.raises(ValueError, match="at least one message"):
        model.chat([])
    with pytest.raises(ValueError, match="from 1 to 1024, not 2048"):
        model.chat([Message.user("go")], max_output_tokens=2048)
    assert fake.requests == []


@pytest.mark.parametrize(
    ("build", "message"),
    [
        (lambda: Message(Role.USER, "x", tool_calls=(ToolCall("c", "f", {}),)), "only an assistant message calls"),
        (lambda: Message(Role.TOOL, "x"), "answers a tool call"),
        (lambda: Message(Role.USER, "x", tool_call_id="c"), "answers a tool call"),
        (lambda: Message(Role.USER, "x", reasoning="hmm"), "only an assistant message has reasoning"),
        (lambda: ToolSpec("f", "d", {"type": "string"}), "JSON Schema object"),
        (lambda: ToolSpec(" ", "d", {"type": "object"}), "must have a name"),
    ],
)
def test_messages_and_tools_must_be_well_formed(build: Any, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        build()


# --- configuration and the HTTP transport ----------------------------------------------


def test_the_configured_profile_is_created_without_contacting_it(tmp_path: Path) -> None:
    (tmp_path / "qwen.toml").write_text(
        'provider = "ollama"\nname = "qwen3"\nurl = "http://127.0.0.1:1"\ncontext_window = 8192\n'
        "max_output_tokens = 512\ntemperature = 0.5\nseed = 3\n"
    )
    settings = Settings(_env_file=None, llm_profile="qwen", llm_profiles_dir=tmp_path)

    created = create_llm(settings)

    assert isinstance(created, OllamaLlm)
    assert (created._name, created._client.url, created._context_tokens, created._max_output_tokens) == (
        "qwen3:latest",
        "http://127.0.0.1:1",
        8192,
        512,
    )
    assert created._options(512) == {"num_ctx": 8192, "num_predict": 512, "temperature": 0.5, "seed": 3}


def test_the_default_profile_is_ollamas_gpt_oss_within_its_previous_bounds() -> None:
    settings = Settings(_env_file=None)

    created = create_llm(settings)

    assert settings.llm_profile == "gpt-oss-20b"
    assert isinstance(created, OllamaLlm)
    assert (created._name, created._context_tokens, created._temperature, created._seed) == (
        "gpt-oss:20b",
        32_768,
        None,
        None,
    )


class SlowHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        time.sleep(1)

    def log_message(self, *_: Any) -> None:
        pass


@pytest.fixture
def slow_url() -> Iterator[str]:
    server = HTTPServer(("127.0.0.1", 0), SlowHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def test_an_unreachable_or_silent_server_is_reported_with_its_setting(slow_url: str) -> None:
    with socket.socket() as probe:  # a port nothing listens on
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    with pytest.raises(
        LlmModelUnavailableError, match=rf"not reachable at http://127.0.0.1:{port}.*set the model profile's url"
    ):
        OllamaLlm("m", url=f"http://127.0.0.1:{port}", timeout=5).model()
    with pytest.raises(LlmError, match=r"did not answer within 0\.2 seconds"):
        OllamaLlm("m", url=slow_url, timeout=0.2).model()
