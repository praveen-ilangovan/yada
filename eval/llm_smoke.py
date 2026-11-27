"""Smoke-test the configured model profile against its real model (by default ``gpt-oss-20b``, Ollama's gpt-oss:20b).

Select a profile with ``YADA_LLM_PROFILE`` (a name in ``config/models`` or a path); a hosted one also needs
``YADA_LLM_API_KEY``, and its service charges for the few short requests this makes. The provider must be running and
have the model; nothing is downloaded.

Checks (failures make the script exit 1):

1. the model is identified: provider, name, a revision (Ollama: its digest), the profile's bounds, capabilities;
2. a plain question is answered (``END``), with usage reported;
3. a tool-call round trip: the model asks for a tool, gets its result (with its reasoning sent
   back) and answers with it; a second, independent round trip with two tools;
4. a tiny output limit stops the answer short (``LENGTH``).

Reports each response's stop reason, tokens and time.

    uv run python eval/llm_smoke.py
"""

import json
import sys
import time
from collections.abc import Callable
from typing import Any

from yada.llm import ChatResponse, Llm, Message, StopReason, ToolSpec, create_llm
from yada.model_profile import configured_profile
from yada.settings import Settings

COUNT = ToolSpec(
    "count_letter",
    "Count how many times a letter occurs in a word (case-insensitive).",
    {
        "type": "object",
        "properties": {"word": {"type": "string"}, "letter": {"type": "string", "description": "One letter."}},
        "required": ["word", "letter"],
    },
)
LOOKUP = ToolSpec(
    "document_year",
    "The year a document in the library was published, by its title.",
    {"type": "object", "properties": {"title": {"type": "string"}}, "required": ["title"]},
)
YEARS = {"bert": 2018, "attention is all you need": 2017}

TOOLS: dict[str, Callable[[dict[str, Any]], str]] = {
    "count_letter": lambda a: str(str(a["word"]).lower().count(str(a["letter"]).lower())),
    "document_year": lambda a: json.dumps(
        next(({"title": a["title"], "year": y} for t, y in YEARS.items() if t in str(a["title"]).lower()), None)
    ),
}

failures: list[str] = []


def check(condition: bool, what: str) -> None:
    print(f"  {'ok  ' if condition else 'FAIL'} {what}")
    if not condition:
        failures.append(what)


def timed(llm: Llm, conversation: list[Message], tools: list[ToolSpec], **options: Any) -> ChatResponse:
    started = time.perf_counter()
    response = llm.chat(conversation, tools, **options)
    calls = ", ".join(f"{c.name}({json.dumps(c.arguments)})" for c in response.message.tool_calls)
    print(
        f"  -> {response.stop.value:<10} in {time.perf_counter() - started:5.1f}s  tokens in/out "
        f"{response.usage.input_tokens}/{response.usage.output_tokens} (cached {response.usage.cached_input_tokens})"
        f"  reasoning {len(response.message.reasoning or '')} chars"
        + (f"  calls {calls}" if calls else f"  {response.message.content[:90]!r}")
    )
    return response


def round_trip(llm: Llm, question: str, tools: list[ToolSpec], limit: int = 4) -> tuple[ChatResponse, list[str]]:
    """Ask, run the tools the model calls, send their results back, until it answers."""
    conversation = [Message.system("Use the tools for facts; answer in one sentence."), Message.user(question)]
    called: list[str] = []
    for _ in range(limit):
        response = timed(llm, conversation, tools)
        if response.stop is not StopReason.TOOL_CALLS:
            return response, called
        conversation.append(response.message)  # with its calls and reasoning
        for call in response.message.tool_calls:
            called.append(call.name)
            conversation.append(Message.tool_result(call, TOOLS[call.name](call.arguments)))
    raise SystemExit(f"no answer after {limit} rounds")


def main() -> int:
    settings = Settings()
    profile = configured_profile(settings)
    llm = create_llm(settings)

    print("1. the model")
    model = llm.model()
    print(
        f"  {model.provider} {model.name} rev {model.revision[:12]} context {model.context_tokens} "
        f"{sorted(model.capabilities)} {model.properties}"
    )
    check(
        model.provider == profile.provider.value and model.name.startswith(profile.name),
        "named as its profile",
    )
    digest = len(model.revision) == 64 if model.provider == "ollama" else bool(model.revision)  # hosted: a model ID
    bounds = (model.context_tokens, model.max_output_tokens) == (profile.context_window, profile.max_output_tokens)
    check(digest and bounds, "revision and the profile's bounds")

    print("2. a plain question")
    plain = timed(llm, [Message.user("What is the capital of France? One word.")], [])
    check(plain.stop is StopReason.END and "paris" in plain.message.content.lower(), "answered: Paris")
    check((plain.usage.input_tokens or 0) > 0 and (plain.usage.output_tokens or 0) > 0, "usage reported")
    check(  # a hosted service may name the snapshot that answered (its revision), not the alias configured
        (plain.model.provider, plain.model.name) == (model.provider, model.name), "the response names the model"
    )

    print("3a. a tool-call round trip")
    answer, called = round_trip(llm, "How many times does the letter r occur in 'strawberry'?", [COUNT])
    check(called == ["count_letter"], "the model called the tool")
    check(
        answer.stop is StopReason.END and ("3" in answer.message.content or "three" in answer.message.content.lower()),
        "and answered with its result (3)",
    )

    print("3b. a round trip with two tools")
    answer, called = round_trip(
        llm,
        "Which was published first, BERT or 'Attention Is All You Need', and how many years apart?",
        [COUNT, LOOKUP],
    )
    check(called.count("document_year") >= 2 and "count_letter" not in called, "looked up both years, the right tool")
    content = answer.message.content.lower()
    check(
        answer.stop is StopReason.END and "attention" in content and ("1" in content or "one" in content),
        "answered from the results (Attention, 1 year)",
    )

    print("4. an output limit")
    short = timed(llm, [Message.user("Write a long essay about rivers.")], [], max_output_tokens=16)
    check(short.stop is StopReason.LENGTH, "stopped short at 16 tokens (LENGTH)")

    print(f"\n{'all checks passed' if not failures else f'{len(failures)} check(s) failed: {failures}'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
