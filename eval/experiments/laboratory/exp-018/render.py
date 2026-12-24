"""Experiment 018: condition C's environment description and skill for gpt-6.2-sol and gpt-6-luna.

    uv run python eval/experiments/laboratory/exp-018/render.py

Experiment 017's ``render.py``, unchanged, run for the two OpenAI models from the laboratory's own profiles
(``laboratory/profiles``): each model's name, window and output limit, with no speed figures (decision D3). Both
profiles have Experiment 017's common bounds (262,144 and 16,384), so the texts differ from qwen3.8-27b's only in the
model's name (``test_render`` checks this).

Writes ``rendered/<model>/environment.txt``, ``environment-web.txt`` (condition C) and
``skills/persistent-python/SKILL.md``.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
MODELS = ["gpt-6.2-sol", "gpt-6-luna"]
PROFILES = ROOT / "laboratory" / "profiles"

_spec = importlib.util.spec_from_file_location("exp017_render", HERE.parent / "exp-017" / "render.py")
assert _spec and _spec.loader
exp017_render = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp017_render)


def main() -> None:
    exp017_render.GARDEN = PROFILES
    exp017_render.MODELS = MODELS
    exp017_render.RENDERED = HERE / "rendered"
    exp017_render.main()


if __name__ == "__main__":
    main()
