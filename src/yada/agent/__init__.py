"""YADA's reasoning agent: investigating a collection with an LLM and tools, resumable step by step.

- ``harness``: ``Agent``, the loop of one turn (independent of the CLI, the LLM provider and storage);
- ``events``: the turn's log, recorded as it happens, from which a turn resumes exactly;
- ``context``: the model's working context, built from the log within a token budget;
- ``refs``: the D/H/S keys the model names documents, sections and passages by, and cites;
- ``toolbox``: the tools (search, list, sections, navigation, read, notes, coverage, document metadata) over
  YADA's services, for one collection;
- ``eventlog``: ``list_events``, ``read_event``, ``search_events``, the session's events for the model and the
  curator (run by the harness).
- ``prompt``: the prompt's layers (instructions, environment, tools, conversation, investigation state),
  assembled in that order.

The investigation's memory (notes, content shown) is ``yada.investigation``'s: the agent
uses it through its interface, and records its changes in the log.
"""

from collections.abc import Callable, Mapping
from typing import Any

from yada.agent.budget import FixedBudget
from yada.agent.curation import Curator, OllamaCurator
from yada.agent.eventlog import EventLimits
from yada.agent.harness import Agent, AgentLimits, Observer, no_notices
from yada.agent.toolbox import CollectionToolbox, ToolLimits
from yada.database import create_db_engine
from yada.ids import CollectionId
from yada.investigation import create_investigation_memory
from yada.llm import LlmModelUnavailableError, llm_for_profile
from yada.model_profile import CuratorProfile, ModelProfileError, configured_profile
from yada.providers.ollama import http_transport
from yada.repositories.block_repository import BlockRepository
from yada.repositories.collection_repository import CollectionRepository
from yada.services.coverage_service import CoverageService
from yada.services.document_service import create_document_service
from yada.services.embedding_service import create_embedding_service
from yada.services.lexical_service import create_lexical_search_service
from yada.services.navigation_service import NavigationService
from yada.services.reading_service import ReadingService, ReadLimits
from yada.services.retrieval_service import create_retrieval_service
from yada.services.unit_service import create_unit_service
from yada.settings import Settings


def tool_limits(settings: Settings, prompt_tokens: int | None = None) -> ToolLimits:
    """The tools' limits configured in ``settings``; given a call's ``prompt_tokens``, the most one read may hold is
    kept to about half of it (two characters per prompt token), however large ``agent_read_chars_max`` is."""
    read_chars_max = settings.agent_read_chars_max
    if prompt_tokens is not None:
        read_chars_max = min(read_chars_max, prompt_tokens * 2)
    return ToolLimits(
        search_results=settings.agent_search_results,
        read_chars=settings.agent_read_chars,
        search_results_max=settings.agent_search_results_max,
        read_chars_max=max(settings.agent_read_chars, read_chars_max),
        documents_listed=settings.agent_documents_listed,
        documents_listed_max=settings.agent_documents_listed_max,
        read_before_max=settings.agent_read_before_max,
        children_listed=settings.agent_children_listed,
        children_listed_max=settings.agent_children_listed_max,
        preview_chars=settings.agent_preview_chars,
        blocks_listed=settings.agent_blocks_listed,
        blocks_listed_max=settings.agent_blocks_listed_max,
        feus_listed=settings.agent_feus_listed,
        feus_listed_max=settings.agent_feus_listed_max,
        sections_found=settings.agent_sections_found,
        sections_found_max=settings.agent_sections_found_max,
        sections_listed=settings.agent_sections_listed,
        sections_listed_max=settings.agent_sections_listed_max,
        coverage_listed=settings.agent_coverage_listed,
        coverage_listed_max=settings.agent_coverage_listed_max,
        notes_listed=settings.agent_notes_listed,
        notes_listed_max=settings.agent_notes_listed_max,
        note_chars_max=settings.agent_note_chars_max,
        note_title_chars_max=settings.agent_note_title_chars_max,
    )


def event_limits(settings: Settings, tools: ToolLimits) -> EventLimits:
    """The event tools' limits configured in ``settings``; a read holds what the tools' reads may (``tools``)."""
    return EventLimits(
        events_listed=settings.agent_events_listed,
        events_listed_max=settings.agent_events_listed_max,
        events_found=settings.agent_events_found,
        events_found_max=settings.agent_events_found_max,
        read_chars=tools.read_chars,
        read_chars_max=tools.read_chars_max,
        preview_chars=settings.agent_preview_chars,
    )


