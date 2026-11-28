"""Language models: the contract every LLM provider fulfils, the conversation it takes, and provider selection.

YADA is model-agnostic: an ``Llm`` answers a conversation with whatever model and runtime the user
configured, and says exactly which model that is (``LlmModel``), so every response can be traced to
the model and revision that produced it. Callers depend only on ``Llm``, never on a particular
provider.

A conversation is a sequence of ``Message`` s. The model can ask for tools (``ToolSpec``) to be
called: its response then carries ``ToolCall`` s, and the caller answers each with a ``TOOL``
message naming the call (``Message.tool_result``) and asks again, the model's message (with its
calls and any reasoning) kept in the conversation. Calling tools, and keeping the conversation
within the model's context (``LlmModel.context_tokens``), is the caller's job: a provider reports
the tokens it counted (``Usage``) but does not budget the context.

YADA never downloads models: a provider uses a model already available to it, and reports one that
is not (``LlmModelUnavailableError``) with what to do about it.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Protocol

from yada.exceptions import YadaException
from yada.settings import LlmProvider, Settings

if TYPE_CHECKING:
    from yada.model_profile import ModelProfile


class LlmError(YadaException):
    """The model could not answer, e.g. the provider failed or returned an unusable response."""


class LlmGenerationError(LlmError):
    """The model generated a response that cannot be used (a tool call its provider could not parse, or whose arguments
    are not a JSON object; a stop for tool calls with none; a generation the service reports as failed). Asking again
    may succeed. Every other ``LlmError`` is not expected to: the provider has already retried what it can."""


class LlmModelUnavailableError(LlmError):
    """The configured model cannot be used: the provider is unreachable, or does not have the model (or
    its pinned revision), or the model cannot do what was asked (chat, or call tools)."""


@dataclass(frozen=True, slots=True)
class LlmModel:
    """The model an ``Llm`` uses, as its provider identifies it, and how it is run."""

    provider: str
    """The provider, as configured (e.g. ``"ollama"``)."""
    name: str
    """The model, as the provider names it (e.g. ``"gpt-oss:20b"``)."""
    revision: str
    """The provider's immutable identifier of the model's exact content (for Ollama, its digest)."""
    context_tokens: int
    """The context window it is run with, in its tokens: prompt and response together (its profile's
    ``context_window``, a safe bound)."""
    capabilities: frozenset[str]
    """What it can do, as the provider reports it (e.g. ``"tools"``, ``"thinking"``)."""
    properties: dict[str, str] = field(default_factory=dict)
    """What else the provider reports about it (e.g. family, size, quantization), for the record."""
    max_output_tokens: int | None = None
    """The most tokens one response may have (its profile's ``max_output_tokens``, a safe bound); ``None`` when the
    provider does not say (e.g. in a log recorded before it was kept)."""


class Role(StrEnum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"
    """The result of a tool call the model asked for."""
    STATE = "state"
    """The harness's report of the investigation's state, which ends the context: not the user's words, nor a
    tool's result. Each provider presents it the way its models take it best (see each provider)."""


@dataclass(frozen=True, slots=True)
class ToolSpec:
    """A tool the model may ask to call."""

    name: str
    description: str
    parameters: dict[str, Any]
    """The arguments, as a JSON Schema object (``{"type": "object", "properties": ...}``)."""

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("a tool must have a name")
        if self.parameters.get("type") != "object":
            raise ValueError(f"tool {self.name!r}: its parameters must be a JSON Schema object")


@dataclass(frozen=True, slots=True)
class ToolCall:
    """The model asks for tool ``name`` to be called with ``arguments``."""

    id: str
    """Identifies the call within the conversation: its result answers this ID."""
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True, slots=True)
class Message:
    """One turn of a conversation."""

    role: Role
    content: str = ""
    tool_calls: tuple[ToolCall, ...] = ()
    """The tools an ``ASSISTANT`` message asks to call."""
    tool_call_id: str | None = None
    """The call a ``TOOL`` message is the result of."""
    reasoning: str | None = None
    """An ``ASSISTANT`` message's reasoning, for models that reason before answering. Keep it in the
    conversation: some models (e.g. gpt-oss) need it back while they are calling tools."""

    def __post_init__(self) -> None:
        if self.tool_calls and self.role is not Role.ASSISTANT:
            raise ValueError("only an assistant message calls tools")
        if (self.role is Role.TOOL) != (self.tool_call_id is not None):
            raise ValueError("a tool message, and only a tool message, answers a tool call (tool_call_id)")
        if self.reasoning is not None and self.role is not Role.ASSISTANT:
            raise ValueError("only an assistant message has reasoning")

    @classmethod
    def system(cls, content: str) -> "Message":
        return cls(Role.SYSTEM, content)

    @classmethod
    def state(cls, content: str) -> "Message":
        return cls(Role.STATE, content)

    @classmethod
    def user(cls, content: str) -> "Message":
        return cls(Role.USER, content)

    @classmethod
    def tool_result(cls, call: ToolCall, content: str) -> "Message":
        """The result of ``call``, as text (e.g. JSON)."""
        return cls(Role.TOOL, content, tool_call_id=call.id)


