"""OpenAI models in the investigator laboratory (Experiment 018): context limits enforced before each request, a cost
ledger with a run-level spending ceiling, and ``llm_query`` answered by the same model.

Production YADA is not changed: this module builds on its Responses client (``yada.providers.llm.openai_responses``)
by subclassing it here.

**The context window, before each request (``GuardedResponsesLlm``).**
- The local models ran with a 262,144-token window (Ollama's ``num_ctx``). The OpenAI models accept far more (about
  1,050,000), so the window is enforced here, before anything is sent.
- Each request's input is counted first, as OpenAI will count it:
  - **Primary:** OpenAI's input-token count (``POST /responses/input_tokens``), with exactly the input items, tools
    and reasoning setting of the request that follows.
  - **Fallback:** if that count fails (any error), an estimate with the o200k tokenizer over the same request,
    plus a safety margin (``ESTIMATE_MARGIN``). It is used only if ``fallback`` allows, and is recorded as an
    estimate.
- **Over the window:** a prompt longer than the window is refused with ``ContextWindowExceeded`` (an ``LlmError``),
  and nothing is sent. Ollama refuses an over-long ``llm_query`` prompt (``truncate: false``) in the same way.
- **The output limit:** a prompt within the window gets an output limit of ``min(the call's limit, window - prompt)``.
  So prompt and output together never exceed the window, as with Ollama, whose generation stops when ``num_ctx`` is
  full.
- **Records:** every count (``counts``) with its method, the limit applied and, after the reply, the input tokens
  OpenAI billed.

**Cost (``Ledger``).**
- Every OpenAI response, root or ``llm_query``, is charged at the pinned prices (USD per million tokens):
  - input at the input price, less the cached part, which is charged at the cached price;
  - output, reasoning included, at the output price.
- Each charge is appended to ``ledger.jsonl``, so the total survives a resumed run.
- **The ceiling:** before every request, ``check()`` raises ``SpendingCeilingReached`` once the run's total has
  reached it. The total can therefore pass the ceiling by at most the cost of the requests already in flight (one
  root call, or one sub-call).

**The root model (``CostedLlm``):** checks the ceiling before each call, and charges each response.

**``llm_query`` (``OpenAiBroker``):** the same interface and records as ``laboratory.llm_query.Broker``.
- **Each call:** the same model and profile (reasoning effort, window, output limit), as one user message, with no
  system prompt, no tools and no memory.
- **Limits:** ``call_timeout`` (or the seconds left in the execution, if fewer) and ``max_calls`` per session.
- **Outcomes:**
  - ``context_exceeded``: refused before sending, with the counted size;
  - ``spending_ceiling``;
  - ``timeout``, ``budget_exhausted`` and ``model_error``, as with Ollama.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from laboratory.llm_query import SubCall
from yada.llm import ChatResponse, Llm, LlmError, LlmModel, Message, Role, ToolSpec, tool_names
from yada.model_profile import ModelProfile
from yada.providers.llm.openai_compatible import DEFAULT_URL
from yada.providers.llm.openai_responses import OpenAiResponsesLlm, _tool

ESTIMATE_MARGIN = 0.05  # the fallback estimate is raised by 5% and 256 tokens before it is compared with the window
ESTIMATE_FIXED = 256


class ContextWindowExceeded(LlmError):
    """A request's prompt is longer than the window; it was not sent."""

    def __init__(self, tokens: int, window: int, method: str) -> None:
        super().__init__(f"the prompt is {tokens} tokens; the model's context window is {window} tokens")
        self.tokens, self.window, self.method = tokens, window, method


class SpendingCeilingReached(LlmError):
    """The run's spending ceiling has been reached; no further request is sent."""


# --- counting -------------------------------------------------------------------------------------


def estimate_tokens(body: Mapping[str, Any]) -> int:
    """The fallback: the o200k token count of the request's input and tools as JSON, raised by the margin. An
    overestimate by design (JSON punctuation costs tokens the model's own format may not)."""
    import tiktoken

    encoding = tiktoken.get_encoding("o200k_base")
    text = json.dumps({"input": body.get("input", []), "tools": body.get("tools", [])}, ensure_ascii=False)
    return int(len(encoding.encode(text)) * (1 + ESTIMATE_MARGIN)) + ESTIMATE_FIXED


