"""Context observability (Experiment 013), with a model client that reports given token counts and a fake server.

What is ours to test:
- every call passes through unchanged, and each response's tokens, stop reason, occupancy and remaining capacity are
  recorded, with the request it answered;
- a prompt smaller than the previous one is suspected truncation; a growing prompt is not;
- a failed call is recorded and still raised;
- verification re-sends each request with ``truncate: false``, and a refusal confirms truncation, with the full size;
  a reply that fits refutes a suspicion;
- a prompt and output that fill the window, and a response stopped at its output limit, are told apart.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import pytest

from laboratory.context import ObservedLlm, Occupancy, verify
from yada.llm import ChatResponse, LlmError, LlmModel, Message, Role, StopReason, ToolSpec, Usage

MODEL = LlmModel("fake", "fake-model", "r1", 1000, frozenset({"tools"}))
TOOL = ToolSpec("bash", "Run a command.", {"type": "object", "properties": {}})


class Reporting:
    """Replies with the given usages in turn, and keeps what it was sent."""

    def __init__(self, *usages: Usage | LlmError) -> None:
        self.usages = list(usages)
        self.seen: list[list[Message]] = []

    def model(self) -> LlmModel:
        return MODEL

    def chat(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] = (),
        max_output_tokens: int | None = None,
        response_schema: Mapping[str, Any] | None = None,
    ) -> ChatResponse:
        self.seen.append(list(messages))
        usage = self.usages.pop(0)
        if isinstance(usage, LlmError):
            raise usage
        stop = StopReason.LENGTH if usage.output_tokens == 50 else StopReason.END
        return ChatResponse(Message(Role.ASSISTANT, "ok"), stop, usage, MODEL)


def _observe(*usages: Usage | LlmError) -> tuple[ObservedLlm, Reporting]:
    inner = Reporting(*usages)
    return ObservedLlm(inner, window=1000, max_output_tokens=50), inner


def _ask(observed: ObservedLlm, times: int) -> None:
    messages = [Message.system("s"), Message.user("q")]
    for _ in range(times):
        observed.chat(messages, [TOOL])
        messages = [*messages, Message.user("more")]


def test_each_response_is_passed_through_and_recorded() -> None:
    observed, inner = _observe(Usage(100, 10, 0), Usage(300, 20, 100))
    _ask(observed, 2)
    assert len(inner.seen) == 2 and inner.seen[1][-1].content == "more"
    first, second = observed.records
    assert (first.input_tokens, first.output_tokens, first.stop) == (100, 10, "end")
    assert (second.occupancy, second.remaining, second.cached_input_tokens) == (0.3, 680, 100)
    assert [len(r.messages) for r in observed.requests] == [2, 3] and observed.requests[0].tools == [TOOL]
    assert [r.truncation for r in observed.records] == ["none", "none"]


def test_a_smaller_prompt_is_suspected_truncation() -> None:
    observed, _ = _observe(Usage(800, 10), Usage(900, 10), Usage(600, 10))
    _ask(observed, 3)
    assert [r.truncation for r in observed.records] == ["none", "none", "suspected"]
    assert "900 to 600" in (observed.records[2].suspected_truncation or "")


def test_a_failed_call_is_recorded_and_raised() -> None:
    observed, _ = _observe(Usage(100, 10), LlmError("error parsing tool call"))
    with pytest.raises(LlmError):
        _ask(observed, 2)
    assert observed.records[1].stop == "error: error parsing tool call"
    assert observed.records[1].input_tokens is None and len(observed.requests) == 2


def test_verification_confirms_or_refutes() -> None:
    observed, _ = _observe(Usage(900, 10), Usage(600, 10), Usage(700, 10))
    _ask(observed, 3)
    sent: list[dict[str, Any]] = []
    error = '{"error":{"type":"exceed_context_size_error","n_prompt_tokens":1200,"n_ctx":1000}}'
    refusal: dict[str, Any] = {"error": error}
    replies: list[tuple[int, dict[str, Any]]] = [(200, {"prompt_eval_count": 900}), (400, refusal)]
    replies.append((200, {"prompt_eval_count": 700}))

    def post(url: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        sent.append(body)
        return replies.pop(0)

    verify(observed, "fake-model", post=post)
    assert all(b["truncate"] is False and b["options"] == {"num_ctx": 1000, "num_predict": 1} for b in sent)
    assert [len(b["messages"]) for b in sent] == [2, 3, 4] and "tools" in sent[0]
    assert [r.truncation for r in observed.records] == ["none", "confirmed", "none"]
    assert observed.records[1].full_prompt_tokens == 1200


def test_a_suspicion_is_refuted_when_the_request_fitted() -> None:
    observed, _ = _observe(Usage(900, 10), Usage(600, 10))
    _ask(observed, 2)
    verify(observed, "fake-model", post=lambda url, body: (200, {"prompt_eval_count": 600}))
    assert observed.records[1].truncation == "refuted"


def test_an_unexpected_reply_is_not_verified() -> None:
    observed, _ = _observe(Usage(100, 10))
    _ask(observed, 1)
    verify(observed, "fake-model", post=lambda url, body: (500, {"error": "boom"}))
    assert (observed.records[0].verified or "").startswith("not verified: HTTP 500")
    assert observed.records[0].truncation == "none"


def test_the_window_and_the_output_limit_are_told_apart() -> None:
    full = Occupancy(1, "t", 1000, 50, "length", input_tokens=970, output_tokens=30)
    capped = Occupancy(2, "t", 1000, 50, "length", input_tokens=100, output_tokens=50)
    assert (full.window_reached, full.output_limit_reached) == (True, False)
    assert (capped.window_reached, capped.output_limit_reached) == (False, True)
