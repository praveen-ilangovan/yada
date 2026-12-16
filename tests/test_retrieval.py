"""Retrieval: exact cosine search over one spec's vectors, scoped to a collection, with provenance.

Embeddings come from a keyword-counting fake, so which unit is most similar to a query is known.
"""

import math
import random
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import pytest
from sqlalchemy import Engine

from yada.embeddings import DocumentEmbeddings, EmbeddingError, EmbeddingModel, EmbeddingSpec, UnitEmbedding
from yada.ids import DocumentId, SpecId, derived_id, new_id
from yada.models import Document, FileType, SourceType
from yada.providers.search.exact import ExactCosineSearch
from yada.providers.search.fts5 import Fts5LexicalSearch
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockRepository
from yada.repositories.collection_repository import CollectionNotFoundError, CollectionRepository
from yada.repositories.document_repository import DocumentRepository
from yada.repositories.embedding_repository import EmbeddingRepository, EmbeddingsNotFoundError
from yada.repositories.unit_repository import UnitRepository
from yada.search import VectorSearchError
from yada.services.collection_service import CollectionService
from yada.services.document_service import DocumentService
from yada.services.embedding_service import EmbeddingService
from yada.services.retrieval_service import (
    InvalidSearchError,
    NothingToSearchError,
    RetrievalService,
    StaleEmbeddingsError,
)
from yada.services.unit_service import UnitService

KEYWORDS = ("bert", "privacy", "requests")
MODEL = EmbeddingModel("fake", "keywords", "0" * 64, len(KEYWORDS) + 1, 2048)
INSTRUCTION = "Instruct: find\nQuery:"


class KeywordEmbedder:
    """A vector of keyword counts (plus a constant, so no vector is zero); records what it embeds."""

    def __init__(self) -> None:
        self.models = [MODEL]
        self.texts: list[str] = []

    def model(self) -> EmbeddingModel:
        return self.models.pop(0) if len(self.models) > 1 else self.models[0]

    def embed(self, texts: Sequence[str]) -> list[tuple[float, ...]]:
        self.texts += texts
        return [(*(float(text.lower().count(word)) for word in KEYWORDS), 0.1) for text in texts]


# --- exact cosine search ---------------------------------------------------------------------

SPEC = EmbeddingSpec(replace(MODEL, dimensions=2), "")
OTHER = replace(SPEC, document_instruction="Represent: ")


def stored(engine: Engine, spec: EmbeddingSpec, *vectors: tuple[float, float]) -> DocumentId:
    document = Document(storage_id=new_id(), source_type=SourceType.FILE, location="x.md", file_type=FileType.MD)
    document_id = DocumentRepository(engine).create(document).id
    units = tuple(UnitEmbedding(derived_id(document_id, str(n)), n, v) for n, v in enumerate(vectors))
    EmbeddingRepository(engine).save(DocumentEmbeddings(document_id, spec, units))
    return document_id


def test_exact_search_ranks_by_cosine_similarity_within_one_spec_and_the_given_documents(engine: Engine) -> None:
    first = stored(engine, SPEC, (1.0, 0.0), (1.0, 1.0))
    second = stored(engine, SPEC, (0.0, 1.0), (2.0, 0.1))
    outside = stored(engine, SPEC, (1.0, 0.0))  # as similar as can be, but not among the documents searched
    stored(engine, OTHER, (1.0, 0.0))  # another spec: never compared
    search = ExactCosineSearch(EmbeddingRepository(engine))

    matches = search.search((1.0, 0.0), SPEC.id, [first, second], limit=3)

    assert [(m.document_id, m.position) for m in matches] == [(first, 0), (second, 1), (first, 1)]
    assert matches[0].score == pytest.approx(1.0)
    assert matches[1].score == pytest.approx(2.0 / math.hypot(2.0, 0.1), rel=1e-6)
    assert matches[2].score == pytest.approx(1 / math.sqrt(2), rel=1e-6)
    assert outside not in {m.document_id for m in search.search((1.0, 0.0), SPEC.id, [first, second], 10)}


