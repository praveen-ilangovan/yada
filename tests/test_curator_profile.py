"""A curator built from a model profile's curator table is the curator the settings build (product decision of
2026-12-05): the evaluated curation configuration, declared in gemma4-31b's profile, is preserved."""

from typing import Any

import pytest

import yada.agent
from yada.agent import create_curator, curator_for_profile
from yada.agent.curation import OllamaCurator
from yada.model_profile import load_model_profile
from yada.settings import PROJECT_ROOT, Settings


def made(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Any, ...]]:
    """Each transport a curator is made with, as (url, timeout, setting named in its errors)."""
    transports: list[tuple[Any, ...]] = []

    def record(*arguments: Any) -> tuple[Any, ...]:
        transports.append(arguments)
        return arguments

    monkeypatch.setattr(yada.agent, "http_transport", record)
    return transports


def test_gemma4s_curator_table_builds_the_curator_the_settings_build(monkeypatch: pytest.MonkeyPatch) -> None:
    transports = made(monkeypatch)
    profile = load_model_profile("gemma4-31b", PROJECT_ROOT / "config" / "models")
    assert profile.curator is not None

    from_settings = create_curator(Settings(_env_file=None))
    from_profile = curator_for_profile(profile.curator)

    assert isinstance(from_settings, OllamaCurator) and isinstance(from_profile, OllamaCurator)
    assert (from_profile.model, from_profile.options) == (from_settings.model, from_settings.options)
    assert from_profile.options == {
        "num_ctx": 262_144, "num_predict": 24_000, "temperature": 0.6, "top_p": 0.95, "top_k": 20, "seed": 0,
    }  # fmt: skip
    assert transports == [("http://localhost:11434", 3600, "curator_url")] * 2
