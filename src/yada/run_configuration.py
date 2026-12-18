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

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from pydantic import ValidationError

from yada.exceptions import YadaException
from yada.model_profile import (
    CuratorProfile,
    ModelProfile,
    ModelProfileError,
    configured_profile,
    load_model_profile,
)
from yada.settings import LlmProvider, Settings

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

    curator_shown: "CuratorShown | None" = None
    """How the curator's profile shows its model (``None``: the settings' curator, or a snapshot recorded before)."""


@dataclass(frozen=True, slots=True)
class CuratorShown:
    """How a curator's profile shows its model: purely presentation, recorded with the curator's snapshot."""

    display_name: str | None
    provider_name: str | None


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
            curator_snapshot(models.curator, models.curator_profile, models.curator_shown),
        )


def resolve_selection(selection: ModelSelection, settings: Settings) -> ResolvedModels:
    """The profiles ``selection`` names (in ``llm_profiles_dir``), read now. Raises ``SelectionError`` when one is
    missing or invalid, or when the curator's profile declares no curator table."""
    curator, shown = _curator(selection.curator, settings)
    return ResolvedModels(
        _investigator(selection.investigator, settings), selection.investigator, curator, selection.curator, shown
    )


@dataclass(frozen=True, slots=True)
class ModelSubstitution:
    """The models a person chose to replace when resuming, either or both (``None``: keep that role's)."""

    investigator: str | None = None
    curator: str | None = None

    @property
    def empty(self) -> bool:
        return self.investigator is None and self.curator is None


def resolve_snapshot(investigator: dict[str, Any], curator: dict[str, Any]) -> ResolvedModels:
    """The models a run's recorded snapshots describe, rebuilt from them alone (no profile file is read). Raises
    ``SelectionError`` when they no longer validate (say, the profile schema changed since)."""
    try:
        return ResolvedModels(
            ModelProfile.model_validate(investigator["configuration"]),
            str(investigator["profile"]),
            CuratorProfile.model_validate(curator["configuration"]),
            curator.get("profile"),
            CuratorShown(curator.get("display_name"), curator.get("provider_name"))
            if "display_name" in curator or "provider_name" in curator
            else None,
        )
    except (KeyError, TypeError, ValidationError) as error:
        raise SelectionError(
            f"the configuration this turn last ran with can no longer be used ({error}): choose the models to resume "
            "with"
        ) from None


Recorded = tuple[dict[str, Any], dict[str, Any]]
"""A recorded run's investigator and curator snapshots."""


def resolve_resume(recorded: Recorded | None, substitution: ModelSubstitution, settings: Settings) -> ResolvedModels:
    """The models an unfinished turn resumes with: those its last run was recorded with (``recorded``: its investigator
    and curator snapshots), each role a person named in ``substitution`` replaced by that profile, read now. A turn
    with no recorded run (from before runs were recorded) resumes with the models named, both required. Raises
    ``SelectionError``."""
    if recorded is None:
        if substitution.investigator is None or substitution.curator is None:
            raise SelectionError(
                "this turn has no recorded configuration to resume with: name both the investigator and the curator"
            )
        return resolve_selection(ModelSelection(substitution.investigator, substitution.curator), settings)
    if substitution.investigator is not None and substitution.curator is not None:  # nothing kept from the snapshot
        return resolve_selection(ModelSelection(substitution.investigator, substitution.curator), settings)
    models = resolve_snapshot(*recorded)
    if substitution.investigator is not None:
        models = replace(
            models,
            investigator=_investigator(substitution.investigator, settings),
            investigator_profile=substitution.investigator,
        )
    if substitution.curator is not None:
        curator, shown = _curator(substitution.curator, settings)
        models = replace(models, curator=curator, curator_profile=substitution.curator, curator_shown=shown)
    return models


def substituted(selection: ModelSelection | None, substitution: ModelSubstitution) -> ModelSelection:
    """A question's ``selection`` with the roles named in ``substitution`` replaced, for asking it again. Raises
    ``SelectionError`` when it had no selection and both roles are not named."""
    if selection is None:
        if substitution.investigator is None or substitution.curator is None:
            raise SelectionError(
                "this question was asked without a selection to keep the models from: name both the investigator "
                "and the curator"
            )
        return ModelSelection(substitution.investigator, substitution.curator)
    return ModelSelection(
        substitution.investigator or selection.investigator, substitution.curator or selection.curator
    )


