"""A language model behind an OpenAI-compatible Chat Completions API: OpenAI, OpenRouter, or any service (or local
server, e.g. vLLM, llama.cpp, LM Studio, Ollama's ``/v1``) that speaks it.

Configured by a model profile (``yada.model_profile``): its ``url`` (the API's base URL, with its version, e.g.
``https://api.openai.com/v1`` or ``https://openrouter.ai/api/v1``; OpenAI's when omitted), ``name`` (as the service
names the model, e.g. ``gpt-4.1`` or ``openai/gpt-oss-120b``) and bounds; and by ``llm_api_key`` (a setting, sent as a
bearer token; never logged, recorded or kept in a profile).

The model (``GET /models``): it must be one the service lists. What the listing says of it is kept: OpenRouter's
context length (which must hold the profile's ``context_window``, as for Ollama) and supported parameters (whether it
can call tools, or reason). A service that does not list models (404) is taken at its word: the model is checked by the
first chat. A hosted model has no content digest; its revision is the model the service says answered each
response (often a dated snapshot, e.g. ``gpt-4.1-2025-04-14``), and a configured revision pins that: a response from
another is refused.

The listing is asked for by every ``model()`` call (the harness asks once per run); chatting uses the listing last
asked for, since each response names the model that answered it, so a run makes one request per model call.

Chatting (``POST /chat/completions``, not streamed): the output limit is ``max_tokens`` or, for OpenAI itself (whose
reasoning models refuse ``max_tokens``), ``max_completion_tokens`` (the profile's ``output_limit_parameter``
overrides it).
Tool calls and their results map directly (the arguments are JSON text). The investigation state (``Role.STATE``)
is a user message: a tool message must answer a call the model made, which the state does not, and a user message
is what the Ollama provider sends after anything but tool results. Reasoning the service returns (``reasoning``
or ``reasoning_content``) is kept with the message; it is sent back only in the field the profile's ``reasoning_field``
names, since strict services refuse a message field they do not know. A ``response_schema`` is a ``json_schema``
``response_format``. Temperature, seed and reasoning effort (``reasoning_effort``) are sent only when configured,
else the model's own defaults apply; the configured ones are recorded in every response's model properties.

Rate limits and transient failures (429, 500, 502, 503, 504, a timeout or a dropped connection) are retried up to
the profile's ``max_retries`` times, waiting as the service asks (``Retry-After``) or 1, 2, 4... seconds.
"""

import json
import secrets
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import Any, Self
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from yada.exceptions import YadaException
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
from yada.settings import LlmOutputLimitParameter, LlmReasoningEffort

PROVIDER = "openai_compatible"
DEFAULT_URL = "https://api.openai.com/v1"

Transport = Callable[[str, str, Mapping[str, Any] | None], Any]
"""Sends a request (method, API path, JSON body or ``None``) and returns the decoded JSON response. Raises
``ApiRequestError`` for an error response, ``ApiUnreachableError`` if the service cannot be reached (or did not
answer in time) and ``ApiError`` for a response that is not JSON."""

_RETRIED = frozenset({429, 500, 502, 503, 504})
_MAX_WAIT = 60.0
_STOPS = {"stop": StopReason.END, "length": StopReason.LENGTH, "tool_calls": StopReason.TOOL_CALLS}


class ApiError(YadaException):
    """Talking to the service failed, or it answered with something unusable."""


class ApiRequestError(ApiError):
    """The service answered a request with an error."""

    def __init__(self, status: int, message: str, retry_after: float | None = None) -> None:
        super().__init__(f"error {status}: {message}")
        self.status = status
        self.message = message
        self.retry_after = retry_after


class ApiUnreachableError(ApiError):
    """The service cannot be reached, or did not answer in time."""


def http_transport(url: str, api_key: str | None, timeout: float) -> Transport:
    """A ``Transport`` to the API at ``url`` over HTTP(S), authorised with ``api_key`` (if any)."""
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    def send(method: str, path: str, body: Mapping[str, Any] | None) -> Any:
        data = json.dumps(body).encode() if body is not None else None
        request = Request(f"{url}{path}", data=data, method=method, headers=headers)
        try:
            with urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except HTTPError as error:
            raw = error.read().decode("utf-8", "replace")
            raise ApiRequestError(
                error.code, _error_message(raw), _retry_after(error.headers.get("Retry-After"))
            ) from None
        except TimeoutError:
            raise ApiUnreachableError(
                f"{url} did not answer within {timeout:g} seconds (the model profile's timeout_seconds)"
            ) from None
        except (URLError, OSError) as error:
            reason = getattr(error, "reason", error)
            raise ApiUnreachableError(f"{url} is not reachable ({reason}); check the model profile's url") from None
        except ValueError as error:
            raise ApiError(f"{url} sent a response that is not JSON: {error}") from None

    return send


