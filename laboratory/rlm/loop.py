"""The paper-era RLM loop (Experiment 016), as ``rlm-minimal``'s ``RLM_REPL.completion`` runs it, in the laboratory.

**The reference** (``rlm/rlm_repl.py``, ``rlm/utils/utils.py`` at commit ``973f8d4``):
- the messages start with ``build_system_prompt()``;
- each iteration calls the root model with the messages plus ``next_action_prompt(query, iteration)``. That prompt
  is not kept in the messages;
- ``find_code_blocks`` extracts the ```` ```repl ```` blocks:
  - each block is run with ``execute_code``, which catches exceptions as ``"Error executing code: ..."``;
  - its formatted result is appended as a user message by ``add_execution_result_to_messages``, cut at 100,000
    characters;
  - the root's own response is not kept;
  - ``find_code_blocks`` returns a list, never None, so the reference's "You responded with:" branch is never
    reached: a response without code adds nothing;
- ``check_for_final_answer`` then looks for ``FINAL(...)`` or ``FINAL_VAR(name)`` anywhere in the response:
  - ``FINAL_VAR`` returns the variable's ``str`` from the REPL, or nothing if the variable does not exist (the loop
    goes on);
  - an empty answer does not end the loop;
- after ``max_iterations`` without an answer, ``next_action_prompt(..., final_answer=True)`` is appended and kept,
  and one more call's response is the answer.

**Here:**
- this loop calls the vendored functions (``laboratory/rlm/reference.py``) and keeps the reference's control flow,
  including the quirks above;
- the REPL is the vendored ``REPLEnv`` (``laboratory/rlm/repl_env.py``), living in the session's persistent Python
  kernel (Experiment 015);
- ``llm_query`` reaches the harness's broker over the kernel's channel;
- the root model is the laboratory's model client (wrapped for context observability);
- every iteration, block, result and sub-call is recorded.

The deviations from the reference are listed in ``eval/experiments/laboratory/exp-016/PROTOCOL.md``.
"""

from __future__ import annotations

import base64
import hashlib
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from laboratory.llm_query import QueryBroker
from laboratory.rlm import reference
from laboratory.session import Session
from yada.llm import Llm, LlmError, Message, Role

REPL_ENV = Path(__file__).resolve().parent / "repl_env.py"
MARKER = "\x1eRLM-RESULT\x1e"
RESULT_LIMIT = (
    4_000_000  # bytes of kernel output kept, so the reference's 100,000-character cut is the one that applies
)


Context = str | dict[str, Any] | list[Any]  # what the reference's ``convert_context_for_repl`` accepts


def context_chars(context: Context) -> int:
    """The characters of text in ``context``: a string's length, or the total over a dict's or list's strings."""
    if isinstance(context, str):
        return len(context)
    values = context.values() if isinstance(context, dict) else context
    return sum(context_chars(v) if isinstance(v, str | dict | list) else 0 for v in values)


class RLMSetupError(RuntimeError):
    """The REPL environment could not be created in the kernel."""


@dataclass
class Block:
    """One ```repl``` block and what it produced."""

    code: str
    result: str  # as formatted by the reference (before the 100,000-character cut in the messages)
    status: str  # the kernel's: ok, error, interrupted or restarted
    seconds: float
    llm_queries: list[int] = field(default_factory=list)


@dataclass
class Iteration:
    """One root response."""

    number: int  # 0-based, as the reference's ``iteration``
    response: str
    reasoning: str | None
    stop: str
    input_tokens: int | None
    output_tokens: int | None
    seconds: float
    blocks: list[Block] = field(default_factory=list)
    final: str | None = None  # "FINAL" or "FINAL_VAR" when the response carried one that ended the loop
    final_var_missing: str | None = None  # a FINAL_VAR whose variable did not exist (the loop went on)


@dataclass
class RLMRun:
    query: str
    outcome: str = "running"  # "FINAL", "FINAL_VAR", "fallback" (the cap was reached) or "error: ..."
    answer: str | None = None
    iterations: list[Iteration] = field(default_factory=list)
    seconds: float = 0.0
    setup_seconds: float = 0.0
    context_chars: int = 0
    restarts: int = 0


def _messages(raw: list[dict[str, str]]) -> list[Message]:
    roles = {"system": Role.SYSTEM, "user": Role.USER, "assistant": Role.ASSISTANT}
    return [Message(roles[m["role"]], m["content"]) for m in raw]


def _between(stdout: str) -> Any:
    """The JSON value the kernel-side wrapper printed after ``MARKER``."""
    at = stdout.rfind(MARKER)
    if at < 0:
        raise ValueError("no result marker in the kernel's output")
    return json.loads(stdout[at + len(MARKER) :].strip())