def create_toolbox(
    settings: Settings, collection_id: CollectionId, limits: ToolLimits | None = None
) -> CollectionToolbox:
    """The tools over collection ``collection_id``, with the services configured in ``settings`` and ``limits``
    (``tool_limits(settings)`` by default)."""
    return toolboxes(settings, limits)(collection_id)


def toolboxes(settings: Settings, limits: ToolLimits | None = None) -> Callable[[CollectionId], CollectionToolbox]:
    """Makes the tools over a collection, each time a new toolbox (whose own caches, e.g. documents' outlines, start
    empty), over services configured in ``settings`` made once and shared. They read the database on every call, but
    for the ``CoverageService``, which keeps each document's block structure once read, for as long as it is used (a
    document's blocks never change once stored)."""
    engine = create_db_engine(settings)
    documents = create_document_service(settings)
    navigation = NavigationService(documents, BlockRepository(engine))
    reading = ReadingService(documents, navigation, ReadLimits(settings.read_size_limit, settings.read_block_limit))
    collections = CollectionRepository(engine)
    retrieval = create_retrieval_service(settings)
    lexical = create_lexical_search_service(settings)
    units = create_unit_service(settings)
    embeddings = create_embedding_service(settings)
    coverage = CoverageService(documents, BlockRepository(engine))
    limits = limits or tool_limits(settings)

    def toolbox(collection_id: CollectionId) -> CollectionToolbox:
        return CollectionToolbox(
            collection_id,
            collections,
            retrieval,
            lexical,
            units,
            documents,
            embeddings,
            navigation,
            reading,
            coverage,
            limits,
        )

    return toolbox


def check_agent_settings(settings: Settings) -> None:
    """Refuse, without contacting anything, the model configuration ``settings`` give that ``create_agent`` would
    refuse: no profile selected, a profile that cannot be found or read, or one whose bounds leave no room for a call.
    Raises ``ModelProfileError`` (the last as one too: the profile cannot be used). What only a call can tell (the
    provider unreachable, the model missing, a wrong key) is left to the run."""
    profile = configured_profile(settings)
    try:
        FixedBudget().within(profile.context_window, profile.max_output_tokens)
    except LlmModelUnavailableError as error:
        raise ModelProfileError(str(error)) from None


def create_agent(settings: Settings, collection_id: CollectionId, observer: Observer = no_notices) -> Agent:
    """An ``Agent`` for collection ``collection_id`` with the model profile, tools and limits configured in
    ``settings``. Nothing is contacted until it runs; a profile that cannot be used is refused here
    (``ModelProfileError``, or ``LlmModelUnavailableError`` when its bounds leave no room for a call)."""
    profile = configured_profile(settings)
    budget = FixedBudget()  # the profile's bounds set every call's budget
    tools = tool_limits(settings, budget.within(profile.context_window, profile.max_output_tokens).prompt_tokens)
    limits = AgentLimits(
        settings.agent_max_steps,
        budget,
        events=event_limits(settings, tools),
    )
    key = settings.llm_api_key.get_secret_value() if settings.llm_api_key is not None else None
    return Agent(
        llm_for_profile(profile, key),
        create_toolbox(settings, collection_id, tools),
        limits,
        observer,
        lambda: create_investigation_memory(settings),
        create_curator(settings),
    )


CURATOR_SAMPLING = {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "seed": 0}
"""The sampling a curator configured by settings is run with (the command line's and the benchmark's curator)."""


def create_curator(settings: Settings) -> Curator:
    """The context curator configured in ``settings``: every agent has one (``context``)."""
    options = {
        "num_ctx": settings.curator_context_window,
        "num_predict": settings.curator_max_output_tokens,
        **CURATOR_SAMPLING,
    }
    return _ollama_curator(settings.curator_model, settings.curator_url, settings.curator_timeout, options)


def curator_for_profile(curator: CuratorProfile) -> Curator:
    """The context curator a model profile's ``curator`` table describes (product decision of 2026-12-05)."""
    return _ollama_curator(curator.name, str(curator.url), curator.timeout_seconds, curator.options())


def _ollama_curator(model: str, url: str, timeout: float, options: Mapping[str, Any]) -> OllamaCurator:
    """The one way a curator is made, from settings or from a profile."""
    return OllamaCurator(http_transport(url.rstrip("/"), timeout, "curator_url"), model, options)
