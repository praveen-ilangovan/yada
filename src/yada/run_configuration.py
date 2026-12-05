"""What one run of a turn (an execution attempt) was built with: snapshots of its investigator and curator
configuration (product decision of 2026-12-05), recorded apart from the session's event log (``session_runs``).

A snapshot is the validated configuration, whole, as JSON, so that a later change to a profile never changes what was
recorded, and so that the models can be built from it again. It never holds a secret: a profile refuses one, the API
key is never read into it, and any credentials in a URL are removed.

- **Investigator:** ``{"profile": <the name or path it was selected by>, "configuration": <the ModelProfile, its
  curator table left out>}``.
- **Curator:** ``{"source": "profile" | "settings", "profile": <the profile's name or path, or None>, "configuration":
  <the CuratorProfile>}``. The command line's curator comes from its settings (``YADA_CURATOR_*`` and the fixed
  sampling), described as a ``CuratorProfile`` too.
"""

from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from yada.model_profile import CuratorProfile, ModelProfile, configured_profile
from yada.settings import Settings

CURATOR_SAMPLING: dict[str, Any] = {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "seed": 0}
"""The sampling a curator configured by settings is run with (the command line's and the benchmark's curator)."""


@dataclass(frozen=True, slots=True)
class RunConfiguration:
    """A run's investigator and curator snapshots."""

    investigator: dict[str, Any]
    curator: dict[str, Any]


def settings_curator(settings: Settings) -> CuratorProfile:
    """The curator ``settings`` configure (``YADA_CURATOR_*``, with the fixed sampling), as a curator profile."""
    return CuratorProfile(
        name=settings.curator_model,
        url=settings.curator_url,
        context_window=settings.curator_context_window,
        max_output_tokens=settings.curator_max_output_tokens,
        timeout_seconds=settings.curator_timeout,
        **CURATOR_SAMPLING,
    )


def investigator_snapshot(selected: str, profile: ModelProfile) -> dict[str, Any]:
    """The investigator ``profile`` (selected as ``selected``), without its curator table or any credentials."""
    return {
        "profile": selected,
        "configuration": _without_credentials(profile.model_dump(mode="json", exclude={"curator"})),
    }


def curator_snapshot(curator: CuratorProfile, profile: str | None) -> dict[str, Any]:
    """The curator ``curator``, from profile ``profile`` (``None``: from settings), without any credentials."""
    return {
        "source": "settings" if profile is None else "profile",
        "profile": profile,
        "configuration": _without_credentials(curator.model_dump(mode="json")),
    }


def settings_configuration(settings: Settings) -> RunConfiguration:
    """What a run configured by ``settings`` is built with (the command line's and the benchmark's runs): the selected
    profile as the investigator, and the settings' curator. Raises ``ModelProfileError`` as ``create_agent`` does."""
    profile = configured_profile(settings)
    assert settings.llm_profile is not None  # configured_profile refuses none
    return RunConfiguration(
        investigator_snapshot(settings.llm_profile, profile), curator_snapshot(settings_curator(settings), None)
    )


def _without_credentials(configuration: dict[str, Any]) -> dict[str, Any]:
    """``configuration`` with any user name or password removed from its ``url``."""
    url = configuration.get("url")
    if not isinstance(url, str):
        return configuration
    parts = urlsplit(url)
    if parts.username is None and parts.password is None:
        return configuration
    host = parts.hostname or ""
    netloc = f"{host}:{parts.port}" if parts.port is not None else host
    return {**configuration, "url": urlunsplit(parts._replace(netloc=netloc))}
