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

from yada.exceptions import YadaException
from yada.model_profile import CuratorProfile, ModelProfile, ModelProfileError, configured_profile, load_model_profile
from yada.settings import Settings

CURATOR_SAMPLING: dict[str, Any] = {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "seed": 0}
"""The sampling a curator configured by settings is run with (the command line's and the benchmark's curator)."""


class SelectionError(YadaException):
    """A selection of models that cannot be used: a profile missing or invalid, or a curator that does not curate."""


@dataclass(frozen=True, slots=True)
class ModelSelection:
    """The models a person chose for a turn: the investigator's and the curator's profiles, by name."""

    investigator: str
    curator: str


@dataclass(frozen=True, slots=True)
class ResolvedModels:
    """What a run is built with, resolved once: the single source of its agent (``create_agent``) and of the snapshots
    recorded for it (``RunConfiguration.of``)."""

    investigator: ModelProfile
    investigator_profile: str
    """The name or path the investigator was selected by."""

    curator: CuratorProfile
    curator_profile: str | None
    """The profile the curator's table is from; ``None`` for the settings' curator (``YADA_CURATOR_*``)."""


@dataclass(frozen=True, slots=True)
class RunConfiguration:
    """A run's investigator and curator snapshots."""

    investigator: dict[str, Any]
    curator: dict[str, Any]

    @classmethod
    def of(cls, models: ResolvedModels) -> "RunConfiguration":
        """The snapshots of ``models``, exactly what the run is built with."""
        return cls(
            investigator_snapshot(models.investigator_profile, models.investigator),
            curator_snapshot(models.curator, models.curator_profile),
        )


def resolve_selection(selection: ModelSelection, settings: Settings) -> ResolvedModels:
    """The profiles ``selection`` names (in ``llm_profiles_dir``), read now. Raises ``SelectionError`` when one is
    missing or invalid, or when the curator's profile declares no curator table."""
    try:
        investigator = load_model_profile(selection.investigator, settings.llm_profiles_dir)
        curating = load_model_profile(selection.curator, settings.llm_profiles_dir)
    except ModelProfileError as error:
        raise SelectionError(str(error)) from error
    if curating.curator is None:
        raise SelectionError(f"model profile {selection.curator!r} cannot curate: it declares no curator table")
    return ResolvedModels(investigator, selection.investigator, curating.curator, selection.curator)


def resolve_settings(settings: Settings) -> ResolvedModels:
    """What ``settings`` configure (the command line's and the benchmark's runs): ``YADA_LLM_PROFILE``'s profile and
    the ``YADA_CURATOR_*`` curator. Raises ``ModelProfileError`` when no profile is selected or it cannot be read."""
    profile = configured_profile(settings)
    assert settings.llm_profile is not None  # configured_profile refuses none
    return ResolvedModels(profile, settings.llm_profile, settings_curator(settings), None)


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
    """The snapshots of what ``settings`` configure (``resolve_settings``)."""
    return RunConfiguration.of(resolve_settings(settings))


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
