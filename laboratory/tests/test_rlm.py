"""Experiment 016's paper-era RLM: the vendored reference, and the loop in a real session with a scripted root model.

    uv run pytest laboratory/tests/test_rlm.py

What is ours to test:
- **fidelity:**
  - the vendored prompts and pure functions behave exactly as the preserved reference files do;
  - the vendored ``REPLResult`` and ``REPLEnv`` have the reference's source text;
- **the loop's control flow, as the reference's:**
  - code blocks run in the kernel-held ``REPLEnv``, with ``context``;
  - results are appended as user messages, and the root's responses are not;
  - the per-turn prompt is not kept;
  - a response without code adds nothing;
  - ``FINAL`` and ``FINAL_VAR`` end the loop, and a missing ``FINAL_VAR`` does not;
  - the cap leads to one fallback call;
  - a root error ends the run;
- **``llm_query`` inside a block** reaches the broker; its errors come back as text, as in the reference.
"""

from __future__ import annotations

import ast
import runpy
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

from laboratory.llm_query import Broker
from laboratory.rlm import reference
from laboratory.rlm.loop import REPL_ENV, KernelREPL, completion
from laboratory.session import Session
from laboratory.tests.test_kernel import IMAGE_003
from laboratory.tests.test_kernel import image as image_003
from laboratory.tests.test_session import ROOT, available
from yada.llm import ChatResponse, LlmError, LlmModel, Message, Role, StopReason, ToolSpec, Usage

__all__ = ["image_003"]

SOURCES = ROOT / "docs" / "research" / "agent-skills" / "deepread-rlm" / "sources" / "rlm-original" / "rlm-minimal"
MODEL = LlmModel("scripted", "scripted-model", "r1", 262_144, frozenset())


def preserved(name: str) -> dict[str, Any]:
    return runpy.run_path(str(SOURCES / name))


def test_the_vendored_prompts_and_functions_match_the_reference() -> None:
    prompts, utils = preserved("rlm_utils_prompts.py"), preserved("rlm_utils_utils.py")

    assert prompts["REPL_SYSTEM_PROMPT"] == reference.REPL_SYSTEM_PROMPT
    assert reference.build_system_prompt() == prompts["build_system_prompt"]()
    for args in (("q", 0), ("q", 3), ("q", 3, True)):
        assert reference.next_action_prompt(*args) == prompts["next_action_prompt"](*args)
    samples = [
        "text\n```repl\nx = 1\n```\nmore\n```repl\nprint(x)\n```",
        "no code",
        "FINAL(the answer (with parentheses) here)",
        "  FINAL_VAR(result)\n",
        "```repl\nFINAL_VAR(x)\n```",
    ]
    for text in samples:
        assert reference.find_code_blocks(text) == utils["find_code_blocks"](text)
        assert reference.find_final_answer(text) == utils["find_final_answer"](text)
    long = "y" * 150_000
    assert reference.add_execution_result_to_messages([], "c", long) == utils["add_execution_result_to_messages"](
        [], "c", long
    )
    names = {"a": "x" * 200, "b": 3, "_hidden": 1, "f": len}
    assert reference.format_execution_result("o", "e", names) == utils["format_execution_result"]("o", "e", names)


def _definition(source: str, name: str) -> str:
    tree = ast.parse(source)
    node = next(n for n in tree.body if isinstance(n, ast.ClassDef | ast.FunctionDef) and n.name == name)
    return ast.unparse(node)


def test_the_vendored_repl_environment_is_the_reference_source() -> None:
    ours = REPL_ENV.read_text(encoding="utf-8")
    theirs = (SOURCES / "rlm_repl.py").read_text(encoding="utf-8")
    utils = (SOURCES / "rlm_utils_utils.py").read_text(encoding="utf-8")

    for name in ("REPLResult", "REPLEnv"):
        assert _definition(ours, name) == _definition(theirs, name)
    assert _definition(ours, "format_execution_result") == _definition(utils, "format_execution_result")


class Root:
    """A scripted root model: returns the given responses in turn, and keeps every conversation it was sent."""

    def __init__(self, *responses: str | LlmError) -> None:
        self.responses = list(responses)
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
        reply = self.responses.pop(0)
        if isinstance(reply, LlmError):
            raise reply
        return ChatResponse(Message(Role.ASSISTANT, reply), StopReason.END, Usage(10, 5), MODEL)


