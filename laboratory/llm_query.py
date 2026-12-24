"""The ``llm_query`` broker (Experiment 015): the harness side of programmatic model invocation.

Code in the session's Python kernel calls ``llm_query(prompt)``. The kernel sends the prompt over its channel, and
``Session.execute_python`` hands it to a ``Broker``, which answers with a reply frame. The container never reaches the
model or any network itself.

**Each call:**
- The prompt goes to the same Ollama model the investigator uses, at the same window (``num_ctx``, so the model is
  not reloaded) and output limit, as one user message, with no system prompt, no tools and no memory of earlier calls.
- It is sent with ``truncate: false``, so an over-long prompt is refused (``context_exceeded``, with its size)
  instead of being shortened silently.
- The reply's content is returned; the model's reasoning is recorded, not returned.

**Limits:** ``call_timeout`` seconds per call (or less, if the execution's time runs out first), and ``max_calls``
per session (``budget_exhausted`` afterwards, without contacting the model).

**Records:** every call is recorded as a ``SubCall`` in ``records``, including the full prompt and reply. Each call is
tagged with the investigator response and the ``python`` execution that made it, which the caller sets in ``origin``.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol

from laboratory.context import _exceeded

Post = Callable[[str, dict[str, Any], float], tuple[int, dict[str, Any]]]


def _post(url: str, body: dict[str, Any], timeout: float) -> tuple[int, dict[str, Any]]:
    request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        try:
            return error.code, json.loads(error.read())
        except ValueError:
            return error.code, {}


@dataclass
class SubCall:
    """One ``llm_query`` call."""

    number: int  # 1-based, over the session
    at: str  # when it was received (UTC, ISO 8601)
    response: int | None  # the investigator response whose python call made it
    execution: int | None  # the python execution (1-based, over the session) that made it
    prompt: str
    prompt_chars: int
    prompt_sha256: str
    outcome: str  # "ok", "context_exceeded", "timeout", "budget_exhausted" or "model_error"
    reply: str | None = None
    reasoning: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    full_prompt_tokens: int | None = None  # when refused: the prompt's size as Ollama (or OpenAI's count) counted it
    seconds: float = 0.0
    message: str | None = None
    # OpenAI only (Experiment 018, ``laboratory.openai_lab``); None for Ollama
    cached_input_tokens: int | None = None
    reasoning_tokens: int | None = None
    cost_usd: float | None = None
    snapshot: str | None = None  # the model snapshot that answered

    def as_record(self, prompt: bool = True) -> dict[str, Any]:
        record = asdict(self)
        if not prompt:
            record.pop("prompt")
            record.pop("reply")
            record.pop("reasoning")
        return record


class QueryBroker(Protocol):
    """What answers ``llm_query`` calls: ``Broker`` (Ollama) or ``laboratory.openai_lab.OpenAiBroker`` (OpenAI)."""

    records: list[SubCall]
    origin: tuple[int | None, int | None]

    def __call__(self, prompt: str, remaining: float) -> dict[str, Any]: ...


@dataclass
class Broker:
    """Answers ``llm_query`` calls with ``model`` on the Ollama server at ``url``."""

    model: str
    window: int
    max_output_tokens: int
    url: str = "http://127.0.0.1:11434"
    call_timeout: float = 3600.0  # validated 2026-12-23 (exp-015/call-timing.json)
    max_calls: int = 400
    options: dict[str, Any] = field(default_factory=dict)  # sampling options from the profile, if any
    post: Post = _post
    records: list[SubCall] = field(default_factory=list)
    origin: tuple[int | None, int | None] = (None, None)  # (investigator response, python execution)

    def __call__(self, prompt: str, remaining: float) -> dict[str, Any]:
        """The reply frame for one call, given the seconds left in the execution."""
        call = SubCall(
            len(self.records) + 1, dt.datetime.now(dt.UTC).isoformat(), *self.origin,
            prompt, len(prompt), hashlib.sha256(prompt.encode()).hexdigest(), "ok",
        )  # fmt: skip
        self.records.append(call)
        if sum(1 for r in self.records if r.outcome != "budget_exhausted") > self.max_calls:
            return self._error(call, "budget_exhausted", f"the session's {self.max_calls} llm_query calls are used up")
        timeout = min(self.call_timeout, remaining)
        if timeout <= 0:
            return self._error(call, "timeout", "no time is left in this python execution for an llm_query call")
        body = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "truncate": False,
            "options": {"num_ctx": self.window, "num_predict": self.max_output_tokens, **self.options},
        }
        started = time.monotonic()
        try:
            status, reply = self.post(f"{self.url}/api/chat", body, timeout)
        except TimeoutError:
            call.seconds = time.monotonic() - started
            return self._error(call, "timeout", f"the model did not reply within {timeout:.0f} seconds")
        except (urllib.error.URLError, OSError) as error:
            call.seconds = time.monotonic() - started
            return self._error(call, "model_error", f"the model could not be reached: {error}")
        call.seconds = time.monotonic() - started
        if status == 200:
            message = reply.get("message") or {}
            call.reply = message.get("content") or ""
            call.reasoning = message.get("thinking") or None
            call.input_tokens = reply.get("prompt_eval_count")
            call.output_tokens = reply.get("eval_count")
            return {"type": "llm_reply", "text": call.reply}
        if (size := _exceeded(reply)) is not None:
            call.full_prompt_tokens = size
            return self._error(
                call, "context_exceeded",
                f"the prompt is {size} tokens; the model's context window is {self.window} tokens",
            )  # fmt: skip
        return self._error(call, "model_error", f"the model returned an error (HTTP {status}): {str(reply)[:300]}")

    @staticmethod
    def _error(call: SubCall, kind: str, message: str) -> dict[str, Any]:
        call.outcome, call.message = kind, message
        return {"type": "llm_error", "kind": kind, "message": message}
