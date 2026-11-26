"""A language model behind OpenAI's Responses API (``POST /responses``): for reasoning models that call tools, which
OpenAI's Chat Completions API refuses ("Function tools with reasoning_effort are not supported").

Configured as the Chat Completions provider (``openai_compatible``) is: ``llm_url`` (OpenAI's API when omitted),
``llm_api_key``, ``llm_model``, ``llm_model_revision`` (pins the snapshot that answers), and the model listing, retries
and errors are that provider's. It does not take ``llm_seed`` (the Responses API has no seed), and has no
``llm_output_limit_parameter`` (the limit is ``max_output_tokens``) or ``llm_reasoning_field`` (see below).

The conversation stays YADA's: every request carries the whole context the harness built (``store: false``, never
``previous_response_id``), so compaction, persistence and resumption are unchanged. Messages map to input items:
system and user messages as they are, the investigation state (``Role.STATE``) as a user message (as the Chat
Completions provider sends it), an assistant message as its text and one ``function_call`` item per call, and a tool
result as a ``function_call_output``. Tools are functions with ``strict: false`` (YADA's schemas are not written for
strict mode); a ``response_schema`` is a ``json_schema`` text format.

Reasoning: with ``llm_reasoning_effort`` set, the request asks for that effort, a reasoning summary and the
reasoning's encrypted content (``reasoning.encrypted_content``); when unset, no ``reasoning`` is sent and the model's
defaults apply. The summary is the message's ``reasoning`` text, recorded and kept as for any provider (the harness
keeps it on the last model message only). The encrypted reasoning, which lets the model go on from its own reasoning
between tool calls, is not part of YADA's messages: this provider keeps the latest responses' output items in memory
and sends them back, as they came, for a model message that still has its reasoning. A resumed process does not have
them: the message is then sent as YADA recorded it, without its reasoning (as for earlier model messages).

Stops: function calls are ``TOOL_CALLS``; an incomplete response cut off at ``max_output_tokens`` is ``LENGTH``;
a refusal is the message's text; a response withheld by the content filter, failed or incomplete for any other
reason is an ``LlmError``.
"""

import json
import secrets
from collections import OrderedDict
from collections.abc import Mapping, Sequence
from typing import Any, Self

from yada.llm import (
    ChatResponse,
    LlmError,
    LlmModelUnavailableError,
    Message,
    Role,
    StopReason,
    ToolCall,
    ToolSpec,
    Usage,
    tool_names,
)
from yada.providers.llm.openai_compatible import DEFAULT_URL, OpenAiCompatibleLlm, _as_llm_errors
from yada.settings import Settings

PROVIDER = "openai_responses"

_KEPT_OUTPUTS = 16
"""How many responses' output items are kept to send their encrypted reasoning back (the harness sends back only
the last model message's reasoning, so a few are plenty)."""


