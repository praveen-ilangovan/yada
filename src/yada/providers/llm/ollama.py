"""A language model run by an Ollama server (local by default), over its chat API.

The server, and how a model is found and identified, are ``yada.providers.ollama``'s: the model must
already be in the server's store (YADA never pulls it), its digest is its revision, and a configured
revision pins it. ``/api/show`` must report it can chat (``completion``) and, when tools are given,
call tools (``tools``), and its context length must hold its profile's ``context_window``. All of it is
checked for every response, so the model a response names is the one that answered.

Chatting (``/api/chat``, not streamed): the model is run with ``num_ctx`` (the profile's ``context_window``,
which also bounds its memory) and ``num_predict`` (the call's output limit, within the profile's
``max_output_tokens``). Ollama does not refuse a
prompt longer than the context, it drops its oldest part: keeping the conversation within the
context is the caller's job, with ``LlmModel.context_tokens`` and the reported ``Usage``.

Ollama's messages map to YADA's directly: an assistant message's ``thinking`` is its reasoning (sent
back with it, as gpt-oss needs while calling tools), its ``tool_calls`` its calls (an ID is made
for a call that has none), and a tool result names its call's tool (``tool_name``) and ID. Ollama
says ``stop`` when the model asks for tools too: a response with tool calls stops for them. A
``response_schema`` is Ollama's ``format``: the model's output is constrained to the schema as it is
generated.
"""

import json
import secrets
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import Any, Self

from yada.llm import (
    ChatResponse,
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
    tool_names,
)
from yada.model_profile import ModelProfile
from yada.providers.ollama import (
    DEFAULT_URL,
    PROVIDER,
    OllamaClient,
    OllamaError,
    OllamaModelUnavailableError,
    OllamaRequestError,
    OllamaUnreachableError,
    Transport,
    model_tag,
    revision_pin,
)

_STOPS = {"stop": StopReason.END, "length": StopReason.LENGTH}


@contextmanager
def _as_llm_errors() -> Iterator[None]:
    """Ollama's errors as the ``Llm`` contract's."""
    try:
        yield
    except (OllamaUnreachableError, OllamaModelUnavailableError) as error:
        raise LlmModelUnavailableError(str(error)) from error
    except OllamaError as error:
        raise LlmError(str(error)) from error


class OllamaLlm:
    """Answers conversations with one model on an Ollama server."""

    def __init__(
        self,
        model: str,
        *,
        url: str = DEFAULT_URL,
        revision: str | None = None,
        context_tokens: int = 32_768,
        max_output_tokens: int = 4096,
        temperature: float | None = None,
        seed: int | None = None,
        timeout: float = 600.0,
        transport: Transport | None = None,
    ) -> None:
        if not 0 < max_output_tokens < context_tokens:
            raise ValueError(f"the output limit ({max_output_tokens}) must be within the context ({context_tokens})")
        self._revision = revision_pin(revision)
        self._name = model_tag(model)
        self._client = OllamaClient(
            url,
            "llm",
            timeout,
            transport,
            url_hint="the model profile's url",
            model_hint="choose a model profile for another model (llm_profile)",
        )
        self._context_tokens = context_tokens
        self._max_output_tokens = max_output_tokens
        self._temperature = temperature
        self._seed = seed

    @classmethod
    def from_profile(cls, profile: ModelProfile) -> Self:
        return cls(
            profile.name,
            url=str(profile.url) if profile.url is not None else DEFAULT_URL,
            revision=profile.revision,
            context_tokens=profile.context_window,
            max_output_tokens=profile.max_output_tokens,
            temperature=profile.temperature,
            seed=profile.seed,
            timeout=profile.timeout_seconds,
        )

    def model(self) -> LlmModel:
        with _as_llm_errors():
            return self._resolve()  # asked each time: the server's models can change at any time

    def chat(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] = (),
        max_output_tokens: int | None = None,
        response_schema: Mapping[str, Any] | None = None,
    ) -> ChatResponse:
        if not messages:
            raise ValueError("a conversation has at least one message")
        limit = self._max_output_tokens if max_output_tokens is None else max_output_tokens
        if not 0 < limit <= self._max_output_tokens:
            raise ValueError(f"max_output_tokens must be from 1 to {self._max_output_tokens}, not {limit}")
        names = tool_names(messages)
        model = self.model()
        if tools and "tools" not in model.capabilities:
            raise LlmModelUnavailableError(f"{self._name!r} cannot call tools; configure a model that can")
        request: dict[str, Any] = {
            "model": self._name,
            "messages": _to_ollama_messages(messages, names),
            "stream": False,
            "options": self._options(limit),
        }
        if tools:
            request["tools"] = [_tool(spec) for spec in tools]
        if response_schema is not None:
            request["format"] = dict(response_schema)
        with _as_llm_errors():
            try:
                response = self._client.send("POST", "/api/chat", request)
            except OllamaRequestError as error:
                if error.status == 404:  # removed since it was checked
                    raise LlmModelUnavailableError(self._client.missing(self._name)) from error
                if error.status == 500 and "error parsing tool call" in error.message:  # the model's output
                    raise LlmGenerationError(str(error)) from error
                raise
        return _response(response, model)

    def _options(self, limit: int) -> dict[str, Any]:
        options: dict[str, Any] = {"num_ctx": self._context_tokens, "num_predict": limit}
        if self._temperature is not None:
            options["temperature"] = self._temperature
        if self._seed is not None:
            options["seed"] = self._seed
        return options

    def _resolve(self) -> LlmModel:
        found = self._client.model(self._name, self._revision)
        if "completion" not in found.capabilities:
            raise LlmModelUnavailableError(f"{self._name!r} cannot chat (it is not a completion model)")
        context = found.number("context_length")
        if context is not None and self._context_tokens > context:
            raise LlmModelUnavailableError(
                f"{self._name!r} takes at most {context} tokens of context; "
                f"its profile's context_window is {self._context_tokens}"
            )
        properties = found.properties()
        if context is not None:
            properties["native_context_tokens"] = str(context)
        return LlmModel(
            PROVIDER,
            self._name,
            found.digest,
            self._context_tokens,
            found.capabilities,
            properties,
            self._max_output_tokens,
        )