def _error_message(raw: str) -> str:
    """The message of an error response, as OpenAI-compatible services send it (``{"error": {"message": ...}}``)."""
    try:
        error = json.loads(raw).get("error", raw)
    except (ValueError, AttributeError):
        error = raw
    message = error.get("message", error) if isinstance(error, dict) else error
    return str(message).strip()[:500]


def _retry_after(value: str | None) -> float | None:
    try:
        return max(0.0, float(value)) if value is not None else None
    except ValueError:
        return None  # an HTTP date: the default backoff applies


@contextmanager
def _as_llm_errors(url: str, model: str) -> Iterator[None]:
    """The service's errors as the ``Llm`` contract's, with what to do about them."""
    try:
        yield
    except ApiUnreachableError as error:
        raise LlmModelUnavailableError(str(error)) from error
    except ApiRequestError as error:
        if error.status in (401, 403):
            raise LlmModelUnavailableError(
                f"{url} refused the request ({error.status}: {error.message}); check llm_api_key (YADA_LLM_API_KEY)"
            ) from error
        if error.status == 404:
            raise LlmModelUnavailableError(
                f"{url} does not have model {model!r} ({error.message}); YADA does not download models: "
                "choose a model profile for another model (llm_profile)"
            ) from error
        raise LlmError(f"{url}: {error}") from error
    except ApiError as error:
        raise LlmError(str(error)) from error


