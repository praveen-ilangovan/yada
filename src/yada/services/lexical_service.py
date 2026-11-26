"""Collection-scoped lexical search: the stored units (FEUs) of a collection's documents that contain given words.

The counterpart of ``RetrievalService`` (semantic search) over the same units: a result is a stored unit, with its
text, spans, pages and section ancestry, found by the same ID, so either search names the same passage the same
way. Unlike semantic search it is exhaustive: it reports how many units match in all, and pages through them (by
relevance, or in document order to go through every occurrence), with how often the words occur in each unit.

A search covers the collection's documents (some of them, when given; one section of one of them, when given). A
document of the collection without stored units is not searched, and is reported (``unindexed``) rather than
silently missed.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import Engine

from yada.database import create_db_engine
from yada.ids import BlockId, CollectionId, DocumentId
from yada.lexical import (
    LexicalMode,
    LexicalOrder,
    LexicalSearch,
    LexicalSearchError,
    StaleLexicalIndexError,
    create_lexical_search,
    occurrences,
    words,
)
from yada.models import Collection, Document
from yada.repositories.collection_repository import CollectionRepository
from yada.repositories.document_repository import DocumentRepository
from yada.services.unit_service import UnitService, create_unit_service
from yada.settings import Settings
from yada.units import EmbeddingUnit


@dataclass(frozen=True, slots=True)
class LexicalHit:
    """One matching unit: its rank in the whole result (1 first), its relevance (BM25, higher is better, comparable
    within one search), its document, the unit, and how many times the phrase, or any of the words, occurs in it."""

    rank: int
    score: float
    document: Document
    unit: EmbeddingUnit
    occurrences: int


@dataclass(frozen=True, slots=True)
class LexicalResults:
    collection: Collection
    query: str
    words: tuple[str, ...]
    """The words looked for, as they are matched (normalised, folded)."""
    terms: tuple[tuple[str, ...], ...]
    """For each word, the indexed terms it matched (its stem, when stemming; its variants, when fuzzy)."""
    stemmed: bool
    fuzzy: bool
    mode: LexicalMode
    order: LexicalOrder
    total: int
    """How many units match in all, in scope."""
    offset: int
    searched: tuple[DocumentId, ...]
    unindexed: tuple[DocumentId, ...]
    """The documents in scope that have no stored units, so were not searched."""
    results: tuple[LexicalHit, ...]
    section_id: BlockId | None = None

    @property
    def more(self) -> bool:
        """Whether matching units follow this page."""
        return self.offset + len(self.results) < self.total


class LexicalSearchService:
    """Searches collections' stored units for words, with a ``LexicalSearch``."""

    def __init__(
        self,
        collections: CollectionRepository,
        documents: DocumentRepository,
        units: UnitService,
        search: LexicalSearch,
        engine: Engine,
    ) -> None:
        self._engine = engine
        self._collections = collections
        self._documents = documents
        self._units = units
        self._search = search

    def search(
        self,
        collection_id: CollectionId,
        query: str,
        mode: LexicalMode = LexicalMode.WORDS,
        limit: int = 10,
        offset: int = 0,
        document_ids: Sequence[DocumentId] | None = None,
        section_id: BlockId | None = None,
        order: LexicalOrder = LexicalOrder.RELEVANCE,
        stemmed: bool = False,
        fuzzy: bool = False,
    ) -> LexicalResults:
        """The units of collection ``collection_id``'s documents containing ``query``'s words in ``mode`` (by stem
        when ``stemmed``; with spelling variants when ``fuzzy``): ``limit`` of them from ``offset`` in ``order``, and
        how many match in all. Pages are deterministic: they neither skip nor repeat a unit while the index is
        unchanged. Of ``document_ids`` only, when given (each
        must be in the collection); of section ``section_id`` only, when given (``document_ids`` must then be its
        one document).

        Raises ``CollectionNotFoundError``, ``LexicalSearchError`` (no words, a limit or offset out of range, a scope
        outside the collection) or ``StaleLexicalIndexError`` (an index row without its unit).
        """
        found_words = tuple(words(query))
        if not found_words:
            raise LexicalSearchError("the query has no words to look for")
        collection = self._collections.get(collection_id)
        members = self._collections.document_ids(collection.id)
        scope = list(members)
        if document_ids is not None:
            outside = [d for d in document_ids if d not in members]
            if outside:
                raise LexicalSearchError(f"not in collection {collection.id!r}: {', '.join(map(repr, outside))}")
            scope = [d for d in members if d in set(document_ids)]
        if section_id is not None and len(scope) != 1:
            raise LexicalSearchError("a search within a section needs the section's document, and only it")
        searched = [d for d in scope if self._units.exists(d)]
        unindexed = tuple(d for d in scope if d not in searched)
        page = self._search.search(found_words, mode, searched, limit, offset, section_id, order, stemmed, fuzzy)
        units = self._units.get_many([match.unit_id for match in page.matches])
        documents = {d: self._documents.get(d) for d in dict.fromkeys(m.document_id for m in page.matches)}
        results = []
        for rank, match in enumerate(page.matches, start=offset + 1):
            unit = units.get(match.unit_id)
            if unit is None or unit.document_id != match.document_id:
                raise StaleLexicalIndexError(f"the lexical index names unit {match.unit_id!r}, which is not stored")
            count = occurrences(unit.text, page.terms, mode, stemmed)
            results.append(LexicalHit(rank, match.score, documents[match.document_id], unit, count))
        return LexicalResults(
            collection,
            query,
            found_words,
            page.terms,
            stemmed,
            fuzzy,
            LexicalMode(mode),
            LexicalOrder(order),
            page.total,
            offset,
            tuple(searched),
            unindexed,
            tuple(results),
            section_id,
        )

    def rebuild(self) -> int:
        """Rebuild the lexical index from the stored units alone (no documents read, nothing embedded), in one
        transaction. Returns how many units are indexed."""
        with self._engine.begin() as connection:
            return self._search.rebuild(connection)


def create_lexical_search_service(settings: Settings) -> LexicalSearchService:
    """A ``LexicalSearchService`` over the configured database, with the configured lexical-search provider."""
    engine = create_db_engine(settings)
    return LexicalSearchService(
        CollectionRepository(engine),
        DocumentRepository(engine),
        create_unit_service(settings),
        create_lexical_search(settings, engine),
        engine,
    )