@dataclass
class Count:
    """One request's count, before it was sent."""

    number: int
    at: str
    method: str  # "input_tokens" (OpenAI's count) or "estimate" (the fallback)
    tokens: int
    window: int
    output_limit: int | None  # the output limit applied; None if refused
    refused: bool
    billed_input_tokens: int | None = None  # after the reply: what OpenAI reported
    error: str | None = None  # why OpenAI's count failed, if the estimate was used


class GuardedResponsesLlm(OpenAiResponsesLlm):
    """OpenAI's Responses client with the window enforced before each request (see the module's docstring)."""

    def __init__(self, model: str, *, window: int, fallback: bool = True, **options: Any) -> None:
        super().__init__(model, context_tokens=window, **options)
        self.window = window
        self.fallback = fallback
        self.counts: list[Count] = []
        self.last_usage: dict[str, Any] | None = None  # the latest response's usage, as reported

    @classmethod
    def for_profile(cls, profile: ModelProfile, api_key: str | None, **overrides: Any) -> GuardedResponsesLlm:
        options: dict[str, Any] = {
            "url": str(profile.url) if profile.url is not None else DEFAULT_URL,
            "api_key": api_key,
            "revision": profile.revision,
            "max_output_tokens": profile.max_output_tokens,
            "temperature": profile.temperature,
            "timeout": profile.timeout_seconds,
            "reasoning_effort": profile.reasoning_effort,
            "max_retries": profile.max_retries,
        }
        return cls(profile.name, window=profile.context_window, **(options | overrides))

    def count_body(self, messages: Sequence[Message], tools: Sequence[ToolSpec]) -> dict[str, Any]:
        """The input-token count request for this call: the same input items, tools and reasoning as the request."""
        names = tool_names(messages)
        body: dict[str, Any] = {
            "model": self._name,
            "input": [item for message in messages for item in self._items(message, names)],
        }
        if tools:
            body["tools"] = [_tool(spec) for spec in tools]
        if self._reasoning_effort is not None:
            body["reasoning"] = {"effort": self._reasoning_effort.value}
        return body

    def count(self, messages: Sequence[Message], tools: Sequence[ToolSpec]) -> tuple[int, str, str | None]:
        """The prompt's tokens, how they were counted, and why OpenAI's count failed (if it did)."""
        body = self.count_body(messages, tools)
        try:
            reply = self._retrying("POST", "/responses/input_tokens", body)
            tokens = reply.get("input_tokens") if isinstance(reply, dict) else None
            if not isinstance(tokens, int) or tokens < 0:
                raise ValueError(f"no input_tokens in the count reply: {str(reply)[:200]}")
            return tokens, "input_tokens", None
        except Exception as error:  # any failure of the count: the estimate, if allowed
            if not self.fallback:
                raise LlmError(f"the prompt could not be counted before sending: {error}") from error
            return estimate_tokens(body), "estimate", f"{type(error).__name__}: {str(error)[:200]}"

    def chat(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] = (),
        max_output_tokens: int | None = None,
        response_schema: Mapping[str, Any] | None = None,
    ) -> ChatResponse:
        tokens, method, error = self.count(messages, tools)
        record = Count(
            len(self.counts) + 1,
            dt.datetime.now(dt.UTC).isoformat(),
            method,
            tokens,
            self.window,
            None,
            refused=tokens > self.window,
            error=error,
        )
        self.counts.append(record)
        if record.refused:
            raise ContextWindowExceeded(tokens, self.window, method)
        requested = self._max_output_tokens if max_output_tokens is None else max_output_tokens
        limit = min(requested, self.window - tokens)
        if limit < 1:  # the prompt fills the window exactly: nothing can be generated
            record.refused = True
            raise ContextWindowExceeded(tokens, self.window, method)
        record.output_limit = limit
        response = super().chat(messages, tools, limit, response_schema)
        record.billed_input_tokens = response.usage.input_tokens
        return response

    def _responded(self, response: Any, listed: Mapping[str, Any] | None) -> ChatResponse:
        """The parent's reading of the response, with the usage kept as OpenAI reported it (``last_usage``)."""
        usage = response.get("usage") if isinstance(response, dict) else None
        self.last_usage = dict(usage) if isinstance(usage, dict) else None
        return super()._responded(response, listed)


# --- cost -----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Price:
    """USD per million tokens."""

    input: float
    cached: float
    output: float
    cache_write_30m: float | None = None  # cache writes, by retention, where the price list gives them
    cache_write_12h: float | None = None

    @property
    def cache_write_highest(self) -> float:
        """The rate for a cache write that cannot be placed: the highest listed (or the input rate)."""
        return max(r for r in (self.cache_write_30m, self.cache_write_12h, self.input) if r is not None)


