"""Experiment 015's validation of persistent Python and ``llm_query`` in real sessions, with the real model.

    uv run python eval/experiments/laboratory/exp-015/validate.py

**Writes ``validation.json``.** Each probe runs in a real session on image 003 and records what happened.

**The probes:**
- **isolation:** the user, the read-only filesystem and documents, no network or DNS, the cgroup limits, the
  read-only skills mount, and the kernel not being process 1;
- **persistence and cleanup:** a namespace kept across calls, an interrupt keeping it, and processes from code and
  from bash stopped while the kernel lives;
- **``llm_query`` with qwen3.8-27b:**
  - a round trip;
  - a loop;
  - a prompt longer than the window, refused with its size;
  - the call budget;
  - a per-call timeout, and the next call after it;
  - a timed call of about 125K tokens, to check the 600 s per-call limit;
- **end to end:** a short investigation with the ``python`` tool on a laboratory collection, with root occupancy and
  replay verification recorded.

The model is unloaded at the end.
"""

from __future__ import annotations

import dataclasses
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))

from laboratory.agent import investigate  # noqa: E402
from laboratory.context import ObservedLlm, verify  # noqa: E402
from laboratory.llm_query import Broker  # noqa: E402
from laboratory.python_tool import PythonTool  # noqa: E402
from laboratory.session import Session  # noqa: E402
from yada.llm import llm_for_profile  # noqa: E402
from yada.model_profile import load_model_profile  # noqa: E402

IMAGE = "yada-laboratory:003"
PROFILE = "qwen3.8-27b"
GARDEN = HERE.parents[3] / "config" / "models"


def broker(profile: Any, **kwargs: Any) -> Broker:
    return Broker(profile.name, profile.context_window, profile.max_output_tokens, **kwargs)


def py(session: Session, code: str, answer: Broker, timeout: float = 600) -> dict[str, Any]:
    started = time.monotonic()
    result = session.execute_python(code, answer, timeout)
    record = dataclasses.asdict(result)
    record["wall_seconds"] = round(time.monotonic() - started, 2)
    return record


def isolation(profile: Any) -> dict[str, Any]:
    script = (
        "echo uid=$(id -u); touch /usr/x 2>&1 | tail -1; touch /documents/x 2>&1 | tail -1; "
        "touch /skills/persistent-python/x 2>&1 | tail -1; getent hosts example.com || echo dns-fails; "
        "cat /sys/fs/cgroup/cpu.max /sys/fs/cgroup/memory.max /sys/fs/cgroup/pids.max"
    )
    with Session(image=IMAGE, collection="alpha", kernel=True, skills=["persistent-python"]) as session:
        bash = session.execute(script)
        code = (
            "import os, socket\nout = {'pid': os.getpid(), 'uid': os.getuid(), 'cwd': os.getcwd()}\n"
            "try:\n    socket.create_connection(('1.1.1.1', 443), timeout=3); out['net'] = 'connected'\n"
            "except OSError as e:\n    out['net'] = type(e).__name__\nout"
        )
        kernel = py(session, code, broker(profile))
    return {"bash": bash.stdout + bash.stderr, "kernel": kernel["stdout"]}


def persistence(profile: Any) -> dict[str, Any]:
    with Session(image=IMAGE, kernel=True) as session:
        answer = broker(profile)
        steps = {
            "define": py(
                session, "import statistics\nvalues = [3, 1, 4, 1, 5]\ndef mid(v): return statistics.median(v)", answer
            ),
            "reuse": py(session, "mid(values)", answer),
            "interrupt": py(session, "import time\nwhile True: time.sleep(0.1)", answer, timeout=3),
            "after_interrupt": py(session, "values", answer),
            "child": py(session, "import subprocess\np = subprocess.Popen(['sleep', '300'])", answer),
        }
        session.execute("sleep 300 & disown")
        listing = "for d in /proc/[0-9]*; do echo \"$(cat $d/comm):$(awk '/^State/{print $2}' $d/status)\"; done"
        steps["processes_after"] = session.execute(listing).stdout.split()
    return steps