class OpenAiCompatibleLlm:
    """Answers conversations with one model behind an OpenAI-compatible Chat Completions API."""

    provider = PROVIDER
    """How the model's ``LlmModel`` names the provider."""

    def __init__(
        self,
        model: str,
        *,
        url: str = DEFAULT_URL,
        api_key: str | None = None,
        revision: str | None = None,
        context_tokens: int = 32_768,
        max_output_tokens: int = 4096,
        temperature: float | None = None,
        seed: int | None = None,
        timeout: float = 600.0,
        output_limit_parameter: LlmOutputLimitParameter | None = None,
        reasoning_field: str | None = None,
        reasoning_effort: LlmReasoningEffort | None = None,
        max_retries: int = 2,
        transport: Transport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not model.strip():
            raise ValueError("a model must be named")
        if not 0 < max_output_tokens < context_tokens:
            raise ValueError(f"the output limit ({max_output_tokens}) must be within the context ({context_tokens})")
        if max_retries < 0:
            raise ValueError("max_retries must not be negative")
        self._name = model
        self._url = url.rstrip("/")
        self._revision = revision
        self._context_tokens = context_tokens
        self._max_output_tokens = max_output_tokens
        self._temperature = temperature
        self._seed = seed
        self._limit_parameter = output_limit_parameter or _default_limit_parameter(self._url)
        self._reasoning_field = reasoning_field
        self._reasoning_effort = reasoning_effort
        self._max_retries = max_retries
        self._send: Transport = transport or http_transport(self._url, api_key, timeout)
        self._sleep = sleep
        self._listing: tuple[dict[str, Any] | None] | None = None

    @classmethod
    def from_profile(cls, profile: ModelProfile, api_key: str | None = None) -> Self:
        return cls(
            profile.name,
            url=str(profile.url) if profile.url is not None else DEFAULT_URL,
            api_key=api_key,
            revision=profile.revision,
            context_tokens=profile.context_window,
            max_output_tokens=profile.max_output_tokens,
            temperature=profile.temperature,
            seed=profile.seed,
            timeout=profile.timeout_seconds,
            output_limit_parameter=profile.output_limit_parameter,
            reasoning_field=profile.reasoning_field,
            reasoning_effort=profile.reasoning_effort,
            max_retries=profile.max_retries,
        )

    def model(self) -> LlmModel:
        with _as_llm_errors(self._url, self._name):
            self._listing = (self._listed(),)  # asked each time: the service's models can change at any time
        return self._model(self._listing[0], self._revision or self._name)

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
        if self._listing is None:  # the listing ``model()`` last checked; each response then names its model
            with _as_llm_errors(self._url, self._name):
                self._listing = (self._listed(),)
        listed = self._listing[0]
        model = self._model(listed, self._revision or self._name)
        if tools and "tools" not in model.capabilities:
            raise LlmModelUnavailableError(f"{self._name!r} cannot call tools; configure a model that can")
        request: dict[str, Any] = {
            "model": self._name,
            "messages": [_to_openai(message, names, self._reasoning_field) for message in messages],
            self._limit_parameter.value: limit,
        }
        if self._temperature is not None:
            request["temperature"] = self._temperature
        if self._seed is not None:
            request["seed"] = self._seed
        if self._reasoning_effort is not None:
            request["reasoning_effort"] = self._reasoning_effort.value
        if tools:
            request["tools"] = [_tool(spec) for spec in tools]
        if response_schema is not None:
            request["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "response", "schema": dict(response_schema)},
            }
        with _as_llm_errors(self._url, self._name):
            response = self._retrying("POST", "/chat/completions", request)
        return self._response(response, listed)

    # --- the model ----------------------------------------------------------------------------

    def _listed(self) -> dict[str, Any] | None:
        """The model as the service lists it; ``None`` if the service lists no models. Raises
        ``LlmModelUnavailableError`` if it lists them without this one."""
        try:
            listing = self._retrying("GET", "/models", None)
        except ApiRequestError as error:
            if error.status == 404:  # no listing: the first chat checks the model
                return None
            raise
        models = listing.get("data") if isinstance(listing, dict) else None
        if not isinstance(models, list):
            raise ApiError(f"{self._url}/models sent no list of models")
        entry = next((m for m in models if isinstance(m, dict) and m.get("id") == self._name), None)
        if entry is None:
            raise LlmModelUnavailableError(
                f"{self._url} does not list model {self._name!r}; YADA does not download models: "
                "choose a model profile for one the service offers (llm_profile)"
            )
        return entry

    def _model(
        self, listed: Mapping[str, Any] | None, revision: str, extra: Mapping[str, str] | None = None
    ) -> LlmModel:
        capabilities = {"completion", "tools"}
        properties = {"url": self._url}
        for name, value in (
            ("temperature", self._temperature),
            ("seed", self._seed),
            ("reasoning_effort", self._reasoning_effort),
        ):
            if value is not None:  # what was configured; the model's own defaults are not known
                properties[name] = str(value)
        if listed is not None:
            supported = listed.get("supported_parameters")
            if isinstance(supported, list):  # OpenRouter says what each model takes
                capabilities = {"completion"} | ({"tools"} if "tools" in supported else set())
                capabilities |= {"thinking"} if "reasoning" in supported else set()
            context = listed.get("context_length")
            if isinstance(context, int) and context > 0:
                if self._context_tokens > context:
                    raise LlmModelUnavailableError(
                        f"{self._name!r} takes at most {context} tokens of context; "
                        f"its profile's context_window is {self._context_tokens}"
                    )
                properties["native_context_tokens"] = str(context)
            if isinstance(listed.get("owned_by"), str) and listed["owned_by"]:
                properties["owned_by"] = listed["owned_by"]
        return LlmModel(
            self.provider,
            self._name,
            revision,
            self._context_tokens,
            frozenset(capabilities),
            {**properties, **(extra or {})},
            self._max_output_tokens,
        )

    # --- requests -------------------------------------------------------------------------------

    def _retrying(self, method: str, path: str, body: Mapping[str, Any] | None) -> Any:
        """``send``, retrying rate limits and transient failures."""
        for attempt in range(self._max_retries + 1):
            try:
                return self._send(method, path, body)
            except ApiRequestError as error:
                if error.status not in _RETRIED or attempt == self._max_retries:
                    raise
                wait = error.retry_after
            except ApiUnreachableError:
                if attempt == self._max_retries:
                    raise
                wait = None
            self._sleep(min(_MAX_WAIT, wait if wait is not None else 2.0**attempt))
        raise AssertionError("unreachable")

    def _response(self, response: Any, listed: Mapping[str, Any] | None) -> ChatResponse:
        """The service's chat response, checked, as a ``ChatResponse``."""
        if not isinstance(response, dict):
            raise LlmError(f"{self._url} sent a chat response that is not an object")
        if response.get("error"):  # some services (OpenRouter) report a failure in a 200 response
            raise LlmError(f"{self._url}: {_error_message(json.dumps(response))}")
        choices = response.get("choices")
        choice = choices[0] if isinstance(choices, list) and choices else None
        message = choice.get("message") if isinstance(choice, dict) else None
        if not isinstance(message, dict) or message.get("role", "assistant") != "assistant":
            raise LlmError(f"{self._url}'s chat response has no assistant message")
        content = message.get("content") or ""
        reasoning = message.get("reasoning_content") or message.get("reasoning") or None
        if not isinstance(content, str) or not (reasoning is None or isinstance(reasoning, str)):
            raise LlmError(f"{self._url}'s chat response has a message that is not text")
        calls = tuple(_call(raw) for raw in message.get("tool_calls") or [])
        reason = choice.get("finish_reason") if isinstance(choice, dict) else None
        if reason == "content_filter":
            raise LlmError(f"{self._url} withheld the response (content filter)")
        if reason is None and calls:
            reason = "tool_calls"
        if reason not in _STOPS:
            raise LlmError(f"{self._url} stopped for a reason YADA does not know: {reason!r}")
        stop = StopReason.TOOL_CALLS if calls and reason == "stop" else _STOPS[reason]
        if stop is StopReason.TOOL_CALLS and not calls:
            raise LlmGenerationError(f"{self._url} stopped for tool calls but sent none")
        answered = response.get("model")
        revision = answered if isinstance(answered, str) and answered else self._name
        if self._revision is not None and revision != self._revision:
            raise LlmModelUnavailableError(
                f"{self._url} answered with {revision!r}, not the revision its profile pins, {self._revision!r}"
            )
        fingerprint = response.get("system_fingerprint")
        extra = {"system_fingerprint": fingerprint} if isinstance(fingerprint, str) and fingerprint else {}
        if isinstance(response.get("provider"), str):  # OpenRouter: which upstream provider served it
            extra["served_by"] = response["provider"]
        reported = response.get("usage")
        usage: dict[str, Any] = reported if isinstance(reported, dict) else {}
        details = usage.get("prompt_tokens_details")
        cached = details.get("cached_tokens") if isinstance(details, dict) else None
        return ChatResponse(
            Message(Role.ASSISTANT, content, calls, reasoning=reasoning),
            stop,
            Usage(_count(usage.get("prompt_tokens")), _count(usage.get("completion_tokens")), _count(cached)),
            self._model(listed, revision, extra),
        )


def _default_limit_parameter(url: str) -> LlmOutputLimitParameter:
    """OpenAI's own API takes ``max_completion_tokens`` (its reasoning models refuse ``max_tokens``); compatible
    services take ``max_tokens``."""
    host = urlparse(url).hostname or ""
    if host == "api.openai.com":
        return LlmOutputLimitParameter.MAX_COMPLETION_TOKENS
    return LlmOutputLimitParameter.MAX_TOKENS


def _to_openai(message: Message, names: Mapping[str, str], reasoning_field: str | None) -> dict[str, Any]:
    """``message`` as the Chat Completions API takes it. The investigation state is a user message (see above)."""
    if message.role is Role.STATE:
        return {"role": "user", "content": message.content}
    if message.role is Role.TOOL:
        assert message.tool_call_id is not None and message.tool_call_id in names
        return {"role": "tool", "tool_call_id": message.tool_call_id, "content": message.content}
    out: dict[str, Any] = {"role": message.role.value, "content": message.content}
    if message.tool_calls:
        out["content"] = message.content or None
        out["tool_calls"] = [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": json.dumps(call.arguments, ensure_ascii=False)},
            }
            for call in message.tool_calls
        ]
    if message.reasoning is not None and reasoning_field is not None:
        out[reasoning_field] = message.reasoning
    return out


def _tool(spec: ToolSpec) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {"name": spec.name, "description": spec.description, "parameters": spec.parameters},
    }


def _call(raw: Any) -> ToolCall:
    function = raw.get("function") if isinstance(raw, dict) else None
    name = function.get("name") if isinstance(function, dict) else None
    if not isinstance(function, dict) or not isinstance(name, str) or not name:
        raise LlmGenerationError(f"the service returned a tool call without a function name: {raw!r}")
    arguments = function.get("arguments") or {}
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments) if arguments.strip() else {}
        except ValueError as error:
            raise LlmGenerationError(f"tool call {name!r} has arguments that are not JSON: {error}") from error
    if not isinstance(arguments, dict):
        raise LlmGenerationError(f"tool call {name!r} has arguments that are not an object")
    call_id = raw.get("id")
    return ToolCall(
        call_id if isinstance(call_id, str) and call_id else f"call_{secrets.token_hex(4)}", name, arguments
    )


def _count(value: Any) -> int | None:
    return value if isinstance(value, int) and value >= 0 else None