class StopReason(StrEnum):
    """Why the model stopped."""

    END = "end"
    """It finished its answer."""
    TOOL_CALLS = "tool_calls"
    """It asks for tools to be called; their results are wanted before it goes on."""
    LENGTH = "length"
    """It reached the output limit: the answer is cut short."""


@dataclass(frozen=True, slots=True)
class Usage:
    """The tokens the provider reports for one response, for the caller's accounting.

    Counts are the provider's own and only as reliable as it is (e.g. a runtime may not count a
    prompt it shortened): they are not proof that the conversation fitted the context.
    """

    input_tokens: int | None
    output_tokens: int | None
    cached_input_tokens: int | None = None
    """Input tokens the provider reused from an earlier request instead of processing again."""

    def __add__(self, other: "Usage") -> "Usage":
        """Both responses' tokens: each count summed over the responses that report it (``None`` when neither does)."""
        return Usage(
            _plus(self.input_tokens, other.input_tokens),
            _plus(self.output_tokens, other.output_tokens),
            _plus(self.cached_input_tokens, other.cached_input_tokens),
        )


NO_USAGE = Usage(None, None, None)
"""No tokens reported: what a sum of usages starts from."""


def _plus(a: int | None, b: int | None) -> int | None:
    return b if a is None else a if b is None else a + b


@dataclass(frozen=True, slots=True)
class ChatResponse:
    """The model's next message, why it stopped, and what answered."""

    message: Message
    """Role ``ASSISTANT``: its text, tool calls and reasoning."""
    stop: StopReason
    usage: Usage
    model: LlmModel
    """Exactly which model answered (checked with the provider for this response)."""


class Llm(Protocol):
    """Answers conversations with one model."""

    def model(self) -> LlmModel:
        """The model this LLM uses, checked with the provider now (not remembered): available, the
        pinned revision if one is configured, and able to chat. Raises ``LlmModelUnavailableError``."""
        ...

    def chat(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] = (),
        max_output_tokens: int | None = None,
        response_schema: Mapping[str, Any] | None = None,
    ) -> ChatResponse:
        """The model's response to ``messages``, which it may make by asking for ``tools`` to be called.
        ``max_output_tokens`` lowers the configured output limit for this response. ``response_schema``
        (a JSON Schema) constrains the response's content to JSON of that shape, for a structured result;
        the content is then that JSON's text (cut short if the response stops at ``LENGTH``).

        Raises ``ValueError`` for a malformed conversation (e.g. a tool result that answers no call),
        ``LlmModelUnavailableError`` (also when tools are given to a model that cannot call them) or
        ``LlmError``.
        """
        ...


def tool_names(messages: Sequence[Message]) -> Mapping[str, str]:
    """The name of each tool call in ``messages``, by call ID. Raises ``ValueError`` if a tool result
    answers a call no earlier message made."""
    names: dict[str, str] = {}
    for message in messages:
        names.update((call.id, call.name) for call in message.tool_calls)
        if message.tool_call_id is not None and message.tool_call_id not in names:
            raise ValueError(f"a tool result answers call {message.tool_call_id!r}, which no earlier message made")
    return names


def create_llm(settings: Settings) -> Llm:
    """The LLM of the model profile ``settings`` selects (``llm_profile``), with ``settings``' API key.

    Nothing is contacted until it is used. Raises ``ModelProfileError`` for a profile that cannot be found or used.
    """
    from yada.model_profile import configured_profile

    key = settings.llm_api_key.get_secret_value() if settings.llm_api_key is not None else None
    return llm_for_profile(configured_profile(settings), key)


def llm_for_profile(profile: "ModelProfile", api_key: str | None = None) -> Llm:
    """The LLM ``profile`` configures: its provider, run within its bounds. Nothing is contacted until it is used."""
    # Imported here: providers depend on this module for the contract above.
    if profile.provider is LlmProvider.OLLAMA:
        from yada.providers.llm.ollama import OllamaLlm

        return OllamaLlm.from_profile(profile)
    if profile.provider is LlmProvider.OPENAI_COMPATIBLE:
        from yada.providers.llm.openai_compatible import OpenAiCompatibleLlm

        return OpenAiCompatibleLlm.from_profile(profile, api_key)
    if profile.provider is LlmProvider.OPENAI_RESPONSES:
        from yada.providers.llm.openai_responses import OpenAiResponsesLlm

        return OpenAiResponsesLlm.from_profile(profile, api_key)
    raise LlmError(f"LLM provider {profile.provider.value!r} is not implemented yet")
