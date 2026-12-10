"""The models a person can choose from, and the ones they last chose (product decision of 2026-12-05).

The catalogue is the backend's model profiles (``config/models/``), each shown by its ``display_name`` (its profile's
name when it has none), in alphabetical order of that name. Every profile can investigate; one with a curator table
can curate too. A profile that cannot be read is left out (it could not be selected).

Availability is a lightweight check made when the catalogue is read, never in the background and never by calling a
model: for an Ollama model, whether its server lists it (one request per server); for a hosted one, only whether an API
key is configured. It informs a choice and never prevents an attempt.

The preferences are the investigator and the curator last chosen, kept in the database (one row) as soon as they are
chosen. Before any is (or when one chosen has since gone), the first of each list is the selection.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Engine
from sqlmodel import Session

from yada.model_profile import DEFAULT_OLLAMA_URL, ModelProfile, ModelProfileError, load_model_profile
from yada.models import ModelPreferences
from yada.providers.ollama import OllamaError, http_transport
from yada.run_configuration import SelectionError
from yada.settings import LlmProvider, Settings

logger = logging.getLogger(__name__)

AVAILABILITY_TIMEOUT = 2.0
"""Seconds to wait for an Ollama server's list of models when the catalogue is read."""


@dataclass(frozen=True, slots=True)
class Availability:
    """Whether a model can be used, as far as a lightweight check tells, and if not, why."""

    model: str
    available: bool
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class CatalogueModel:
    """One model profile as a person chooses it."""

    id: str
    """The profile's name: what a selection names."""
    display_name: str
    provider: str
    """The integration protocol (``ModelProfile.provider``)."""
    provider_name: str | None
    """Who provides the model, as configured (``ModelProfile.provider_name``); ``None``: not configured."""
    investigator: Availability
    curator: Availability | None
    """As the curator, for a profile with a curator table; ``None``: it does not curate."""


@dataclass(frozen=True, slots=True)
class Preferences:
    """The investigator and the curator selected (``None``: there is no model to select)."""

    investigator: str | None
    curator: str | None


class ModelCatalogue:
    """The profiles to choose from, their availability, and the selection remembered."""

    def __init__(
        self, settings: Settings, engine: Engine, servers: Any = None, clock: Any = lambda: datetime.now(UTC)
    ) -> None:
        """``servers`` lists an Ollama server's models (its URL to their names and digests): the server's own list by
        default (``/api/tags``)."""
        self._settings = settings
        self._engine = engine
        self._servers = servers or _listed
        self._clock = clock

    def profiles(self) -> list[tuple[str, ModelProfile]]:
        """Every readable profile, by name, in alphabetical order of display name."""
        directory = self._settings.llm_profiles_dir
        found = []
        for path in sorted(directory.glob("*.toml")) if directory.is_dir() else []:
            try:
                found.append((path.stem, load_model_profile(path.stem, directory)))
            except ModelProfileError as error:
                logger.warning("model profile %s left out of the catalogue: %s", path.stem, error)
        return sorted(found, key=lambda entry: (_display(*entry).casefold(), entry[0]))

    def models(self) -> list[CatalogueModel]:
        """The catalogue, each model's availability checked now."""
        profiles = self.profiles()
        listings: dict[str, dict[str, str] | str] = {}

        def ollama(model: str, url: str, revision: str | None) -> Availability:
            if url not in listings:
                listings[url] = self._servers(url)
            listed = listings[url]
            if isinstance(listed, str):
                return Availability(model, False, listed)
            digest = listed.get(model) or listed.get(f"{model}:latest")
            if digest is None:
                return Availability(model, False, f"Ollama at {url} does not have {model} (ollama pull {model})")
            if revision is not None and not digest.startswith(revision):
                return Availability(model, False, f"Ollama at {url} has another revision of {model}")
            return Availability(model, True)

        def investigator(profile: ModelProfile) -> Availability:
            if profile.provider is LlmProvider.OLLAMA:
                url = str(profile.url).rstrip("/") if profile.url is not None else DEFAULT_OLLAMA_URL
                return ollama(profile.name, url, profile.revision)
            if self._settings.llm_api_key is None:
                return Availability(profile.name, False, "no API key is configured (YADA_LLM_API_KEY)")
            return Availability(profile.name, True)

        return [
            CatalogueModel(
                name,
                _display(name, profile),
                profile.provider.value,
                profile.provider_name.strip() if profile.provider_name else None,
                investigator(profile),
                ollama(profile.curator.name, str(profile.curator.url).rstrip("/"), None) if profile.curator else None,
            )
            for name, profile in profiles
        ]

    def preferences(self) -> Preferences:
        """The investigator and curator remembered, each still in the catalogue; otherwise the first of its list."""
        profiles = self.profiles()
        investigators = [name for name, _ in profiles]
        curators = [name for name, profile in profiles if profile.curator is not None]
        with Session(self._engine) as session:
            stored = session.get(ModelPreferences, 1)
        chosen_investigator = stored.investigator if stored is not None else None
        chosen_curator = stored.curator if stored is not None else None
        return Preferences(
            chosen_investigator if chosen_investigator in investigators else next(iter(investigators), None),
            chosen_curator if chosen_curator in curators else next(iter(curators), None),
        )

    def choose(self, investigator: str | None = None, curator: str | None = None) -> Preferences:
        """Remember ``investigator``, ``curator`` or both as the selection (the other kept). Raises ``SelectionError``
        for a profile that is not in the catalogue, or a curator whose profile does not curate."""
        profiles = dict(self.profiles())
        if investigator is not None and investigator not in profiles:
            raise SelectionError(f"model profile {investigator!r} is not in the catalogue")
        if curator is not None:
            if curator not in profiles:
                raise SelectionError(f"model profile {curator!r} is not in the catalogue")
            if profiles[curator].curator is None:
                raise SelectionError(f"model profile {curator!r} cannot curate: it declares no curator table")
        current = self.preferences()
        chosen = Preferences(investigator or current.investigator, curator or current.curator)
        with Session(self._engine) as session, session.begin():
            row = session.get(ModelPreferences, 1) or ModelPreferences(id=1)
            row.investigator, row.curator, row.updated_at = chosen.investigator, chosen.curator, self._clock()
            session.add(row)
        return chosen


def _display(name: str, profile: ModelProfile) -> str:
    return profile.display_name.strip() if profile.display_name else name


def _listed(url: str) -> dict[str, str] | str:
    """The models an Ollama server lists (their names to their digests), or why it could not be asked."""
    try:
        reply = http_transport(url, AVAILABILITY_TIMEOUT, "the profile's url")("GET", "/api/tags", None)
    except OllamaError as error:
        return str(error)
    return {
        str(entry.get("name")): str(entry.get("digest", ""))
        for entry in reply.get("models", [])
        if isinstance(entry, dict) and entry.get("name")
    }