STATE_TOOL = "investigation_state"
"""The name an investigation-state message (``Role.STATE``) carries when it follows tool results."""


def _to_ollama_messages(messages: Sequence[Message], names: Mapping[str, str]) -> list[dict[str, Any]]:
    """``messages`` as Ollama takes them. An investigation-state message, which Ollama has no role for, is sent as
    its models' templates keep it, tested with each supported model's renderer: after tool results, as a tool
    message of its own name (rendered after them, leaving them and the reasoning before them as they are); after
    anything else (a correction), as a user message. As a system message, some templates would move it to the top
    of the prompt; as a user message after tool results, some would stop showing the turn's reasoning."""
    converted = []
    for index, message in enumerate(messages):
        if message.role is Role.STATE:
            after_tools = index > 0 and messages[index - 1].role is Role.TOOL
            if after_tools:
                converted.append({"role": "tool", "content": message.content, "tool_name": STATE_TOOL})
            else:
                converted.append({"role": "user", "content": message.content})
        else:
            converted.append(_to_ollama(message, names))
    return converted


def _to_ollama(message: Message, names: Mapping[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = {"role": message.role.value, "content": message.content}
    if message.reasoning is not None:
        out["thinking"] = message.reasoning
    if message.tool_calls:
        out["tool_calls"] = [
            {"id": call.id, "function": {"name": call.name, "arguments": call.arguments}} for call in message.tool_calls
        ]
    if message.tool_call_id is not None:
        out["tool_call_id"] = message.tool_call_id
        out["tool_name"] = names[message.tool_call_id]
    return out


def _tool(spec: ToolSpec) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {"name": spec.name, "description": spec.description, "parameters": spec.parameters},
    }


def _response(response: Any, model: LlmModel) -> ChatResponse:
    """Ollama's chat response, checked, as a ``ChatResponse``."""
    message = response.get("message") if isinstance(response, dict) else None
    if not isinstance(message, dict) or message.get("role", "assistant") != "assistant":
        raise LlmError("Ollama's chat response has no assistant message")
    content = message.get("content") or ""
    thinking = message.get("thinking") or None
    if not isinstance(content, str) or not (thinking is None or isinstance(thinking, str)):
        raise LlmError("Ollama's chat response has a message that is not text")
    calls = tuple(_call(raw) for raw in message.get("tool_calls") or [])
    reason = response.get("done_reason") or "stop"
    if reason not in _STOPS:
        raise LlmError(f"Ollama stopped for a reason YADA does not know: {reason!r}")
    stop = StopReason.TOOL_CALLS if calls and reason == "stop" else _STOPS[reason]
    usage = Usage(
        _count(response, "prompt_eval_count"),
        _count(response, "eval_count"),
        _count(response, "prompt_eval_cached_count"),
    )
    return ChatResponse(Message(Role.ASSISTANT, content, calls, reasoning=thinking), stop, usage, model)


def _call(raw: Any) -> ToolCall:
    function = raw.get("function") if isinstance(raw, dict) else None
    name = function.get("name") if isinstance(function, dict) else None
    if not isinstance(function, dict) or not isinstance(name, str) or not name:
        raise LlmGenerationError(f"Ollama returned a tool call without a function name: {raw!r}")
    arguments = function.get("arguments") or {}
    if isinstance(arguments, str):  # some models' calls come as JSON text
        try:
            arguments = json.loads(arguments)
        except ValueError as error:
            raise LlmGenerationError(f"tool call {name!r} has arguments that are not JSON: {error}") from error
    if not isinstance(arguments, dict):
        raise LlmGenerationError(f"tool call {name!r} has arguments that are not an object")
    call_id = raw.get("id")
    return ToolCall(
        call_id if isinstance(call_id, str) and call_id else f"call_{secrets.token_hex(4)}", name, arguments
    )


def _count(response: Mapping[str, Any], key: str) -> int | None:
    value = response.get(key)
    return value if isinstance(value, int) and value >= 0 else None