@dataclass(frozen=True)
class CacheWrites:
    """The cache-write tokens a response reports (``usage.input_tokens_details``), by retention."""

    total: int = 0
    ttl_30m: int = 0
    ttl_12h: int = 0

    @classmethod
    def from_usage(cls, usage: Mapping[str, Any] | None) -> CacheWrites:
        details = (usage or {}).get("input_tokens_details") or {}
        by_ttl = details.get("cache_write_tokens_details") or {}

        def number(value: Any) -> int:
            return value if isinstance(value, int) and value > 0 else 0

        return cls(
            number(details.get("cache_write_tokens")),
            number(by_ttl.get("ttl_30m_tokens")),
            number(by_ttl.get("ttl_12h_tokens")),
        )


def load_prices(path: Path) -> dict[str, Price]:
    """``{model: Price}`` from a price file: ``{"read_at": ..., "source": ..., "models": {name: {input, cached,
    output}}}``."""
    data = json.loads(path.read_text(encoding="utf-8"))

    def rate(p: Mapping[str, Any], key: str) -> float | None:
        return float(p[key]) if p.get(key) is not None else None

    return {
        name: Price(
            float(p["input"]),
            float(p["cached"]),
            float(p["output"]),
            rate(p, "cache_write_30m"),
            rate(p, "cache_write_12h"),
        )
        for name, p in data["models"].items()
    }


def cost_of(
    price: Price, input_tokens: int, cached_tokens: int, output_tokens: int, writes: CacheWrites | None = None
) -> float:
    """The cost of one response, in USD.

    Cache writes are taken as part of the input (they are reported under ``input_tokens_details``, like cached
    tokens). They are charged at their retention's rate, and any write not placed in a listed retention at the highest
    listed rate. The rest of the uncached input is charged at the input rate."""
    cached = min(cached_tokens, input_tokens)
    writes = writes or CacheWrites()
    written = min(max(writes.total, writes.ttl_30m + writes.ttl_12h), input_tokens - cached)
    ttl_30m = min(writes.ttl_30m, written)
    ttl_12h = min(writes.ttl_12h, written - ttl_30m)
    unplaced = written - ttl_30m - ttl_12h
    write_cost = (
        ttl_30m * (price.cache_write_30m if price.cache_write_30m is not None else price.cache_write_highest)
        + ttl_12h * (price.cache_write_12h if price.cache_write_12h is not None else price.cache_write_highest)
        + unplaced * price.cache_write_highest
    )
    plain = input_tokens - cached - written
    return (plain * price.input + cached * price.cached + write_cost + output_tokens * price.output) / 1e6


@dataclass
class Ledger:
    """Every OpenAI response's cost, appended to ``path`` (JSON lines), with the run's spending ceiling."""

    prices: Mapping[str, Price]
    path: Path
    ceiling: float
    session: str | None = None  # the session now running, written with each charge
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @property
    def total(self) -> float:
        if not self.path.exists():
            return 0.0
        return sum(float(json.loads(line)["cost_usd"]) for line in self.path.read_text(encoding="utf-8").splitlines())

    def session_total(self, session: str) -> float:
        if not self.path.exists():
            return 0.0
        lines = [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines()]
        return sum(float(e["cost_usd"]) for e in lines if e["session"] == session)

    def check(self) -> None:
        """Raise ``SpendingCeilingReached`` if the run's total has reached the ceiling."""
        total = self.total
        if total >= self.ceiling:
            raise SpendingCeilingReached(
                f"the run's spending ceiling of ${self.ceiling:.2f} was reached (spent ${total:.4f})"
            )

    def charge(
        self, kind: str, model: str, response: ChatResponse, raw_usage: Mapping[str, Any] | None = None
    ) -> dict[str, Any]:
        """Record one response (``kind``: "root" or "llm_query"), with the usage as OpenAI reported it (for cache
        writes, which YADA's ``Usage`` does not carry), and return the entry."""
        if model not in self.prices:
            raise LlmError(f"no price for {model!r}: the price file must list every model run")
        usage = response.usage
        reasoning = response.model.properties.get("reasoning_tokens")
        tokens = (usage.input_tokens or 0, usage.cached_input_tokens or 0, usage.output_tokens or 0)
        writes = CacheWrites.from_usage(raw_usage)
        entry: dict[str, Any] = {
            "at": dt.datetime.now(dt.UTC).isoformat(),
            "session": self.session,
            "kind": kind,
            "model": model,
            "snapshot": response.model.revision,
            "input_tokens": tokens[0],
            "cached_input_tokens": tokens[1],
            "output_tokens": tokens[2],
            "reasoning_tokens": int(reasoning) if reasoning is not None else None,
            "cache_write_tokens": writes.total,
            "cache_write_ttl": {"30m": writes.ttl_30m, "12h": writes.ttl_12h},
            "usage_reported": dict(raw_usage) if raw_usage is not None else None,
            "cost_usd": cost_of(self.prices[model], *tokens, writes),
        }
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as log:
                log.write(json.dumps(entry) + "\n")
        return entry


