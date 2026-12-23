"""The investigator laboratory's persistent Python kernel (image 003; Experiment 015).

The harness starts one kernel per session, with ``docker exec -i ... python3 -u /opt/laboratory/kernel.py``, as the
session's unprivileged user, in /workspace. It runs every execution of the ``python`` tool in one namespace, so
variables, functions, imports and objects persist for the session. It ends when its stdin closes (the harness
disconnects) or when the container is removed.

**The channel.** The kernel's original stdin and stdout carry the harness protocol: one JSON object per line.
- Harness to kernel:
  - ``{"type": "execute", "code": ..., "limit": N}``;
  - replies to ``llm_query``: ``{"type": "llm_reply", "text": ...}`` or
    ``{"type": "llm_error", "kind": ..., "message": ...}``.
- Kernel to harness:
  - ``{"type": "ready", "pid": ...}`` once, at start;
  - ``{"type": "llm_query", "prompt": ...}``;
  - ``{"type": "result", ...}`` after each execution.

The protocol uses duplicates of the original descriptors. During an execution, descriptors 1 and 2 point to capture
files, so neither ``print`` nor a subprocess writing to them can reach the channel. Between executions they point to
/dev/null, and stdin always does.

**An execution:**
- the code is parsed as a module;
- if its last statement is an expression, that expression's value is printed with ``repr`` unless it is None;
- an uncaught exception is reported as a traceback on stderr, and what ran before it stays in the namespace;
- children that have ended are collected before each execution;
- the harness interrupts an execution that runs past its time limit with SIGINT, which raises KeyboardInterrupt in
  the code. SIGINT is ignored between executions.

**``llm_query(prompt)``** sends the prompt to the harness and blocks until the reply. It returns the reply's text or
raises:
- ``LLMContextExceededError``: the prompt is longer than the model's window;
- ``LLMQueryTimeoutError``;
- ``LLMBudgetExhaustedError``;
- ``LLMQueryError``: anything else, and the base class of the others.

Only the standard library is used.
"""

import ast
import json
import linecache
import os
import signal
import sys
import time
import traceback

CAPTURE = "/tmp/.kernel"


class LLMQueryError(Exception):
    """An llm_query call failed."""


class LLMContextExceededError(LLMQueryError):
    """The prompt is longer than the model's context window; it was not sent to the model."""


class LLMQueryTimeoutError(LLMQueryError):
    """The model did not reply within the time limit."""


class LLMBudgetExhaustedError(LLMQueryError):
    """The session's llm_query calls are used up."""


ERRORS = {
    "context_exceeded": LLMContextExceededError,
    "timeout": LLMQueryTimeoutError,
    "budget_exhausted": LLMBudgetExhaustedError,
}

_proto_in = os.fdopen(os.dup(0), "r", encoding="utf-8")
_proto_out = os.fdopen(os.dup(1), "w", encoding="utf-8")


def _send(message):
    _proto_out.write(json.dumps(message) + "\n")
    _proto_out.flush()


def _receive():
    line = _proto_in.readline()
    if not line:
        sys.exit(0)  # the harness has gone
    return json.loads(line)


def llm_query(prompt):
    """Send ``prompt`` to the session's language model as one message, and return its reply as a string."""
    if not isinstance(prompt, str):
        raise TypeError(f"llm_query takes a string prompt, not {type(prompt).__name__}")
    _send({"type": "llm_query", "prompt": prompt})
    reply = _receive()
    if reply.get("type") == "llm_reply":
        return reply["text"]
    raise ERRORS.get(reply.get("kind"), LLMQueryError)(reply.get("message", "llm_query failed"))


def _fresh_namespace():
    return {
        "__name__": "__main__",
        "__builtins__": __builtins__,
        "llm_query": llm_query,
        "LLMQueryError": LLMQueryError,
        "LLMContextExceededError": LLMContextExceededError,
        "LLMQueryTimeoutError": LLMQueryTimeoutError,
        "LLMBudgetExhaustedError": LLMBudgetExhaustedError,
    }


def _point(fd, path, flags):
    target = os.open(path, flags, 0o600)
    os.dup2(target, fd)
    os.close(target)


def _read(path, limit):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        return f.read(limit).decode("utf-8", errors="replace"), size


def _user_traceback(error):
    """The traceback from the first frame of model-written code on (the kernel's own frames are left out)."""
    tb = error.__traceback__
    while tb is not None and not tb.tb_frame.f_code.co_filename.startswith("<python-"):
        tb = tb.tb_next
    return "".join(traceback.format_exception(type(error), error, tb))


def _reap():
    """Collect children that have ended (the session's cleanup kills them after each call), so they do not
    accumulate as zombies against the process limit."""
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return
        if pid == 0:
            return


def _run(code, filename, namespace):
    linecache.cache[filename] = (len(code), None, code.splitlines(True), filename)  # source lines in tracebacks
    tree = ast.parse(code, filename, "exec")
    last = tree.body.pop() if tree.body and isinstance(tree.body[-1], ast.Expr) else None
    if tree.body:
        exec(compile(tree, filename, "exec"), namespace)
    if last is not None:
        value = eval(compile(ast.Expression(last.value), filename, "eval"), namespace)
        if value is not None:
            print(repr(value))


def main():
    os.makedirs(CAPTURE, mode=0o700, exist_ok=True)
    out_path, err_path = os.path.join(CAPTURE, "stdout"), os.path.join(CAPTURE, "stderr")
    _point(0, os.devnull, os.O_RDONLY)
    _point(1, os.devnull, os.O_WRONLY)
    _point(2, os.devnull, os.O_WRONLY)
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    namespace = _fresh_namespace()
    _send({"type": "ready", "pid": os.getpid(), "python": sys.version.split()[0]})
    count = 0
    while True:
        request = _receive()
        if request.get("type") != "execute":
            continue
        count += 1
        _reap()
        limit = int(request.get("limit", 16384))
        _point(1, out_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
        _point(2, err_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
        status = "ok"
        started = time.monotonic()
        signal.signal(signal.SIGINT, signal.default_int_handler)
        try:
            _run(request["code"], f"<python-{count}>", namespace)
        except KeyboardInterrupt as error:
            status = "interrupted"
            sys.stderr.write(_user_traceback(error))
        except SystemExit as error:
            status = "error"
            sys.stderr.write(f"SystemExit: {error.code} (the python process keeps running)\n")
        except BaseException as error:  # everything the code raises is reported, never fatal
            status = "error"
            sys.stderr.write(_user_traceback(error))
        finally:
            signal.signal(signal.SIGINT, signal.SIG_IGN)
        seconds = time.monotonic() - started
        sys.stdout.flush()
        sys.stderr.flush()
        _point(1, os.devnull, os.O_WRONLY)
        _point(2, os.devnull, os.O_WRONLY)
        stdout, stdout_bytes = _read(out_path, limit)
        stderr, stderr_bytes = _read(err_path, limit)
        _send({"type": "result", "status": status, "stdout": stdout, "stdout_bytes": stdout_bytes,
               "stderr": stderr, "stderr_bytes": stderr_bytes, "seconds": seconds})  # fmt: skip


if __name__ == "__main__":
    main()