def fake_post(url: str, body: dict[str, Any], timeout: float) -> tuple[int, dict[str, Any]]:
    prompt = body["messages"][0]["content"]
    if "too long" in prompt:
        return 400, {"error": '{"error":{"type":"exceed_context_size_error","n_prompt_tokens":9,"n_ctx":8}}'}
    return 200, {"message": {"content": f"sub:{prompt[:12]}"}, "prompt_eval_count": 3, "eval_count": 2}


@pytest.fixture
def repl() -> Iterator[KernelREPL]:
    if not available():
        pytest.skip("Docker is not available")
    with Session(image=IMAGE_003, kernel=True) as session:
        yield KernelREPL(session, Broker("m", 262_144, 16_384, post=fake_post), 120, 600)


BLOCK = "```repl\n{}\n```"


def test_blocks_run_in_the_reference_repl_and_finish_with_final_var(repl: KernelREPL) -> None:
    root = Root(
        "Let me look.\n" + BLOCK.format("n = len(context)\nprint(n)\nanswer = llm_query('summarise ' + context[:5])"),
        "Nothing to run this time.",
        "FINAL_VAR(missing)",
        BLOCK.format("print(llm_query('too long'))") + "\nFINAL_VAR(answer)",
    )

    run = completion(root, repl, "the context string", "What is it?", max_iterations=10)

    assert (run.outcome, run.answer) == ("FINAL_VAR", "sub:summarise th")
    assert len(run.iterations) == 4 and run.context_chars == len("the context string")
    first = run.iterations[0].blocks[0]
    assert first.status == "ok" and first.result.startswith("\n18\n") and first.llm_queries == [1]
    assert "REPL variables:" in first.result and "'n'" in first.result
    assert run.iterations[2].final_var_missing == "missing"
    assert "Error making LLM query:" in run.iterations[3].blocks[0].result  # an error comes back as text
    # the messages: the system prompt, then only the execution results; never the root's responses
    last = root.seen[-1]
    assert last[0].role is Role.SYSTEM and last[0].content == reference.REPL_SYSTEM_PROMPT
    assert [m.role for m in last[1:]] == [Role.USER, Role.USER]
    assert last[1].content.startswith("Code executed:\n```python\nn = len(context)")
    assert last[-1].content.startswith("The history before is your previous interactions")
    assert root.seen[0][-1].content.startswith("You have not interacted with the REPL environment")
    assert all("Let me look." not in m.content for m in last)
    assert len(root.seen[1]) == len(root.seen[2]) == 3  # the no-code response added nothing


def test_final_ends_the_loop_and_the_cap_falls_back(repl: KernelREPL) -> None:
    ended = completion(Root("FINAL(it is (probably) this)"), repl, "c", "q", max_iterations=3)
    assert (ended.outcome, ended.answer) == ("FINAL", "it is (probably")  # the reference's non-greedy match

    root = Root(BLOCK.format("x = 1"), BLOCK.format("x += 1"), "My answer is two.")
    capped = completion(root, repl, "c", "q", max_iterations=2)
    assert (capped.outcome, capped.answer) == ("fallback", "My answer is two.")
    assert (
        root.seen[-1][-1].content
        == "Based on all the information you have, provide a final answer to the user's query."
    )


def test_a_root_error_ends_the_run(repl: KernelREPL) -> None:
    run = completion(Root(LlmError("boom")), repl, "c", "q", max_iterations=3)
    assert run.outcome == "error: boom" and run.answer is None


def test_the_repl_env_source_runs_standalone() -> None:
    namespace: dict[str, Any] = {"llm_query": lambda prompt: "ok"}
    exec(compile(Path(REPL_ENV).read_text(encoding="utf-8"), str(REPL_ENV), "exec"), namespace)
    env = namespace["REPLEnv"](context_str="abc")
    result = env.code_execution("y = context.upper()\ny")
    assert result.stdout == "'ABC'\n" and env.locals["y"] == "ABC"
    assert env.sub_rlm.completion("p") == "ok"


def test_a_dict_context_is_loaded_as_the_reference_loads_json(repl: KernelREPL) -> None:
    """Experiment 017: several documents as {file name: text}, which the reference passes as ``context_json``."""
    context = {"a.txt": "first £ document", "b.csv": "x,y\n1,2\n"}
    root = Root(BLOCK.format("names = sorted(context)\nprint(names, context['a.txt'])") + "\nFINAL_VAR(names)")

    run = completion(root, repl, context, "q", max_iterations=2)

    assert run.iterations[0].blocks[0].result.startswith("\n['a.txt', 'b.csv'] first £ document")
    assert (run.outcome, run.answer) == ("FINAL_VAR", "['a.txt', 'b.csv']")
    assert run.context_chars == len("first £ document") + len("x,y\n1,2\n")