@dataclass
class CostedLlm:
    """``llm``, unchanged, with the ceiling checked before each call and each response charged to ``ledger``."""

    llm: Llm
    ledger: Ledger
    model_name: str

    def model(self) -> LlmModel:
        return self.llm.model()

    def chat(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] = (),
        max_output_tokens: int | None = None,
        response_schema: Mapping[str, Any] | None = None,
    ) -> ChatResponse:
        self.ledger.check()
        response = self.llm.chat(messages, tools, max_output_tokens, response_schema)
        self.ledger.charge("root", self.model_name, response, getattr(self.llm, "last_usage", None))
        return response


# --- llm_query ------------------------------------------------------------------------------------


Client = Callable[[float], GuardedResponsesLlm]
"""Makes the sub-model's client for one call, given its timeout in seconds."""


@dataclass
class OpenAiBroker:
    """Answers ``llm_query`` calls with the same OpenAI model (see the module's docstring). The interface and records
    are ``laboratory.llm_query.Broker``'s."""

    model: str
    client: Client
    ledger: Ledger
    call_timeout: float = 3600.0
    max_calls: int = 400
    records: list[SubCall] = field(default_factory=list)
    counts: list[Count] = field(default_factory=list)
    origin: tuple[int | None, int | None] = (None, None)  # (investigator response, python execution)

    def __call__(self, prompt: str, remaining: float) -> dict[str, Any]:
        """The reply frame for one call, given the seconds left in the execution."""
        call = SubCall(
            len(self.records) + 1,
            dt.datetime.now(dt.UTC).isoformat(),
            *self.origin,
            prompt,
            len(prompt),
            hashlib.sha256(prompt.encode()).hexdigest(),
            "ok",
        )
        self.records.append(call)
        if sum(1 for r in self.records if r.outcome != "budget_exhausted") > self.max_calls:
            return _error(call, "budget_exhausted", f"the session's {self.max_calls} llm_query calls are used up")
        timeout = min(self.call_timeout, remaining)
        if timeout <= 0:
            return _error(call, "timeout", "no time is left in this python execution for an llm_query call")
        try:
            self.ledger.check()
        except SpendingCeilingReached as error:
            return _error(call, "spending_ceiling", str(error))
        llm = self.client(timeout)
        started = time.monotonic()
        try:
            response = llm.chat([Message(Role.USER, prompt)])
        except ContextWindowExceeded as error:
            call.seconds = time.monotonic() - started
            call.full_prompt_tokens = error.tokens
            return _error(call, "context_exceeded", str(error))
        except LlmError as error:
            call.seconds = time.monotonic() - started
            kind = "timeout" if "did not answer within" in str(error) else "model_error"
            return _error(call, kind, f"the model returned an error: {str(error)[:300]}")
        finally:
            self.counts.extend(llm.counts)
        call.seconds = time.monotonic() - started
        entry = self.ledger.charge("llm_query", self.model, response, llm.last_usage)
        call.reply = response.message.content
        call.reasoning = response.message.reasoning or None
        call.input_tokens = response.usage.input_tokens
        call.output_tokens = response.usage.output_tokens
        call.cached_input_tokens = response.usage.cached_input_tokens
        call.reasoning_tokens = entry["reasoning_tokens"]
        call.cost_usd = entry["cost_usd"]
        call.snapshot = response.model.revision
        return {"type": "llm_reply", "text": call.reply}


def _error(call: SubCall, kind: str, message: str) -> dict[str, Any]:
    call.outcome, call.message = kind, message
    return {"type": "llm_error", "kind": kind, "message": message}