class OpenAiResponsesLlm(OpenAiCompatibleLlm):
    """Answers conversations with one model behind OpenAI's Responses API."""

    provider = PROVIDER

    def __init__(self, model: str, **options: Any) -> None:
        if options.get("seed") is not None:
            raise ValueError("the Responses API takes no seed: leave llm_seed unset for openai_responses")
        super().__init__(model, **options)
        self._outputs: OrderedDict[tuple[str, tuple[str, ...]], list[dict[str, Any]]] = OrderedDict()
        """Each recent response's output items, by its message's text and call IDs."""

    @classmethod
    def from_settings(cls, settings: Settings) -> Self:
        key = settings.llm_api_key.get_secret_value() if settings.llm_api_key is not None else None
        return cls(
            settings.llm_model,
            url=str(settings.llm_url) if settings.llm_url is not None else DEFAULT_URL,
            api_key=key,
            revision=settings.llm_model_revision,
            context_tokens=settings.llm_context_tokens,
            max_output_tokens=settings.llm_max_output_tokens,
            temperature=settings.llm_temperature,
            seed=settings.llm_seed,
            timeout=settings.llm_timeout_seconds,
            reasoning_effort=settings.llm_reasoning_effort,
            max_retries=settings.llm_max_retries,
        )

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
            "input": [item for message in messages for item in self._items(message, names)],
            "max_output_tokens": limit,
            "store": False,
        }
        if self._temperature is not None:
            request["temperature"] = self._temperature
        if self._reasoning_effort is not None:
            request["reasoning"] = {"effort": self._reasoning_effort.value, "summary": "auto"}
            request["include"] = ["reasoning.encrypted_content"]
        if tools:
            request["tools"] = [_tool(spec) for spec in tools]
        if response_schema is not None:
            request["text"] = {
                "format": {"type": "json_schema", "name": "response", "schema": dict(response_schema), "strict": False}
            }
        with _as_llm_errors(self._url, self._name):
            response = self._retrying("POST", "/responses", request)
        return self._responded(response, listed)

    # --- the request ------------------------------------------------------------------------------

    def _items(self, message: Message, names: Mapping[str, str]) -> list[dict[str, Any]]:
        """``message`` as Responses API input items."""
        if message.role is Role.STATE:
            return [{"role": "user", "content": message.content}]
        if message.role is Role.TOOL:
            assert message.tool_call_id is not None and message.tool_call_id in names
            return [{"type": "function_call_output", "call_id": message.tool_call_id, "output": message.content}]
        if message.role is not Role.ASSISTANT:
            return [{"role": message.role.value, "content": message.content}]
        if (
            message.reasoning is not None
        ):  # the model's own output, with its encrypted reasoning, if this process has it
            kept = self._outputs.get(_signature(message))
            if kept is not None:
                return kept
        items: list[dict[str, Any]] = []
        if message.content:
            items.append({"role": "assistant", "content": message.content})
        items.extend(
            {
                "type": "function_call",
                "call_id": call.id,
                "name": call.name,
                "arguments": json.dumps(call.arguments, ensure_ascii=False),
            }
            for call in message.tool_calls
        )
        return items or [{"role": "assistant", "content": ""}]

    # --- the response -----------------------------------------------------------------------------

    def _responded(self, response: Any, listed: Mapping[str, Any] | None) -> ChatResponse:
        """The service's response, checked, as a ``ChatResponse``."""
        if not isinstance(response, dict):
            raise LlmError(f"{self._url} sent a response that is not an object")
        status = response.get("status")
        incomplete = response.get("incomplete_details")
        reason = incomplete.get("reason") if isinstance(incomplete, dict) else None
        if status == "failed" or response.get("error"):
            error = response.get("error")
            detail = error.get("message", error) if isinstance(error, dict) else error
            raise LlmError(f"{self._url}: the response failed ({detail or status})")
        if status == "incomplete" and reason == "content_filter":
            raise LlmError(f"{self._url} withheld the response (content filter)")
        if status == "incomplete" and reason != "max_output_tokens":
            raise LlmError(f"{self._url}: the response is incomplete ({reason!r})")
        if status not in ("completed", "incomplete"):
            raise LlmError(f"{self._url}: a response YADA does not know how to read (status {status!r})")
        output = response.get("output")
        if not isinstance(output, list):
            raise LlmError(f"{self._url}'s response has no output")

        texts: list[str] = []
        summaries: list[str] = []
        calls: list[ToolCall] = []
        reasoned = False
        for item in output:
            kind = item.get("type") if isinstance(item, dict) else None
            if kind == "message":
                for part in item.get("content") or []:
                    if isinstance(part, dict) and part.get("type") == "output_text":
                        texts.append(str(part.get("text") or ""))
                    elif isinstance(part, dict) and part.get("type") == "refusal":
                        texts.append(str(part.get("refusal") or ""))
            elif kind == "reasoning":
                reasoned = True
                summaries.extend(
                    str(part.get("text") or "") for part in item.get("summary") or [] if isinstance(part, dict)
                )
            elif kind == "function_call":
                calls.append(_call(item))
        content = "".join(texts)
        # Reasoning without a summary is still reasoning: "" keeps its place (and its encrypted content) in the turn.
        reasoning = "\n\n".join(s for s in summaries if s) if reasoned else None
        if status == "incomplete":
            stop = StopReason.LENGTH
        elif calls:
            stop = StopReason.TOOL_CALLS
        else:
            stop = StopReason.END

        message = Message(Role.ASSISTANT, content, tuple(calls), reasoning=reasoning)
        if reasoning is not None and stop is not StopReason.LENGTH:
            self._outputs[_signature(message)] = [_input_item(item) for item in output if isinstance(item, dict)]
            while len(self._outputs) > _KEPT_OUTPUTS:
                self._outputs.popitem(last=False)

        answered = response.get("model")
        revision = answered if isinstance(answered, str) and answered else self._name
        if self._revision is not None and revision != self._revision:
            raise LlmModelUnavailableError(
                f"{self._url} answered with {revision!r}, not the configured llm_model_revision {self._revision!r}"
            )
        reported = response.get("usage")
        usage: dict[str, Any] = reported if isinstance(reported, dict) else {}
        details = usage.get("input_tokens_details")
        cached = details.get("cached_tokens") if isinstance(details, dict) else None
        output_details = usage.get("output_tokens_details")
        thought = output_details.get("reasoning_tokens") if isinstance(output_details, dict) else None
        extra = {"reasoning_tokens": str(thought)} if isinstance(thought, int) else {}
        return ChatResponse(
            message,
            stop,
            Usage(_count(usage.get("input_tokens")), _count(usage.get("output_tokens")), _count(cached)),
            self._model(listed, revision, extra),
        )


def _signature(message: Message) -> tuple[str, tuple[str, ...]]:
    return message.content, tuple(call.id for call in message.tool_calls)


def _input_item(item: dict[str, Any]) -> dict[str, Any]:
    """An output item as it is sent back as input: without the output-only ``status``."""
    return {key: value for key, value in item.items() if key != "status"}


def _tool(spec: ToolSpec) -> dict[str, Any]:
    return {
        "type": "function",
        "name": spec.name,
        "description": spec.description,
        "parameters": spec.parameters,
        "strict": False,
    }


def _call(item: Mapping[str, Any]) -> ToolCall:
    name = item.get("name")
    if not isinstance(name, str) or not name:
        raise LlmError(f"the service returned a function call without a name: {dict(item)!r}")
    raw = item.get("arguments") or ""
    try:
        arguments = json.loads(raw) if isinstance(raw, str) and raw.strip() else (raw or {})
    except ValueError as error:
        raise LlmError(f"function call {name!r} has arguments that are not JSON: {error}") from error
    if not isinstance(arguments, dict):
        raise LlmError(f"function call {name!r} has arguments that are not an object")
    call_id = item.get("call_id")
    return ToolCall(
        call_id if isinstance(call_id, str) and call_id else f"call_{secrets.token_hex(4)}", name, arguments
    )


def _count(value: Any) -> int | None:
    return value if isinstance(value, int) and value >= 0 else None