@dataclass
class KernelREPL:
    """The reference's ``REPLEnv``, held in ``session``'s kernel, with ``llm_query`` answered by ``broker``."""

    session: Session
    broker: QueryBroker
    block_seconds: float
    session_seconds: float
    context: Context = ""
    used_seconds: float = 0.0
    executions: int = 0

    def setup(self, context: Context) -> float:
        """Create the REPL environment with ``context``, as the reference does: ``convert_context_for_repl`` gives
        ``REPLEnv`` a string (``context_str``) or JSON data (``context_json``: a dict or list, Experiment 017)."""
        self.context = context
        data, text = reference.convert_context_for_repl(context)
        payload = base64.b64encode(json.dumps({"json": data, "str": text}).encode("utf-8")).decode("ascii")
        code = (
            REPL_ENV.read_text(encoding="utf-8")
            + "\nimport base64 as __b64, json as __json, hashlib as __hashlib\n"
            + f"__p = __json.loads(__b64.b64decode('{payload}').decode('utf-8'))\n"
            + "__rlm_env = REPLEnv(context_json=__p['json'], context_str=__p['str'])\n"
            + "del __p\n"
            + f"print({MARKER!r} + __json.dumps(__hashlib.sha256(__json.dumps(__rlm_env.locals.get('context'), "
            + "sort_keys=True).encode()).hexdigest()))\n"
        )
        result = self.session.execute_python(code, self.broker, self.block_seconds, RESULT_LIMIT)
        if result.status != "ok":
            raise RLMSetupError(f"{result.status}: {result.stderr[-2000:]}")
        expected = hashlib.sha256(json.dumps(context, sort_keys=True).encode()).hexdigest()
        if _between(result.stdout) != expected:
            raise RLMSetupError("the REPL's context is not the one given")
        return result.seconds

    def execute_code(self, code: str, response: int) -> Block:
        """The reference's ``execute_code``: run the block, return its formatted result, or "Error executing code"."""
        left = self.session_seconds - self.used_seconds
        if left <= 0:
            note = f"the session's {self.session_seconds:.0f} seconds of code execution are used up"
            return Block(code, f"Error executing code: {note}", "refused", 0.0)
        self.executions += 1
        self.broker.origin = (response, self.executions)
        before = len(self.broker.records)
        wrapper = (
            "import json as __json\n"
            "try:\n"
            f"    __r = __rlm_env.code_execution({json.dumps(code)})\n"
            "    __out = format_execution_result(__r.stdout, __r.stderr, __r.locals)\n"
            "except Exception as __e:\n"
            '    __out = f"Error executing code: {str(__e)}"\n'
            f"print({MARKER!r} + __json.dumps(__out))\n"
        )
        timeout = min(self.block_seconds, left)
        result = self.session.execute_python(wrapper, self.broker, timeout, RESULT_LIMIT)
        self.used_seconds += result.seconds
        queries = [r.number for r in self.broker.records[before:]]
        if result.status == "ok":
            formatted = str(_between(result.stdout))
        elif result.status == "interrupted":
            formatted = f"Error executing code: the code was stopped after {timeout:.0f} seconds"
        elif result.status == "restarted":
            self.setup(self.context)
            formatted = (f"Error executing code: the REPL process had to be restarted ({result.note}); its variables "
                         "were lost, and `context` was loaded again")  # fmt: skip
        else:
            formatted = f"Error executing code: {result.stderr[-2000:]}"
        return Block(code, formatted, result.status, result.seconds, queries)

    def final_var(self, name: str) -> str | None:
        """The reference's ``FINAL_VAR`` lookup in ``check_for_final_answer``: the variable's ``str``, or None."""
        variable_name = name.strip().strip('"').strip("'").strip("\n").strip("\r")
        code = (
            "import json as __json\n"
            f"__n = {json.dumps(variable_name)}\n"
            "__v = str(__rlm_env.locals[__n]) if __n in __rlm_env.locals else None\n"
            f"print({MARKER!r} + __json.dumps(__v))\n"
        )
        result = self.session.execute_python(code, self.broker, 60, RESULT_LIMIT)
        value = _between(result.stdout) if result.status == "ok" else None
        return None if value is None else str(value)


def completion(llm: Llm, repl: KernelREPL, context: Context, query: str, max_iterations: int) -> RLMRun:
    """``RLM_REPL.completion(context, query)``, as the reference runs it (see the module's docstring)."""
    run = RLMRun(query, context_chars=context_chars(context))
    started = time.monotonic()
    run.setup_seconds = repl.setup(context)
    messages = reference.build_system_prompt()

    def ask(raw: list[dict[str, str]], number: int) -> Iteration:
        asked = time.monotonic()
        response = llm.chat(_messages(raw))
        step = Iteration(
            number, response.message.content, response.message.reasoning, response.stop.value,
            response.usage.input_tokens, response.usage.output_tokens, time.monotonic() - asked,
        )  # fmt: skip
        run.iterations.append(step)
        return step

    try:
        for iteration in range(max_iterations):
            step = ask([*messages, reference.next_action_prompt(run.query, iteration)], iteration)
            code_blocks = reference.find_code_blocks(step.response)
            if code_blocks is not None:  # always, as in the reference: it returns a list
                for code in code_blocks:
                    block = repl.execute_code(code, iteration)
                    step.blocks.append(block)
                    messages = reference.add_execution_result_to_messages(messages, code, block.result)
            else:  # unreachable, as in the reference
                messages.append({"role": "assistant", "content": "You responded with:\n" + step.response})
            found = reference.find_final_answer(step.response)
            if found is not None:
                kind, content = found
                answer = content if kind == "FINAL" else repl.final_var(content)
                if kind == "FINAL_VAR" and answer is None:
                    step.final_var_missing = content
                if answer:
                    step.final, run.outcome, run.answer = kind, kind, answer
                    break
        else:
            messages.append(reference.next_action_prompt(run.query, max_iterations - 1, final_answer=True))
            step = ask(messages, max_iterations)
            run.outcome, run.answer = "fallback", step.response
    except LlmError as error:  # the reference's client raises RuntimeError, which ends the completion
        run.outcome = f"error: {error}"
    run.seconds = time.monotonic() - started
    return run
