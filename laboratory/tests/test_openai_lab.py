"""Experiment 018's OpenAI support in the laboratory (``laboratory/openai_lab.py``), offline: a fake transport stands
in for OpenAI, and no request leaves the machine.

What is ours, and tested here:
- the window enforced before each request, and the output limit within it;
- the count's fallback;
- the ledger and its ceiling;
- the costed root client;
- the ``llm_query`` broker's outcomes and records.

The Responses client itself (production YADA) has its own tests.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from laboratory.llm_query import SubCall
from laboratory.openai_lab import (
    CacheWrites,
    ContextWindowExceeded,
    CostedLlm,
    GuardedResponsesLlm,
    Ledger,
    OpenAiBroker,
    Price,
    SpendingCeilingReached,
    cost_of,
    estimate_tokens,
    load_prices,
)
from yada.llm import LlmError, Message, Role, ToolSpec
from yada.providers.llm.openai_compatible import ApiRequestError, ApiUnreachableError
from yada.settings import LlmReasoningEffort

WINDOW, OUTPUT = 262_144, 16_384
BASH = ToolSpec("bash", "Run a command.", {"type": "object", "properties": {"command": {"type": "string"}}})
PRICES = {"gpt-6.2-sol": Price(2.0, 0.1, 10.0), "gpt-6-luna": Price(0.1, 0.01, 0.5)}


class FakeOpenAi:
    """Answers the client's requests: the model listing, input-token counts (``count``, or an error) and responses
    (each with ``usage``), recording every request."""

    def __init__(
        self,
        count: int | Exception = 1000,
        usage: tuple[int, int, int] = (1000, 50, 400),
        reasoning_tokens: int = 30,
        text: str = "an answer",
    ) -> None:
        self.count, self.usage, self.reasoning_tokens, self.text = count, usage, reasoning_tokens, text
        self.requests: list[tuple[str, str, Any]] = []

    def __call__(self, method: str, path: str, body: Mapping[str, Any] | None) -> Any:
        self.requests.append((method, path, json.loads(json.dumps(body)) if body is not None else None))
        if path == "/models":
            return {"data": [{"id": "gpt-6.2-sol"}, {"id": "gpt-6-luna"}]}
        if path == "/responses/input_tokens":
            if isinstance(self.count, Exception):
                raise self.count
            return {"object": "response.input_tokens", "input_tokens": self.count}
        if path == "/responses":
            inp, out, cached = self.usage
            return {
                "status": "completed",
                "model": "gpt-6.2-sol-2026-11-01",
                "output": [
                    {"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "e"},
                    {"type": "message", "content": [{"type": "output_text", "text": self.text}]},
                ],
                "usage": {
                    "input_tokens": inp,
                    "output_tokens": out,
                    "input_tokens_details": {"cached_tokens": cached},
                    "output_tokens_details": {"reasoning_tokens": self.reasoning_tokens},
                },
            }
        raise AssertionError(f"unexpected request {method} {path}")

    def paths(self) -> list[str]:
        return [path for _, path, _ in self.requests if path != "/models"]

    def sent(self) -> list[dict[str, Any]]:
        return [body for _, path, body in self.requests if path == "/responses"]


def client(fake: FakeOpenAi, **options: Any) -> GuardedResponsesLlm:
    return GuardedResponsesLlm(
        "gpt-6.2-sol",
        window=WINDOW,
        max_output_tokens=OUTPUT,
        transport=fake,
        reasoning_effort=LlmReasoningEffort.HIGH,
        sleep=lambda s: None,
        **options,
    )


CONVERSATION = [Message(Role.SYSTEM, "instructions"), Message(Role.USER, "the question")]


# --- the window, before each request -------------------------------------------------------------


def test_each_request_is_counted_first_with_exactly_its_input_tools_and_reasoning() -> None:
    fake = FakeOpenAi(count=5000)
    llm = client(fake)
    llm.chat(CONVERSATION, [BASH])
    assert fake.paths() == ["/responses/input_tokens", "/responses"]
    count_body = next(b for _, p, b in fake.requests if p == "/responses/input_tokens")
    request = fake.sent()[0]
    assert count_body["input"] == request["input"] and count_body["tools"] == request["tools"]
    assert count_body["model"] == "gpt-6.2-sol" and count_body["reasoning"] == {"effort": "high"}
    assert llm.counts[0].method == "input_tokens" and llm.counts[0].tokens == 5000
    assert llm.counts[0].billed_input_tokens == 1000  # what OpenAI reported for the reply


def test_a_prompt_over_the_window_is_refused_and_nothing_is_sent() -> None:
    fake = FakeOpenAi(count=WINDOW + 1)
    llm = client(fake)
    with pytest.raises(ContextWindowExceeded, match=f"the prompt is {WINDOW + 1} tokens; .* {WINDOW} tokens"):
        llm.chat(CONVERSATION, [BASH])
    assert fake.sent() == [] and llm.counts[0].refused and llm.counts[0].output_limit is None


def test_a_prompt_that_fills_the_window_exactly_is_refused() -> None:
    fake = FakeOpenAi(count=WINDOW)
    with pytest.raises(ContextWindowExceeded):
        client(fake).chat(CONVERSATION)
    assert fake.sent() == []


def test_the_output_limit_keeps_prompt_and_output_within_the_window() -> None:
    near = FakeOpenAi(count=WINDOW - 100)
    llm = client(near)
    llm.chat(CONVERSATION)
    assert near.sent()[0]["max_output_tokens"] == 100 and llm.counts[0].output_limit == 100
    roomy = FakeOpenAi(count=10_000)
    client(roomy).chat(CONVERSATION)
    assert roomy.sent()[0]["max_output_tokens"] == OUTPUT
    asked = FakeOpenAi(count=10_000)
    client(asked).chat(CONVERSATION, max_output_tokens=500)  # a call's own lower limit is kept
    assert asked.sent()[0]["max_output_tokens"] == 500


def test_a_failed_count_falls_back_to_an_overestimate_and_is_recorded() -> None:
    fake = FakeOpenAi(count=ApiRequestError(404, "not found"))
    llm = client(fake)
    llm.chat(CONVERSATION, [BASH])
    count = llm.counts[0]
    assert count.method == "estimate" and "ApiRequestError" in (count.error or "")
    assert count.tokens > 0 and fake.sent()  # the request went ahead, within the window by the estimate


def test_without_the_fallback_a_failed_count_stops_the_call_unsent() -> None:
    fake = FakeOpenAi(count=ApiRequestError(404, "not found"))
    with pytest.raises(LlmError, match="could not be counted before sending"):
        client(fake, fallback=False).chat(CONVERSATION)
    assert fake.sent() == []


def test_the_estimate_is_never_below_the_plain_token_count() -> None:
    import tiktoken

    body = {"input": [{"role": "user", "content": "word " * 2000}], "tools": []}
    plain = len(tiktoken.get_encoding("o200k_base").encode(json.dumps(body)))
    assert estimate_tokens(body) > plain


def test_an_estimate_over_the_window_is_refused_too() -> None:
    fake = FakeOpenAi(count=ApiRequestError(503, "down"))
    huge = [Message(Role.USER, "token " * 300_000)]
    with pytest.raises(ContextWindowExceeded):
        client(fake, max_retries=0).chat(huge)
    assert fake.sent() == []


# --- cost ------------------------------------------------------------------------------------------


def test_cost_charges_cached_input_at_the_cached_price_and_reasoning_as_output() -> None:
    sol = PRICES["gpt-6.2-sol"]
    assert cost_of(sol, 1_000_000, 0, 0) == pytest.approx(2.0)
    assert cost_of(sol, 1_000_000, 400_000, 100_000) == pytest.approx(0.6 * 2.0 + 0.4 * 0.1 + 0.1 * 10.0)
    assert cost_of(sol, 100, 500, 0) == pytest.approx(100 * 0.1 / 1e6)  # cached never exceeds the input


def test_the_ledger_appends_each_charge_and_totals_survive_a_new_ledger(tmp_path: Path) -> None:
    path = tmp_path / "ledger.jsonl"
    fake = FakeOpenAi(usage=(1_000_000, 100_000, 400_000))
    response = client(fake).chat(CONVERSATION)
    ledger = Ledger(PRICES, path, ceiling=25.0, session="S3--gpt-6.2-sol--C")
    entry = ledger.charge("root", "gpt-6.2-sol", response)
    assert entry["cost_usd"] == pytest.approx(0.6 * 2.0 + 0.4 * 0.1 + 0.1 * 10.0)
    assert entry["snapshot"] == "gpt-6.2-sol-2026-11-01" and entry["reasoning_tokens"] == 30
    ledger.session = "S3--gpt-6-luna--C"
    ledger.charge("llm_query", "gpt-6.2-sol", response)
    resumed = Ledger(PRICES, path, ceiling=25.0)
    assert resumed.total == pytest.approx(2 * entry["cost_usd"])
    assert resumed.session_total("S3--gpt-6.2-sol--C") == pytest.approx(entry["cost_usd"])


def test_the_ceiling_stops_requests_once_reached(tmp_path: Path) -> None:
    fake = FakeOpenAi(usage=(1_000_000, 100_000, 0))  # $3.00 a response
    ledger = Ledger(PRICES, tmp_path / "ledger.jsonl", ceiling=5.0)
    llm = CostedLlm(client(fake), ledger, "gpt-6.2-sol")
    llm.chat(CONVERSATION)
    llm.chat(CONVERSATION)  # $3.00 spent, under the ceiling: sent, and the total passes it by this one response
    with pytest.raises(SpendingCeilingReached, match=r"ceiling of \$5.00 was reached"):
        llm.chat(CONVERSATION)
    assert len(fake.sent()) == 2 and ledger.total == pytest.approx(6.0)


def test_a_model_without_a_price_is_not_run_unaccounted(tmp_path: Path) -> None:
    response = client(FakeOpenAi()).chat(CONVERSATION)
    with pytest.raises(LlmError, match="no price for 'gpt-unknown'"):
        Ledger(PRICES, tmp_path / "l.jsonl", 25.0).charge("root", "gpt-unknown", response)


def test_the_price_file_is_read(tmp_path: Path) -> None:
    path = tmp_path / "prices.json"
    path.write_text(json.dumps({"read_at": "x", "models": {"m": {"input": 1, "cached": 0.1, "output": 4}}}))
    assert load_prices(path) == {"m": Price(1.0, 0.1, 4.0)}


# --- llm_query ------------------------------------------------------------------------------------


def broker(fake: FakeOpenAi, tmp_path: Path, ceiling: float = 25.0, **options: Any) -> OpenAiBroker:
    timeouts: list[float] = []

    def make(timeout: float) -> GuardedResponsesLlm:
        timeouts.append(timeout)
        return client(fake, timeout=timeout)

    made = OpenAiBroker("gpt-6.2-sol", make, Ledger(PRICES, tmp_path / "ledger.jsonl", ceiling), **options)
    made.timeouts = timeouts  # type: ignore[attr-defined]
    return made


def test_a_query_is_one_user_message_with_no_system_prompt_or_tools(tmp_path: Path) -> None:
    fake = FakeOpenAi(text="sub-reply", usage=(2000, 80, 1000))
    answer = broker(fake, tmp_path)
    answer.origin = (3, 2)
    assert answer("summarise this", remaining=5000.0) == {"type": "llm_reply", "text": "sub-reply"}
    sent = fake.sent()[0]
    assert sent["input"] == [{"role": "user", "content": "summarise this"}] and "tools" not in sent
    assert sent["reasoning"]["effort"] == "high" and sent["max_output_tokens"] == OUTPUT
    call = answer.records[0]
    assert (call.outcome, call.response, call.execution, call.reply) == ("ok", 3, 2, "sub-reply")
    assert (call.input_tokens, call.cached_input_tokens, call.output_tokens, call.reasoning_tokens) == (
        2000,
        1000,
        80,
        30,
    )
    assert call.cost_usd == pytest.approx((1000 * 2.0 + 1000 * 0.1 + 80 * 10.0) / 1e6)
    assert call.snapshot == "gpt-6.2-sol-2026-11-01" and answer.counts[0].method == "input_tokens"


def test_a_query_over_the_window_is_refused_before_sending(tmp_path: Path) -> None:
    fake = FakeOpenAi(count=WINDOW + 5)
    answer = broker(fake, tmp_path)
    reply = answer("x" * 10, remaining=5000.0)
    assert reply["type"] == "llm_error" and reply["kind"] == "context_exceeded"
    assert answer.records[0].full_prompt_tokens == WINDOW + 5 and fake.sent() == []


def test_a_query_gets_the_seconds_left_when_fewer_than_its_limit(tmp_path: Path) -> None:
    answer = broker(FakeOpenAi(), tmp_path)
    answer("a", remaining=120.0)
    answer("b", remaining=99_999.0)
    assert answer.timeouts == [120.0, 3600.0]  # type: ignore[attr-defined]
    none_left = answer("c", remaining=0.0)
    assert none_left["kind"] == "timeout"


def test_queries_stop_at_the_call_budget_and_at_the_ceiling(tmp_path: Path) -> None:
    answer = broker(FakeOpenAi(), tmp_path, max_calls=2)
    assert [answer(str(n), remaining=60.0)["type"] for n in range(3)] == ["llm_reply", "llm_reply", "llm_error"]
    assert answer.records[-1].outcome == "budget_exhausted"
    pricey = broker(FakeOpenAi(usage=(5_000_000, 0, 0)), tmp_path / "other", ceiling=5.0)  # $10 a call
    assert pricey("a", remaining=60.0)["type"] == "llm_reply"
    stopped = pricey("b", remaining=60.0)
    assert stopped["kind"] == "spending_ceiling" and len(pricey.records) == 2


@pytest.mark.parametrize(
    ("error", "kind"),
    [
        (ApiRequestError(400, "bad request"), "model_error"),
        (ApiUnreachableError("https://api.openai.com/v1 did not answer within 60 seconds"), "timeout"),
    ],
)
def test_a_model_error_and_a_timeout_come_back_as_errors(tmp_path: Path, error: Exception, kind: str) -> None:
    fake = FakeOpenAi()

    def failing(method: str, path: str, body: Any) -> Any:
        if path == "/responses":
            raise error
        return fake(method, path, body)

    def make(timeout: float) -> GuardedResponsesLlm:
        return GuardedResponsesLlm(
            "gpt-6.2-sol",
            window=WINDOW,
            max_output_tokens=OUTPUT,
            transport=failing,
            max_retries=0,
            sleep=lambda s: None,
        )

    answer = OpenAiBroker("gpt-6.2-sol", make, Ledger(PRICES, tmp_path / "l.jsonl", 25.0))
    reply = answer("a", remaining=60.0)
    assert reply["type"] == "llm_error" and reply["kind"] == kind, reply
    assert answer.records[0].cost_usd is None  # nothing billed is charged


def test_ollama_subcall_records_are_unchanged_apart_from_the_new_empty_fields() -> None:
    record = SubCall(1, "t", None, None, "p", 1, "h", "ok").as_record(prompt=False)
    assert {k: record[k] for k in ("cached_input_tokens", "reasoning_tokens", "cost_usd", "snapshot")} == dict.fromkeys(
        ("cached_input_tokens", "reasoning_tokens", "cost_usd", "snapshot")
    )


# --- cache writes (found in the stage B probes: OpenAI reports and bills them) --------------------------------------


SOL_WITH_WRITES = Price(2.0, 0.1, 10.0, cache_write_30m=2.5, cache_write_12h=5.0)


def test_cache_writes_are_read_from_the_reported_usage() -> None:
    usage = {
        "input_tokens": 1863,
        "input_tokens_details": {
            "cached_tokens": 0,
            "cache_write_tokens": 1860,
            "cache_write_tokens_details": {"ttl_30m_tokens": 1860, "ttl_12h_tokens": 0},
        },
    }
    assert CacheWrites.from_usage(usage) == CacheWrites(1860, 1860, 0)
    assert CacheWrites.from_usage(None) == CacheWrites() and CacheWrites.from_usage({}) == CacheWrites()


def test_cache_writes_are_charged_at_their_retention_rate_within_the_input() -> None:
    # probe 2 (gpt-6.2-sol): 1,863 input, 1,860 of them written to the 30-minute cache, 28 output
    expected = (3 * 2.0 + 1860 * 2.5 + 28 * 10.0) / 1e6
    assert cost_of(SOL_WITH_WRITES, 1863, 0, 28, CacheWrites(1860, 1860, 0)) == pytest.approx(expected)
    twelve = cost_of(SOL_WITH_WRITES, 1000, 0, 0, CacheWrites(1000, 0, 1000))
    assert twelve == pytest.approx(1000 * 5.0 / 1e6)


def test_a_write_not_placed_in_a_listed_retention_is_charged_at_the_highest_rate() -> None:
    # e.g. a 24-hour write (the API's default retention, which the price list does not give)
    assert cost_of(SOL_WITH_WRITES, 1000, 0, 0, CacheWrites(1000, 0, 0)) == pytest.approx(1000 * 5.0 / 1e6)
    assert cost_of(PRICES["gpt-6.2-sol"], 1000, 0, 0, CacheWrites(1000, 0, 0)) == pytest.approx(1000 * 2.0 / 1e6)


def test_writes_never_exceed_the_uncached_input() -> None:
    assert cost_of(SOL_WITH_WRITES, 100, 80, 0, CacheWrites(500, 500, 0)) == pytest.approx((80 * 0.1 + 20 * 2.5) / 1e6)


def test_the_guarded_client_keeps_the_reported_usage_and_the_ledger_charges_its_writes(tmp_path: Path) -> None:
    class WithWrites(FakeOpenAi):
        def __call__(self, method: str, path: str, body: Mapping[str, Any] | None) -> Any:
            reply = super().__call__(method, path, body)
            if path == "/responses":
                reply["usage"]["input_tokens_details"] |= {
                    "cache_write_tokens": 900,
                    "cache_write_tokens_details": {"ttl_30m_tokens": 900, "ttl_12h_tokens": 0},
                }
            return reply

    llm = client(WithWrites(usage=(1000, 10, 0)))
    ledger = Ledger({"gpt-6.2-sol": SOL_WITH_WRITES}, tmp_path / "ledger.jsonl", 25.0)
    CostedLlm(llm, ledger, "gpt-6.2-sol").chat(CONVERSATION)
    entry = json.loads((tmp_path / "ledger.jsonl").read_text())
    assert entry["cache_write_tokens"] == 900 and entry["cache_write_ttl"] == {"30m": 900, "12h": 0}
    assert entry["usage_reported"]["input_tokens"] == 1000
    assert entry["cost_usd"] == pytest.approx((100 * 2.0 + 900 * 2.5 + 10 * 10.0) / 1e6)


def test_prices_with_cache_write_rates_are_read(tmp_path: Path) -> None:
    path = tmp_path / "prices.json"
    path.write_text(
        json.dumps(
            {"models": {"m": {"input": 2, "cached": 0.1, "output": 10, "cache_write_30m": 2.5, "cache_write_12h": 5}}}
        )
    )
    assert load_prices(path)["m"] == SOL_WITH_WRITES
