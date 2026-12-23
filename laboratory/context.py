"""Context observability (Experiment 013): how much of the model's context window each response's prompt took.

This only measures. The conversation, the model's options and the loop are exactly as they would be without it. It
neither trims, compacts nor resets anything, enforces no budget, and tells the investigator nothing.

**``ObservedLlm``** wraps a model client (``yada.llm.Llm``) and passes every call through unchanged. For each response
it records an ``Occupancy``:
- the time;
- the prompt, cached and output tokens the provider reported, and why the response stopped;
- the prompt's share of the window;
- the estimated capacity left after the response: the window, less the prompt and the output tokens.

It also keeps each request (its messages and tools), so they can be checked afterwards.

**Suspected truncation.** The conversation only grows: every request holds the previous request's messages and more.
So a reported prompt that is *smaller* than the previous response's means part of the conversation may not have
reached the model. That is a suspicion, not proof: the counts are the provider's own, and a chat template may render
earlier messages differently.

**Confirmed truncation** (``verify``, Ollama only, run after the session). Each recorded request is sent again exactly
as it was, but with Ollama's ``truncate: false`` and a 1-token output. Ollama then refuses a prompt that exceeds the
window, instead of shortening it silently, and reports its full size. A refusal confirms truncation; a reply shows the
prompt fitted. The replies are discarded, and the session has already ended, so nothing reaches the investigator.

**The window reached in generation.** A response whose prompt and output together fill the window stopped because
the context was full, not because of its output limit.
"""

from __future__ import annotations

import datetime as dt
import json
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from yada.llm import ChatResponse, Llm, LlmError, LlmModel, Message, ToolSpec, tool_names
from yada.providers.llm.ollama import _to_ollama_messages, _tool


@dataclass
class Occupancy:
    """One response's use of the context window, as reported and as checked."""

    response: int  # 1-based, over every call to the model in the session
    at: str  # when the call was made (UTC, ISO 8601)
    window: int  # the context window the model was run with (Ollama's num_ctx)
    max_output_tokens: int  # the profile's output limit
    stop: str  # the provider's stop reason, or "error: ..." when the call failed
    input_tokens: int | None = None
    cached_input_tokens: int | None = None
    output_tokens: int | None = None
    suspected_truncation: str | None = None  # why truncation is suspected, if it is
    verified: str | None = None  # "fits", "exceeds", or "not verified: ..." (after ``verify``)
    full_prompt_tokens: int | None = None  # the request's prompt size as Ollama counted it without truncation

    @property
    def occupancy(self) -> float | None:
        """The prompt's share of the window."""
        return None if self.input_tokens is None else self.input_tokens / self.window

    @property
    def remaining(self) -> int | None:
        """The estimated capacity left after this response: the window less the prompt and the output."""
        if self.input_tokens is None:
            return None
        return self.window - self.input_tokens - (self.output_tokens or 0)

    @property
    def window_reached(self) -> bool:
        """Whether the prompt and the output together filled the window."""
        return self.remaining is not None and self.remaining <= 0

    @property
    def output_limit_reached(self) -> bool:
        """Whether the response stopped at its output limit (not the window)."""
        return self.stop == "length" and self.output_tokens is not None and self.output_tokens >= self.max_output_tokens

    @property
    def truncation(self) -> str:
        """``confirmed`` (the request exceeded the window), ``suspected`` (a smaller prompt, not checked),
        ``refuted`` (suspected, but the request fitted) or ``none``."""
        if self.verified == "exceeds":
            return "confirmed"
        if self.suspected_truncation is None:
            return "none"
        return "refuted" if self.verified == "fits" else "suspected"

    def as_record(self) -> dict[str, Any]:
        return {
            "response": self.response,
            "at": self.at,
            "window": self.window,
            "max_output_tokens": self.max_output_tokens,
            "stop": self.stop,
            "input_tokens": self.input_tokens,
            "cached_input_tokens": self.cached_input_tokens,
            "output_tokens": self.output_tokens,
            "occupancy": self.occupancy,
            "remaining": self.remaining,
            "window_reached": self.window_reached,
            "output_limit_reached": self.output_limit_reached,
            "suspected_truncation": self.suspected_truncation,
            "verified": self.verified,
            "full_prompt_tokens": self.full_prompt_tokens,
            "truncation": self.truncation,
        }


