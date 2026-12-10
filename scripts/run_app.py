"""Run the YADA application for development: the API, the worker and the web app, stopped together (``make app``).

Each runs in its own process group. When the API or the web app exits (e.g. its port is taken), or on Ctrl-C or
SIGTERM, every group is sent SIGTERM, then SIGKILL after ``GRACE`` seconds, so no process outlives the others. When
the worker exits on its own, the API and the web app keep running: uploads stay queued until ``make app`` is
restarted (nothing restarts the worker). The worker records a job it is stopped in as failed (it can be retried).
The exit status is that of the API or web app that exited, or 130 when interrupted.
"""

import contextlib
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GRACE = 10.0

PROCESSES = {
    "api": ["uv", "run", "uvicorn", "--factory", "yada.api.app:create_app", "--host", "127.0.0.1", "--port", "8174"],
    "worker": ["uv", "run", "yada", "worker"],
    "web": ["pnpm", "--filter", "yada-app", "dev"],
}


def main() -> int:
    running: dict[str, subprocess.Popen[bytes]] = {}

    def interrupt(signum: int, frame: object) -> None:
        _ignore_signals()  # a repeated Ctrl-C or SIGTERM (e.g. also relayed by uv) must not cut the stop short
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)
    signal.signal(signal.SIGINT, interrupt)
    status = 130
    try:
        for name, command in PROCESSES.items():
            running[name] = subprocess.Popen(command, cwd=ROOT, start_new_session=True)
        watched = dict(running)
        while True:
            for name, process in list(watched.items()):
                code = process.poll()
                if code is None:
                    continue
                if name == "worker":
                    print(f"\n[make app] worker exited ({code}); the API and web app keep running", file=sys.stderr)
                    del watched[name]
                    continue
                print(f"\n[make app] {name} exited ({code}); stopping the others", file=sys.stderr)
                return code or 1
            time.sleep(0.2)
    except KeyboardInterrupt:
        print("\n[make app] stopping", file=sys.stderr)
        return status
    finally:
        _stop(running)


def _ignore_signals() -> None:
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def _stop(running: dict[str, subprocess.Popen[bytes]]) -> None:
    _ignore_signals()  # stopping is bounded by GRACE, then SIGKILL
    for process in running.values():
        _signal(process, signal.SIGTERM)
    deadline = time.monotonic() + GRACE
    for process in running.values():
        try:
            process.wait(timeout=max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            _signal(process, signal.SIGKILL)
            process.wait()
    for process in running.values():
        _signal(process, signal.SIGKILL)  # anything left in a group (a grandchild that ignored SIGTERM)


def _signal(process: subprocess.Popen[bytes], signum: int) -> None:
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signum)


if __name__ == "__main__":
    sys.exit(main())
