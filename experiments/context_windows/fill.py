"""Fill each local model's context to ~90% of a window with real text (War and Peace) holding three facts at 10%, 50%
and 90% depth, ask for all three, and record: tokens actually processed, whether it completed, prompt-processing
speed, peak wired (GPU-held) memory and free memory, and whether the facts were recalled. One model loaded at a time.

Usage: uv run python experiments/context_windows/fill.py [WINDOW ...]   (default 262144)"""

import json
import re
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import pymupdf

URL = "http://localhost:11434"
MODELS = ["qwen3.6:35b-a3b", "qwen3.8:27b", "gemma4:31b"]
PDF = Path(__file__).parents[2] / "eval/corpus/benchmark/files/tolstoy-war-and-peace-maude.pdf"
FACTS = [("first", "KESTREL-4417"), ("second", "MARLIN-0932"), ("third", "OSPREY-7756")]
QUESTION = (
    "\n\nQuestion: The text above contains three archivist's reference numbers (first, second and third folder). "
    "List all three exactly, as 'first: ..., second: ..., third: ...'."
)


def call(path: str, body: dict | None = None, timeout: float = 7200) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(URL + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def unload_all() -> None:
    for m in call("/api/ps").get("models", []):
        call("/api/generate", {"model": m["name"], "keep_alive": 0})
    while call("/api/ps").get("models"):
        time.sleep(1)


def wired_gb() -> float:
    out = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
    page = int(re.search(r"page size of (\d+)", out).group(1))
    wired = int(re.search(r"Pages wired down:\s+(\d+)", out).group(1))
    return wired * page / 1e9


def free_pct() -> str:
    out = subprocess.run(["memory_pressure", "-Q"], capture_output=True, text=True).stdout.strip().splitlines()
    return out[-1].split(":")[-1].strip() if out else ""


def tokens(model: str, text: str, window: int) -> int:
    body = {
        "model": model,
        "prompt": text,
        "raw": True,
        "stream": False,
        "options": {"num_ctx": window, "num_predict": 1},
    }
    return int(call("/api/generate", body)["prompt_eval_count"])


def main() -> None:
    windows = [int(w) for w in sys.argv[1:]] or [262_144]
    text = "\n".join(page.get_text() for page in pymupdf.open(PDF))
    results = []
    for window in windows:
        for model in MODELS:
            unload_all()
            idle_wired = wired_gb()
            sample = text[:200_000]
            per_token = len(sample) / tokens(model, sample, window)
            target = int(window * 0.90)
            body_chars = int(target * per_token) - 600
            body = text[:body_chars]
            for (name, code), depth in zip(FACTS, (0.10, 0.50, 0.90), strict=True):
                at = body.find("\n", int(len(body) * depth))
                body = body[:at] + f"\nThe archivist's reference number for the {name} folder is {code}.\n" + body[at:]
            prompt = body + QUESTION
            peak = [wired_gb()]
            done = threading.Event()

            def watch(done: threading.Event = done, peak: list[float] = peak) -> None:
                while not done.is_set():
                    peak[0] = max(peak[0], wired_gb())
                    time.sleep(2)

            threading.Thread(target=watch, daemon=True).start()
            started = time.monotonic()
            row: dict = {
                "model": model,
                "num_ctx": window,
                "chars_per_token": round(per_token, 3),
                "prompt_chars": len(prompt),
                "idle_wired_gb": round(idle_wired, 1),
            }
            try:
                reply = call(
                    "/api/chat",
                    {
                        "model": model,
                        "stream": False,
                        "think": False,
                        "messages": [{"role": "user", "content": prompt}],
                        "options": {"num_ctx": window, "num_predict": 200, "temperature": 0, "seed": 0},
                    },
                )
                answer = reply.get("message", {}).get("content", "")
                row.update(
                    {
                        "prompt_tokens": reply.get("prompt_eval_count"),
                        "prompt_seconds": round(reply.get("prompt_eval_duration", 0) / 1e9, 1),
                        "prompt_tokens_per_second": round(
                            reply.get("prompt_eval_count", 0) / max(1e-9, reply.get("prompt_eval_duration", 1) / 1e9), 1
                        ),
                        "done_reason": reply.get("done_reason"),
                        "recalled": [code in answer for _, code in FACTS],
                        "answer": answer.strip()[:300],
                    }
                )
            except Exception as error:
                row["error"] = f"{type(error).__name__}: {error}"[:300]
            done.set()
            loaded = next((m for m in call("/api/ps").get("models", []) if m["name"] == model), None)
            row.update(
                {
                    "seconds": round(time.monotonic() - started, 1),
                    "peak_wired_gb": round(peak[0], 1),
                    "added_wired_gb": round(peak[0] - idle_wired, 1),
                    "free_after": free_pct(),
                    "on_gpu": round(loaded["size_vram"] / loaded["size"], 3) if loaded else None,
                }
            )
            print(json.dumps(row), flush=True)
            results.append(row)
    unload_all()
    out = Path(__file__).parent / f"fill-{'-'.join(map(str, windows))}.json"
    out.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
