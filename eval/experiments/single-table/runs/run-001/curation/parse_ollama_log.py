"""Parse an excerpt of the Ollama server log (Homebrew ``ollama serve`` 0.34.3): per-request timings and model loads.

    python3 -I parse_ollama_log.py LOG_EXCERPT OUT_JSON

Per ``/api/chat`` request: the model loaded at the time, llama.cpp's prompt tokens, prefill time and tokens, decode
time and tokens, and the request's duration as Ollama's HTTP log (``[GIN]``) gives it. Per load: the model, Ollama's
eviction (predicted size, window, memory available) and the time the server took to start.
"""

import json
import re
import sys

EVICTING = r'evicting" predicted="([\d.]+ GiB)" predicted_num_ctx=(\d+).*available="([\d.]+ GiB)"'
NAMES = {"cd20f2b3f2e3": "gemma4:31b", "d372de8e9348": "qwen3.6:35b-a3b", "06507c7b4268": "embed"}


def seconds(duration: str) -> float:
    m = re.match(r"(?:(\d+)m)?([\d.]+)(ms|s|µs)", duration)
    assert m is not None, duration
    minutes, value, unit = float(m.group(1) or 0), float(m.group(2)), m.group(3)
    return minutes * 60 + (value / 1000 if unit == "ms" else value / 1e6 if unit == "µs" else value)


def parse(lines: list[str]) -> dict[str, list[dict]]:
    model, current, chats, loads, at = None, {}, [], [], None
    for line in lines:
        if m := re.search(r"time=2026-12-18T(\d\d:\d\d:\d\d)", line):
            at = m.group(1)
        if m := re.search(r"starting llama-server.*sha256-([0-9a-f]{12})", line):
            model = NAMES.get(m.group(1), m.group(1))
            loads.append({"at": at, "model": model})
        if m := re.search(EVICTING, line):
            loads.append({"at": at, "evict_for": m.groups()})
        m = re.search(r"llama-server started in ([\d.]+) seconds", line)
        if m and loads and "model" in loads[-1] and "secs" not in loads[-1]:
            loads[-1]["secs"] = float(m.group(1))
        if m := re.search(r"task (\d+) \| new prompt.*task.n_tokens = (\d+)", line):
            current = {"task": int(m.group(1)), "n": int(m.group(2)), "model": model}
        if m := re.search(r"prompt eval time =\s+([\d.]+) ms /\s+(\d+) tokens", line):
            current["pe_ms"], current["pe_tok"] = float(m.group(1)), int(m.group(2))
        m = re.search(r"\s eval time =\s+([\d.]+) ms /\s+(\d+) tokens", line)
        if m and "prompt" not in line:
            current["ev_ms"], current["ev_tok"] = float(m.group(1)), int(m.group(2))
        if m := re.search(r'\[GIN\] 2026/12/18 - (\S+) \| \d+ \|.*POST\s+"/api/chat"', line):
            chats.append({"end": m.group(1), "req_s": round(seconds(line.split("|")[2].strip()), 1), **current})
            current = {}
    return {"chats": chats, "loads": loads}


def main() -> None:
    with open(sys.argv[1]) as f:
        parsed = parse(f.readlines())
    with open(sys.argv[2], "w") as f:
        json.dump(parsed, f, indent=0)
    print(len(parsed["chats"]), "chats", len(parsed["loads"]), "load events")


if __name__ == "__main__":
    main()