def queries(profile: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    with Session(image=IMAGE, kernel=True) as session:
        answer = broker(profile)
        out["round_trip"] = py(session, "r = llm_query('Reply with exactly one word: pong')\nr", answer)
        out["loop"] = py(
            session,
            "{w: llm_query(f'Reply with the word {w} in capital letters only.') for w in ['alpha', 'beta', 'gamma']}",
            answer,
        )
        out["over_window"] = py(
            session,
            "try:\n    llm_query('word ' * 330000)\n"
            "except LLMContextExceededError as e:\n    print(type(e).__name__, e)",
            answer,
        )
        out["large"] = py(
            session,
            "import random, time\nrandom.seed(0)\nvocabulary = 'river stone window garden letter morning silver "
            "harbour candle meadow'.split()\ntext = ' '.join(random.choice(vocabulary) for _ in range(75_000))\n"
            "t = time.monotonic()\n"
            "r = llm_query('Here is a text:\\n\\n' + text + '\\n\\nWhat is the first word of the text? Answer with "
            "that word only.')\nprint(len(text), repr(r[:40]), round(time.monotonic() - t, 1))",
            answer,
            timeout=1800,
        )
        out["large_call"] = answer.records[-1].as_record(prompt=False)
        out["calls"] = [r.as_record(prompt=False) for r in answer.records]
    with Session(image=IMAGE, kernel=True) as session:
        answer = broker(profile, max_calls=2)
        out["budget"] = py(
            session,
            "res = []\nfor i in range(3):\n    try:\n        res.append(llm_query('Reply with the number ' + str(i)))\n"
            "    except LLMBudgetExhaustedError as e:\n        res.append('budget: ' + str(e))\nres",
            answer,
        )
    with Session(image=IMAGE, kernel=True) as session:
        answer = broker(profile, call_timeout=3)
        out["timeout"] = py(
            session,
            "try:\n    llm_query('Write a 3,000-word essay on the history of bridges.')\n"
            "except LLMQueryTimeoutError as e:\n    print('timeout:', e)",
            answer,
        )
        answer.call_timeout = 600
        out["after_timeout"] = py(
            session,
            "import time\nt = time.monotonic()\nr = llm_query('Reply with: ok')\n(r, round(time.monotonic() - t, 1))",
            answer,
        )
    return out


def end_to_end(profile: Any) -> dict[str, Any]:
    observed = ObservedLlm(llm_for_profile(profile), profile.context_window, profile.max_output_tokens)
    with Session(image=IMAGE, collection="alpha", kernel=True) as session:
        tool = PythonTool(session, broker(profile))
        run = investigate(observed, session, "How many payment records are in the collection?", max_steps=8,
                          python=tool)  # fmt: skip
    verify(observed, profile.name)
    return {
        "outcome": run.outcome,
        "answer": run.answer,
        "tools_used": [c.tool for s in run.steps for c in s.commands],
        "context": [r.as_record() for r in observed.records],
        "llm_queries": [r.as_record(prompt=False) for r in tool.broker.records],
    }


def main() -> None:
    profile = load_model_profile(PROFILE, GARDEN)
    record: dict[str, Any] = {"date": time.strftime("%Y-%m-%d"), "image": IMAGE, "profile": PROFILE}
    for name, probe in (("isolation", isolation), ("persistence", persistence), ("queries", queries),
                        ("end_to_end", end_to_end)):  # fmt: skip
        started = time.monotonic()
        record[name] = probe(profile)
        record[name + "_seconds"] = round(time.monotonic() - started, 1)
        print(name, "done", record[name + "_seconds"], flush=True)
    (HERE / "validation.json").write_text(json.dumps(record, indent=1) + "\n")
    subprocess.run(["ollama", "stop", profile.name], check=False)


if __name__ == "__main__":
    main()