def _investigator(name: str, settings: Settings) -> ModelProfile:
    try:
        return load_model_profile(name, settings.llm_profiles_dir)
    except ModelProfileError as error:
        raise SelectionError(str(error)) from error


def _curator(name: str, settings: Settings) -> tuple[CuratorProfile, CuratorShown]:
    """Profile ``name``'s curator table, and how the profile shows its model."""
    try:
        curating = load_model_profile(name, settings.llm_profiles_dir)
    except ModelProfileError as error:
        raise SelectionError(str(error)) from error
    if curating.curator is None:
        raise SelectionError(f"model profile {name!r} cannot curate: it declares no curator table")
    return curating.curator, CuratorShown(curating.display_name, curating.provider_name)


def resolve_settings(settings: Settings) -> ResolvedModels:
    """What ``settings`` configure (the command line's and the benchmark's runs): ``YADA_LLM_PROFILE``'s profile and
    the ``YADA_CURATOR_*`` curator. Raises ``ModelProfileError`` when no profile is selected or it cannot be read."""
    profile = configured_profile(settings)
    assert settings.llm_profile is not None  # configured_profile refuses none
    return ResolvedModels(profile, settings.llm_profile, settings_curator(settings), None)


def settings_curator(settings: Settings) -> CuratorProfile:
    """The curator ``settings`` configure (``YADA_CURATOR_*``), as a curator profile: an Ollama curator with the fixed
    sampling (``CURATOR_SAMPLING``), or one behind OpenAI's Responses API (``curator_provider``) with the reasoning
    effort set (``curator_reasoning_effort``), on OpenAI's API unless ``curator_url`` is set."""
    if settings.curator_provider is LlmProvider.OLLAMA:
        return CuratorProfile(
            name=settings.curator_model,
            url=settings.curator_url,
            context_window=settings.curator_context_window,
            max_output_tokens=settings.curator_max_output_tokens,
            timeout_seconds=settings.curator_timeout,
            **CURATOR_SAMPLING,
        )
    return CuratorProfile(
        provider=settings.curator_provider,
        name=settings.curator_model,
        url=settings.curator_url if "curator_url" in settings.model_fields_set else None,
        context_window=settings.curator_context_window,
        max_output_tokens=settings.curator_max_output_tokens,
        reasoning_effort=settings.curator_reasoning_effort,
        timeout_seconds=settings.curator_timeout,
    )


def investigator_snapshot(selected: str, profile: ModelProfile) -> dict[str, Any]:
    """The investigator ``profile`` (selected as ``selected``), without its curator table or any credentials."""
    return {
        "profile": selected,
        "configuration": _without_credentials(profile.model_dump(mode="json", exclude={"curator"})),
    }


def execution_configuration(investigator: Mapping[str, Any]) -> dict[str, Any]:
    """What an investigator snapshot (``investigator_snapshot``) runs the model with: its configuration, without how
    it is shown (``display_name``, ``provider_name``) or which profile it was selected by. Two runs with the same are
    configured alike, whatever their profiles are called."""
    configuration = dict(investigator.get("configuration") or {})
    configuration.pop("display_name", None)
    configuration.pop("provider_name", None)
    return configuration


def curator_snapshot(curator: CuratorProfile, profile: str | None, shown: CuratorShown | None = None) -> dict[str, Any]:
    """The curator ``curator``, from profile ``profile`` (``None``: from settings), without any credentials; with the
    protocol it is run over (``provider``: the curator implementation's) and how its profile shows
    it (``shown``), when known."""
    snapshot: dict[str, Any] = {
        "source": "settings" if profile is None else "profile",
        "profile": profile,
        "provider": curator.provider.value,
        "configuration": _without_credentials(curator.recorded()),
    }
    if shown is not None:
        snapshot["display_name"] = shown.display_name
        snapshot["provider_name"] = shown.provider_name
    return snapshot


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