@dataclass
class Request:
    """What one call sent: its messages and tools."""

    messages: list[Message]
    tools: list[ToolSpec]


@dataclass
class ObservedLlm:
    """``llm``, unchanged, with each response's context use recorded in ``records`` and each request in
    ``requests``."""

    llm: Llm
    window: int
    max_output_tokens: int
    records: list[Occupancy] = field(default_factory=list)
    requests: list[Request] = field(default_factory=list)

    def model(self) -> LlmModel:
        return self.llm.model()

    def chat(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] = (),
        max_output_tokens: int | None = None,
        response_schema: Mapping[str, Any] | None = None,
    ) -> ChatResponse:
        at = dt.datetime.now(dt.UTC).isoformat()
        self.requests.append(Request(list(messages), list(tools)))
        record = Occupancy(len(self.records) + 1, at, self.window, self.max_output_tokens, "")
        self.records.append(record)
        try:
            response = self.llm.chat(messages, tools, max_output_tokens, response_schema)
        except LlmError as error:
            record.stop = f"error: {error}"
            raise
        record.stop = response.stop.value
        record.input_tokens = response.usage.input_tokens
        record.cached_input_tokens = response.usage.cached_input_tokens
        record.output_tokens = response.usage.output_tokens
        record.suspected_truncation = _suspicion(self.records)
        return response


def _suspicion(records: Sequence[Occupancy]) -> str | None:
    """Why the latest response's prompt suggests truncation: it is smaller than the last reported prompt before it."""
    latest = records[-1]
    earlier = [r.input_tokens for r in records[:-1] if r.input_tokens is not None]
    if latest.input_tokens is None or not earlier or latest.input_tokens >= earlier[-1]:
        return None
    return f"the prompt fell from {earlier[-1]} to {latest.input_tokens} tokens while the conversation grew"


Post = Callable[[str, dict[str, Any]], tuple[int, dict[str, Any]]]


def _post(url: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=3600) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        try:
            return error.code, json.loads(error.read())
        except ValueError:
            return error.code, {}


def _exceeded(body: Mapping[str, Any]) -> int | None:
    """The full prompt size from Ollama's refusal of an oversized prompt, or ``None`` if ``body`` is not one."""
    message = body.get("error")
    if isinstance(message, str):
        try:
            message = json.loads(message)
        except ValueError:
            return None
    inner = message.get("error") if isinstance(message, dict) else None
    if isinstance(inner, dict) and inner.get("type") == "exceed_context_size_error":
        size = inner.get("n_prompt_tokens")
        return size if isinstance(size, int) else None
    return None


def verify(observed: ObservedLlm, model: str, url: str = "http://127.0.0.1:11434", post: Post = _post) -> None:
    """Send each recorded request again with ``truncate: false`` and a 1-token output, and record whether it fitted
    the window (``fits``, with Ollama's prompt count) or exceeded it (``exceeds``, with the full size)."""
    for record, request in zip(observed.records, observed.requests, strict=True):
        body: dict[str, Any] = {
            "model": model,
            "messages": _to_ollama_messages(request.messages, tool_names(request.messages)),
            "stream": False,
            "truncate": False,
            "options": {"num_ctx": observed.window, "num_predict": 1},
        }
        if request.tools:
            body["tools"] = [_tool(spec) for spec in request.tools]
        status, reply = post(f"{url}/api/chat", body)
        if status == 200:
            record.verified = "fits"
            record.full_prompt_tokens = reply.get("prompt_eval_count")
        elif (size := _exceeded(reply)) is not None:
            record.verified = "exceeds"
            record.full_prompt_tokens = size
        else:
            record.verified = f"not verified: HTTP {status} {str(reply)[:200]}"
