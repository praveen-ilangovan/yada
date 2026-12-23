"""Experiment 017: Experiment 015's environment description and skill, with each model's own facts (decision D3).

    uv run python eval/experiments/laboratory/exp-017/render.py

Experiment 015's texts describe ``llm_query``'s model as qwen3.8-27b: its name, window, output limit and measured
speeds. The reviewers' decision D3 (2026-12-23):
- render each model's correct name, context window and output limit;
- omit the speed figures, consistently, for every model (qwen3.8-27b included).

**Changes:**
- ``environment.txt``: the model sentence of the "Model invocation" line, with the model's facts.
- ``SKILL.md``:
  - the "The model" bullet, with the model's facts. The rough character equivalent of the window is scaled from
    Experiment 015's figure (1,000,000 characters for 262,144 tokens);
  - in the "One at a time" bullet, the two sentences of measured speeds and the worked example, and the sentence
    "A short prompt with a short reply takes a few seconds", are removed. The rest of the bullet is kept.

Nothing else changes; ``render`` checks that each replaced passage occurs exactly once.

**Condition C** (A plus the web tools) uses A's description with two changes (``with_web``): the network line says
that the container has none and that the web tools are performed outside it, and one factual line describes the web
tools and their limits. Nothing says when or how to use them.

Writes ``rendered/<model>/environment.txt`` (A), ``environment-web.txt`` (C) and
``skills/persistent-python/SKILL.md`` (A and C).
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "src"))

from yada.model_profile import load_model_profile  # noqa: E402

GARDEN = ROOT / "config" / "models"
MODELS = ["gemma4-31b", "gpt-oss-20b", "qwen3.6-35b-a3b", "qwen3.8-27b"]
ENVIRONMENT = HERE.parent / "exp-015" / "environment.txt"
SKILL = ROOT / "laboratory" / "skills" / "persistent-python" / "SKILL.md"
RENDERED = HERE / "rendered"

ENVIRONMENT_MODEL = (
    "a language model (qwen3.8-27b, with a context window of 262,144 tokens and at most 16,384 output tokens including "
    "its reasoning)"
)
SKILL_MODEL = (
    "- **The model:** qwen3.8-27b. Its context window of 262,144 tokens "
    "(roughly 1,000,000 characters of English text)\n"
    "  holds the prompt and the reply together; the reply is at most 16,384 tokens, including the model's reasoning."
)
SKILL_SPEED = (
    "Calls run sequentially. Measured on this machine, the model reads a\n"
    "  prompt at about 200 tokens per second and writes its reply, reasoning included, at about 12"
    + chr(0x2013)
    + "15 tokens per second.\n"
    "  For example, a prompt of about 80,000 tokens (about 500,000 characters of plain words) took about 7 minutes "
    "to read,\n"
    "  and the reply of about 6,000 tokens another 12 minutes. A short prompt with a short reply takes a few seconds. "
    "The\n  time counts"
)
SKILL_NO_SPEED = "Calls run sequentially. The time counts"
CHARACTERS_PER_TOKEN = 1_000_000 / 262_144  # Experiment 015's figure for English text

# Condition C: the container's network line, and one factual line on the web tools after the model-invocation line
NETWORK = "- Network: none. DNS lookups and outbound connections fail."
NETWORK_C = (
    "- Network: none inside this environment. DNS lookups and outbound connections fail. (The web tools below are "
    "performed by the harness, outside this environment.)"
)
WEB_LINE = (
    "- Web: besides bash and python, two tools reach the public web through the harness. web_search(query, count) "
    "returns up to 10 results (title, URL and snippet) from the Tavily search API; a session may make at most 30 "
    "searches. "
    "web_read(url, offset) returns the text of an HTML or plain-text page whose URL appeared in this session's search "
    "results or as a link on a page read in this session, 16,384 bytes at a time from offset, with the text's full "
    "length; a session may make at most 60 reads. Pages are fetched with a 20-second limit, at most 5 MB, following "
    "robots.txt. Every web result is labelled as external web content: it comes from the public web, not from "
    "/documents."
)


def render(name: str) -> tuple[str, str]:
    environment = ENVIRONMENT.read_text(encoding="utf-8")
    skill = SKILL.read_text(encoding="utf-8")
    for text, part in ((environment, ENVIRONMENT_MODEL), (skill, SKILL_MODEL), (skill, SKILL_SPEED)):
        assert text.count(part) == 1, f"not found once: {part[:60]}"
    profile = load_model_profile(name, GARDEN)
    window, output = profile.context_window, profile.max_output_tokens
    characters = round(window * CHARACTERS_PER_TOKEN / 25_000) * 25_000
    model = (f"a language model ({name}, with a context window of {window:,} tokens and at most {output:,} output "
             "tokens including its reasoning)")  # fmt: skip
    bullet = (f"- **The model:** {name}. Its context window of {window:,} tokens (roughly {characters:,} characters of "
              "English text)\n  holds the prompt and the reply together; the reply is at most "
              f"{output:,} tokens, including the model's reasoning.")  # fmt: skip
    environment = environment.replace(ENVIRONMENT_MODEL, model)
    skill = skill.replace(SKILL_MODEL, bullet).replace(SKILL_SPEED, SKILL_NO_SPEED)
    return environment, skill


def with_web(environment: str) -> str:
    """Condition C's description: A's, with the network line qualified and the web line added."""
    lines = environment.splitlines(keepends=True)
    assert sum(1 for line in lines if line.rstrip("\n") == NETWORK) == 1, "the network line is not found once"
    invocation = [n for n, line in enumerate(lines) if line.startswith("- Model invocation:")]
    assert len(invocation) == 1, "the model invocation line is not found once"
    lines.insert(invocation[0] + 1, WEB_LINE + "\n")
    return "".join(NETWORK_C + "\n" if line.rstrip("\n") == NETWORK else line for line in lines)


def main() -> None:
    for name in MODELS:
        environment, skill = render(name)
        folder = RENDERED / name
        (folder / "skills" / "persistent-python").mkdir(parents=True, exist_ok=True)
        (folder / "environment.txt").write_text(environment, encoding="utf-8")
        (folder / "environment-web.txt").write_text(with_web(environment), encoding="utf-8")
        (folder / "skills" / "persistent-python" / "SKILL.md").write_text(skill, encoding="utf-8")
    print("rendered:", ", ".join(MODELS))


if __name__ == "__main__":
    main()