def test_equal_scores_are_ranked_by_document_then_position(engine: Engine) -> None:
    first, second = stored(engine, SPEC, (1.0, 0.0), (2.0, 0.0)), stored(engine, SPEC, (3.0, 0.0))
    search = ExactCosineSearch(EmbeddingRepository(engine))

    matches = search.search((1.0, 0.0), SPEC.id, [second, first], limit=10)

    assert [(m.document_id, m.position) for m in matches] == sorted([(first, 0), (first, 1), (second, 0)])


def test_exact_search_can_be_kept_to_given_units(engine: Engine) -> None:
    first = stored(engine, SPEC, (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
    search = ExactCosineSearch(EmbeddingRepository(engine))
    kept = {derived_id(first, "1"), derived_id(first, "2")}

    matches = search.search((1.0, 0.0), SPEC.id, [first], limit=10, unit_ids=kept)

    assert [m.position for m in matches] == [1, 2]  # the best unit, 0, is not among those given
    assert search.search((1.0, 0.0), SPEC.id, [first], limit=10, unit_ids=set()) == []


def test_equal_scores_at_the_limit_are_cut_by_document_then_position(engine: Engine) -> None:
    first = stored(engine, SPEC, (0.0, 1.0), (1.0, 2.0), (1.0, 2.0))
    second = stored(engine, SPEC, (1.0, 2.0), (1.0, 0.0))
    search = ExactCosineSearch(EmbeddingRepository(engine))

    matches = search.search((1.0, 1.0), SPEC.id, [first, second], limit=2)  # three identical vectors: equal scores

    assert [(m.document_id, m.position) for m in matches] == sorted([(first, 1), (first, 2), (second, 0)])[:2]
    assert matches[0].score == matches[1].score


def test_near_equal_scores_are_ranked_by_score_not_by_the_tie_break(engine: Engine) -> None:
    first = stored(engine, SPEC, (1.0, 1e-4))  # first by document, but a hair less similar
    second = stored(engine, SPEC, (1.0, 0.99e-4))
    search = ExactCosineSearch(EmbeddingRepository(engine))

    matches = search.search((1.0, 0.0), SPEC.id, sorted([first, second]), limit=2)

    assert 0 < matches[0].score - matches[1].score < 1e-8
    assert [m.document_id for m in matches] == [second, first]


def test_a_zero_vector_has_no_direction_and_scores_zero(engine: Engine) -> None:
    document = stored(engine, SPEC, (0.0, 0.0), (-1.0, 0.0), (1.0, 0.0))
    search = ExactCosineSearch(EmbeddingRepository(engine))

    matches = search.search((1.0, 0.0), SPEC.id, [document], limit=3)

    assert [(m.position, m.score) for m in matches] == [(2, 1.0), (0, 0.0), (1, -1.0)]


def wide(dimensions: int) -> EmbeddingSpec:
    return EmbeddingSpec(replace(MODEL, name=f"wide-{dimensions}", dimensions=dimensions), "")


def stored_many(engine: Engine, spec: EmbeddingSpec, vectors: Sequence[Sequence[float]]) -> DocumentId:
    document = Document(storage_id=new_id(), source_type=SourceType.FILE, location="x.md", file_type=FileType.MD)
    document_id = DocumentRepository(engine).create(document).id
    units = tuple(UnitEmbedding(derived_id(document_id, str(n)), n, tuple(v)) for n, v in enumerate(vectors))
    EmbeddingRepository(engine).save(DocumentEmbeddings(document_id, spec, units))
    return document_id


def correctly_rounded(
    query: Sequence[float], vectors: dict[tuple[DocumentId, int], tuple[float, ...]], limit: int
) -> list[tuple[DocumentId, int, float]]:
    """The ranking as it was computed before scoring was vectorised: correctly rounded sums (``math.fsum``)."""
    query_norm = math.sqrt(math.fsum(x * x for x in query))
    scored = []
    for (document_id, position), vector in vectors.items():
        norm = math.sqrt(math.fsum(x * x for x in vector))
        dot = math.fsum(q * v for q, v in zip(query, vector, strict=True))
        scored.append((dot / (query_norm * norm) if norm else 0.0, document_id, position))
    best = sorted(scored, key=lambda s: (-s[0], s[1], s[2]))[:limit]
    return [(document_id, position, score) for score, document_id, position in best]


def test_the_ranking_is_the_correctly_rounded_one_and_identical_vectors_tie_exactly(engine: Engine) -> None:
    spec, rng = wide(64), random.Random(7)
    as_stored: dict[tuple[DocumentId, int], tuple[float, ...]] = {}
    documents = []
    for _ in range(3):
        vectors = [tuple(rng.gauss(0, 1) for _ in range(64)) for _ in range(150)]
        vectors[10] = vectors[20] = vectors[0]  # duplicates: exact ties, wherever they sit
        vectors[30] = tuple(0.0 for _ in range(64))
        document_id = stored_many(engine, spec, vectors)
        documents.append(document_id)
        units = EmbeddingRepository(engine).get(document_id, spec.id).units  # as stored: rounded to 32 bits
        as_stored.update(((document_id, unit.position), unit.vector) for unit in units)
    search = ExactCosineSearch(EmbeddingRepository(engine))

    for query in [as_stored[(documents[0], 0)], *(tuple(rng.gauss(0, 1) for _ in range(64)) for _ in range(20))]:
        matches = search.search(query, spec.id, documents, limit=len(as_stored))
        reference = correctly_rounded(query, as_stored, len(as_stored))

        assert [(m.document_id, m.position) for m in matches] == [(d, p) for d, p, _ in reference]
        assert max(abs(m.score - r[2]) for m, r in zip(matches, reference, strict=True)) < 1e-12
    query = as_stored[(documents[0], 0)]
    tied = {(m.document_id, m.position): m.score for m in search.search(query, spec.id, documents, len(as_stored))}
    for document_id in documents:
        assert tied[(document_id, 0)] == tied[(document_id, 10)] == tied[(document_id, 20)]  # bit for bit


def test_a_unit_scores_the_same_whichever_units_are_searched_with_it(engine: Engine) -> None:
    spec, rng = wide(37), random.Random(11)
    document_id = stored_many(engine, spec, [[rng.gauss(0, 1) for _ in range(37)] for _ in range(101)])
    search = ExactCosineSearch(EmbeddingRepository(engine))
    query = [rng.gauss(0, 1) for _ in range(37)]

    everything = {m.unit_id: m.score for m in search.search(query, spec.id, [document_id], limit=101)}
    for kept in ({derived_id(document_id, "57")}, {derived_id(document_id, str(n)) for n in range(3, 101, 7)}):
        within = search.search(query, spec.id, [document_id], limit=101, unit_ids=kept)
        assert {m.unit_id: m.score for m in within} == {u: everything[u] for u in kept}  # bit for bit


def test_a_query_that_cannot_be_compared_is_refused(engine: Engine) -> None:
    document_id = stored(engine, SPEC, (1.0, 0.0))
    search = ExactCosineSearch(EmbeddingRepository(engine))

    with pytest.raises(VectorSearchError, match="3 dimensions"):
        search.search((1.0, 0.0, 0.0), SPEC.id, [document_id], 1)
    with pytest.raises(VectorSearchError, match="no direction"):
        search.search((0.0, 0.0), SPEC.id, [document_id], 1)
    with pytest.raises(VectorSearchError, match="positive"):
        search.search((1.0, 0.0), SPEC.id, [document_id], 0)
    with pytest.raises(EmbeddingsNotFoundError):
        search.search((1.0, 0.0), SpecId("unknown"), [document_id], 1)


# --- collection-scoped retrieval -----------------------------------------------------------


class Setup:
    def __init__(self, engine: Engine, tmp_path: Path, budget: int = 512) -> None:
        self.engine, self.tmp_path = engine, tmp_path
        self.documents = DocumentService(
            DocumentRepository(engine), BlockRepository(engine), LocalDocumentStorage(tmp_path / "docs")
        )
        self.units = UnitService(self.documents, UnitRepository(engine, [Fts5LexicalSearch(engine)]), budget)
        self.embedder = KeywordEmbedder()
        self.embedding = self.embedding_service()
        self.collections = CollectionService(
            CollectionRepository(engine),
            DocumentRepository(engine),
            BlockRepository(engine),
            EmbeddingRepository(engine),
        )
        self.retrieval = RetrievalService(
            CollectionRepository(engine),
            DocumentRepository(engine),
            EmbeddingRepository(engine),
            self.units,
            self.embedding,
            ExactCosineSearch(EmbeddingRepository(engine)),
        )

    def embedding_service(self, document_instruction: str = "") -> EmbeddingService:
        return EmbeddingService(
            self.units,
            self.embedder,
            EmbeddingRepository(self.engine),
            document_instruction=document_instruction,
            query_instruction=INSTRUCTION,
        )

    def document(self, name: str, text: str, embed_with: EmbeddingService | None = None) -> DocumentId:
        """Ingested as ``yada ingest`` does: stored, parsed, its units generated and stored, embedded."""
        source = self.tmp_path / name
        source.write_text(text)
        document_id = self.documents.ingest(str(source), SourceType.FILE)
        self.documents.parse(document_id)
        self.units.generate(document_id)
        (embed_with or self.embedding).embed_document(document_id)
        return document_id


@pytest.fixture
def setup(engine: Engine, tmp_path: Path) -> Setup:
    return Setup(engine, tmp_path)


BERT = "# BERT\n\nBERT is pre-trained with masked tokens. BERT is bidirectional.\n\n# Results\n\nGood results.\n"
PRIVACY = "# Privacy Act\n\nThe privacy principles. Privacy of personal information.\n"
REQUESTS = "# Requests\n\nRequests is an HTTP library: requests made simple.\n"


def test_a_collection_is_searched_for_its_documents_most_similar_units_with_their_provenance(setup: Setup) -> None:
    bert, privacy = setup.document("bert.md", BERT), setup.document("privacy.md", PRIVACY)
    collection = setup.collections.create("Research", [bert, privacy])
    setup.embedder.texts.clear()

    found = setup.retrieval.search(collection.id, "  What is privacy?  ", limit=2)

    assert found.collection == collection and found.query == "What is privacy?"
    assert setup.embedder.texts == [INSTRUCTION + "What is privacy?"]  # only the query, with its instruction
    assert found.searched == (bert, privacy) and found.unsearched == {}
    assert found.spec == setup.embedding.embed_query("x").spec  # the spec of the documents' stored vectors
    top = found.results[0]
    assert (top.rank, top.document.id, top.document.location) == (1, privacy, str(setup.tmp_path / "privacy.md"))
    assert top.unit == setup.units.get(privacy).units[0]  # the stored unit itself: text, spans, sections
    assert top.score > found.results[1].score
    assert [r.rank for r in found.results] == [1, 2]


def test_a_search_comes_in_parts_of_one_ranking_with_how_many_units_were_ranked(setup: Setup) -> None:
    bert, privacy = setup.document("bert.md", BERT), setup.document("privacy.md", PRIVACY)
    collection = setup.collections.create("Research", [bert, privacy])
    ranked = setup.units.counts([bert, privacy])

    whole = setup.retrieval.search(collection.id, "privacy", limit=10)
    first = setup.retrieval.search(collection.id, "privacy", limit=2)
    second = setup.retrieval.search(collection.id, "privacy", limit=2, offset=2)
    past = setup.retrieval.search(collection.id, "privacy", limit=2, offset=99)

    total = sum(ranked.values())  # every unit of the searched documents is ranked
    assert (whole.total, first.total, second.total, past.total) == (total, total, total, total)
    assert [r.unit for r in first.results + second.results] == [r.unit for r in whole.results][:4]  # the same order
    assert [r.rank for r in second.results] == list(range(3, min(total, 4) + 1)) and second.offset == 2
    assert past.results == ()
    with pytest.raises(InvalidSearchError, match="offset"):
        setup.retrieval.search(collection.id, "privacy", offset=-1)


def test_documents_outside_the_collection_are_never_returned(setup: Setup) -> None:
    bert, requests = setup.document("bert.md", BERT), setup.document("requests.md", REQUESTS)
    collection = setup.collections.create("Research", [bert])

    found = setup.retrieval.search(collection.id, "requests requests", limit=10)

    assert {r.document.id for r in found.results} == {bert}
    assert requests not in found.searched


def test_documents_without_comparable_vectors_are_reported_not_searched(setup: Setup) -> None:
    bert = setup.document("bert.md", BERT)
    other = setup.document("privacy.md", PRIVACY, embed_with=setup.embedding_service("Represent: "))  # another spec
    collection = setup.collections.create("Research", [bert, other])

    found = setup.retrieval.search(collection.id, "privacy", limit=10)

    assert found.searched == (bert,)
    assert set(found.unsearched) == {other}
    assert "embedded only under other specs" in found.unsearched[other]
    assert {r.document.id for r in found.results} == {bert}


def test_a_collection_with_nothing_comparable_cannot_be_searched(setup: Setup) -> None:
    other = setup.document("privacy.md", PRIVACY, embed_with=setup.embedding_service("Represent: "))
    collection = setup.collections.create("Research", [other])

    with pytest.raises(NothingToSearchError, match="yada embed"):
        setup.retrieval.search(collection.id, "privacy")


def test_stored_vectors_that_no_longer_match_their_units_are_reported(setup: Setup, engine: Engine) -> None:
    source = setup.tmp_path / "bert.md"
    source.write_text(BERT)
    document_id = setup.documents.ingest(str(source), SourceType.FILE)
    setup.documents.parse(document_id)
    setup.units.generate(document_id)
    spec = setup.embedding.embed_query("x").spec
    stale = UnitEmbedding(derived_id("not", "a", "unit"), 0, (1.0, 0.0, 0.0, 0.1))
    EmbeddingRepository(engine).save(DocumentEmbeddings(document_id, spec, (stale,)))
    collection = setup.collections.create("Research", [document_id])

    with pytest.raises(StaleEmbeddingsError, match="embed it again"):
        setup.retrieval.search(collection.id, "bert")


def test_invalid_searches_are_refused(setup: Setup) -> None:
    collection = setup.collections.create("Research", [setup.document("bert.md", BERT)])

    with pytest.raises(InvalidSearchError, match="blank"):
        setup.retrieval.search(collection.id, "   ")
    with pytest.raises(InvalidSearchError, match="at least 1"):
        setup.retrieval.search(collection.id, "bert", 0)
    assert setup.retrieval.search(collection.id, "bert", 500).results  # no ceiling: the caller's limits decide
    with pytest.raises(CollectionNotFoundError):
        setup.retrieval.search(new_id(), "bert")


def test_a_model_that_changes_while_the_query_is_embedded_is_an_error(setup: Setup) -> None:
    collection = setup.collections.create("Research", [setup.document("bert.md", BERT)])
    setup.embedder.models = [MODEL, replace(MODEL, revision="1" * 64)]

    with pytest.raises(EmbeddingError, match="model changed"):
        setup.retrieval.search(collection.id, "bert")


def test_a_search_can_be_kept_to_some_of_the_collections_documents(setup: Setup) -> None:
    bert, privacy = setup.document("bert.md", BERT), setup.document("privacy.md", PRIVACY)
    requests = setup.document("requests.md", REQUESTS)
    collection = setup.collections.create("Research", [bert, privacy])

    found = setup.retrieval.search(collection.id, "privacy", limit=10, document_ids=[bert])

    assert found.searched == (bert,) and {r.document.id for r in found.results} == {bert}
    with pytest.raises(InvalidSearchError, match="not in collection"):
        setup.retrieval.search(collection.id, "privacy", document_ids=[requests])


def test_a_search_within_a_section_compares_only_that_sections_units(setup: Setup) -> None:
    bert, privacy = setup.document("bert.md", BERT), setup.document("privacy.md", PRIVACY)
    collection = setup.collections.create("Research", [bert, privacy])
    units = setup.units.get(bert).units
    results_section = next(u for u in units if "Good results" in u.text).section_ids[-1]

    found = setup.retrieval.search(
        collection.id, "bert bert", limit=10, document_ids=[bert], section_id=results_section
    )

    assert found.section_id == results_section and found.results
    assert found.total == sum(results_section in u.section_ids for u in units)  # the section's units only
    assert all(results_section in r.unit.section_ids for r in found.results)  # BERT's own section is not searched
    with pytest.raises(InvalidSearchError, match="needs the section's document"):
        setup.retrieval.search(collection.id, "bert", section_id=results_section)
