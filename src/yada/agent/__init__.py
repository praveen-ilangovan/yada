"""YADA's reasoning agent: investigating a collection with an LLM and tools, resumable step by step.

- ``harness``: ``Agent``, the loop of one turn (independent of the CLI, the LLM provider and storage);
- ``events``: the turn's log, recorded as it happens, from which a turn resumes exactly;
- ``context``: the model's working context, built from the log within a token budget;
- ``refs``: the D/H/S keys the model names documents, sections and passages by, and cites;
- ``toolbox``: the tools (search, read, outline) over YADA's services, for one collection.
"""

from yada.agent.harness import Agent, AgentLimits, Observer, no_notices
from yada.agent.toolbox import CollectionToolbox, ToolLimits
from yada.database import create_db_engine
from yada.ids import CollectionId
from yada.llm import create_llm
from yada.repositories.block_repository import BlockRepository
from yada.repositories.collection_repository import CollectionRepository
from yada.services.document_service import create_document_service
from yada.services.navigation_service import NavigationService
from yada.services.reading_service import ReadingService, ReadLimits
from yada.services.retrieval_service import create_retrieval_service
from yada.settings import Settings


def create_toolbox(settings: Settings, collection_id: CollectionId) -> CollectionToolbox:
    """The tools over collection ``collection_id``, with the services and limits configured in ``settings``."""
    engine = create_db_engine(settings)
    documents = create_document_service(settings)
    navigation = NavigationService(documents, BlockRepository(engine))
    reading = ReadingService(documents, navigation, ReadLimits(settings.read_size_limit, settings.read_block_limit))
    limits = ToolLimits(settings.agent_search_results, settings.agent_read_chars, settings.agent_outline_sections)
    return CollectionToolbox(
        collection_id, CollectionRepository(engine), create_retrieval_service(settings), navigation, reading, limits
    )


def create_agent(settings: Settings, collection_id: CollectionId, observer: Observer = no_notices) -> Agent:
    """An ``Agent`` for collection ``collection_id`` with the LLM, tools and limits configured in ``settings``.
    Nothing is contacted until it runs."""
    limits = AgentLimits(settings.agent_max_steps, settings.llm_max_output_tokens)
    return Agent(create_llm(settings), create_toolbox(settings, collection_id), limits, observer)
