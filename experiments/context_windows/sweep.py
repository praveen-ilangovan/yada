"""Load each local model alone at increasing context windows and record what Ollama allocates: total size, how much is
on the GPU, load time. Nothing else is loaded during a measurement. Writes sweep.json next to this file."""

import json
import subprocess
import time
import urllib.request
from pathlib import Path

URL = "http://localhost:11434"
MODELS = ["qwen3.8:27b", "qwen3.6:35b-a3b", "gemma4:31b"]
WINDOWS = [32_768, 65_536, 131_072, 262_144]


def call(path: str, body: dict | None = None, timeout: float = 3600) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(URL + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def unload_all() -> None:
    for m in call("/api/ps").get("models", []):
        call("/api/generate", {"model": m["name"], "keep_alive": 0})
    for _ in range(60):
        if not call("/api/ps").get("models"):
            return
        time.sleep(1)


def memory() -> dict:
    out = subprocess.run(["memory_pressure", "-Q"], capture_output=True, text=True).stdout.strip()
    return {"memory_pressure": out.splitlines()[-1] if out else ""}


results = []
for model in MODELS:
    for window in WINDOWS:
        unload_all()
        started = time.monotonic()
        row: dict = {"model": model, "num_ctx": window}
        try:
            reply = call(
                "/api/generate",
                {
                    "model": model,
                    "prompt": "Hi",
                    "stream": False,
                    "think": False,
                    "options": {"num_ctx": window, "num_predict": 1},
                    "keep_alive": "10m",
                },
            )
            row["load_seconds"] = round(time.monotonic() - started, 1)
            loaded = next(m for m in call("/api/ps")["models"] if m["name"] == model)
            row["size_gb"] = round(loaded["size"] / 1e9, 2)
            row["vram_gb"] = round(loaded["size_vram"] / 1e9, 2)
            row["on_gpu"] = round(loaded["size_vram"] / loaded["size"], 3)
            row["context_length"] = loaded.get("context_length")
            row["ok"] = bool(reply.get("done"))
        except Exception as error:  # a failed load is a result
            row["error"] = f"{type(error).__name__}: {error}"[:300]
        row.update(memory())
        print(json.dumps(row), flush=True)
        results.append(row)
unload_all()
(Path(__file__).parent / "sweep.json").write_text(json.dumps(results, indent=2) + "\n")
