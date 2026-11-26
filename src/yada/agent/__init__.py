"""YADA's reasoning agent: investigating a collection with an LLM and tools, resumable step by step.

- ``harness``: ``Agent``, the loop of one turn (independent of the CLI, the LLM provider and storage);
- ``events``: the turn's log, recorded as it happens, from which a turn resumes exactly;
- ``context``: the model's working context, built from the log within a token budget;
- ``refs``: the D/H/S keys the model names documents, sections and passages by, and cites;
- ``toolbox``: the tools (search, list, outline, navigate, read, notes, coverage, document metadata) over
  YADA's services, for one collection;
- ``recall``: ``investigation_history``, the session's history for the model (run by the harness).
- ``prompt``: the prompt's layers (instructions, environment, tools, conversation, investigation state),
  assembled in that order.

The investigation's memory (findings, questions, examined content) is ``yada.investigation``'s: the agent
uses it through its interface, and records its changes in the log.
"""

from yada.agent.harness import Agent, AgentLimits, Observer, no_notices
from yada.agent.recall import HistoryLimits
from yada.agent.toolbox import CollectionToolbox, ToolLimits
from yada.database import create_db_engine
from yada.ids import CollectionId
from yada.investigation import create_investigation_memory
from yada.llm import create_llm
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


def tool_limits(settings: Settings) -> ToolLimits:
    """The tools' limits configured in ``settings``; the most one read may hold is kept to about half the model's
    context (two characters per context token), however large ``agent_read_chars_max`` is."""
    return ToolLimits(
        settings.agent_search_results,
        settings.agent_read_chars,
        settings.agent_outline_sections,
        settings.agent_search_results_max,
        max(settings.agent_read_chars, min(settings.agent_read_chars_max, settings.llm_context_tokens * 2)),
    )


def create_toolbox(settings: Settings, collection_id: CollectionId) -> CollectionToolbox:
    """The tools over collection ``collection_id``, with the services and limits configured in ``settings``."""
    engine = create_db_engine(settings)
    documents = create_document_service(settings)
    navigation = NavigationService(documents, BlockRepository(engine))
    reading = ReadingService(documents, navigation, ReadLimits(settings.read_size_limit, settings.read_block_limit))
    limits = tool_limits(settings)
    return CollectionToolbox(
        collection_id,
        CollectionRepository(engine),
        create_retrieval_service(settings),
        create_lexical_search_service(settings),
        create_unit_service(settings),
        documents,
        create_embedding_service(settings),
        navigation,
        reading,
        CoverageService(documents),
        limits,
    )


def create_agent(settings: Settings, collection_id: CollectionId, observer: Observer = no_notices) -> Agent:
    """An ``Agent`` for collection ``collection_id`` with the LLM, tools and limits configured in ``settings``.
    Nothing is contacted until it runs."""
    tools = tool_limits(settings)
    limits = AgentLimits(
        settings.agent_max_steps,
        settings.llm_max_output_tokens,
        history=HistoryLimits(tools.read_chars, tools.read_chars_max),
    )
    return Agent(
        create_llm(settings),
        create_toolbox(settings, collection_id),
        limits,
        observer,
        lambda: create_investigation_memory(settings),
    )
