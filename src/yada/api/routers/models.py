"""The models a person can choose from, and the ones they last chose (product decision of 2026-12-05)."""

from fastapi import APIRouter

from yada.api.dependencies import ServicesDep
from yada.api.schemas import AvailabilityOut, ErrorOut, ModelOut, ModelPreferencesIn, ModelPreferencesOut
from yada.model_catalogue import Availability, Preferences

router = APIRouter(tags=["models"])


@router.get("/models", summary="The models to choose from: each model profile, and its availability")
def list_models(services: ServicesDep) -> list[ModelOut]:
    """Every model profile, in alphabetical order of display name: each can investigate, and one with a curator
    configuration can curate too. Availability is checked now, lightly: an Ollama model's server lists it; a hosted
    model has an API key configured. Nothing is monitored, and no model is called."""
    return [
        ModelOut(
            id=model.id,
            display_name=model.display_name,
            provider=model.provider,
            provider_name=model.provider_name,
            investigator=_availability(model.investigator),
            curator=_availability(model.curator) if model.curator is not None else None,
        )
        for model in services.models.models()
    ]


@router.get("/preferences/models", summary="The investigator and the curator selected")
def get_model_preferences(services: ServicesDep) -> ModelPreferencesOut:
    """Those last chosen, each still a model to choose from; otherwise the first of each list."""
    return _preferences(services.models.preferences())


@router.put(
    "/preferences/models",
    responses={422: {"model": ErrorOut}},
    summary="Remember the investigator, the curator or both, as chosen",
)
def set_model_preferences(body: ModelPreferencesIn, services: ServicesDep) -> ModelPreferencesOut:
    """Kept at once, for every conversation and after a restart; the one not given is kept. Refused (422) for a
    profile that is not a model to choose from, or a curator whose profile cannot curate."""
    return _preferences(services.models.choose(body.investigator, body.curator))


def _availability(availability: Availability) -> AvailabilityOut:
    return AvailabilityOut(model=availability.model, available=availability.available, reason=availability.reason)


def _preferences(preferences: Preferences) -> ModelPreferencesOut:
    return ModelPreferencesOut(investigator=preferences.investigator, curator=preferences.curator)
