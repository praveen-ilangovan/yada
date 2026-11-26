"""Lexical search over the stored units: normalised word and phrase matching, scopes, totals and pages, the same units
and IDs as semantic search, and an index kept with the units (stored together, dropped together, backfilled)."""

import os
import shutil
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from test_retrieval import PRIVACY, Setup

from yada.ids import CollectionId, DocumentId
from yada.lexical import LexicalMode, LexicalOrder, LexicalSearchError, normalise, occurrences, words
from yada.models import SourceType
from yada.providers.search.fts5 import Fts5LexicalSearch
from yada.repositories.collection_repository import CollectionRepository
from yada.repositories.document_repository import DocumentRepository
from yada.repositories.unit_repository import UnitRepository
from yada.services.lexical_service import LexicalSearchService
from yada.services.unit_service import UnitService
from yada.settings import PROJECT_ROOT
from yada.stemming import stem

ESSAY = (
    "# FEDERALIST 78\n\nThe judiciary is the least dangerous branch.\n\n"
    "## Interpretation\n\nThe interpretation of the laws is the proper and peculiar province of the courts. "
    "Courts interpret; courts judge.\n\n"
    "## Elsewhere\n\nThe Federalist No. 78 is cited. So is No. 78 again, and Federalist No. 51.\n"
)


class Lexical(Setup):
    """The retrieval tests' setup, with units stored as ingesting stores them: indexed too."""

    def __init__(self, engine: Engine, tmp_path: Path) -> None:
        super().__init__(engine, tmp_path)
        self.index = Fts5LexicalSearch(engine)
        self.units = UnitService(self.documents, UnitRepository(engine, [self.index]))
        self.embedding = self.embedding_service()
        self.lexical = LexicalSearchService(
            CollectionRepository(engine), DocumentRepository(engine), self.units, self.index, engine
        )


@pytest.fixture
def lexical(engine: Engine, tmp_path: Path) -> Lexical:
    return Lexical(engine, tmp_path)


def collection(lexical: Lexical, *documents: DocumentId) -> CollectionId:
    return lexical.collections.create("Library", list(documents)).id


# --- normalisation -------------------------------------------------------------------------------------------


def test_text_is_normalised_alike_for_indexing_and_queries() -> None:
    assert normalise("signiﬁcance") == "significance"  # a ligature
    assert normalise("con­stitution") == "constitution"  # a soft hyphen
    assert normalise("suf- fering and suf-\nfering") == "suffering and suffering"  # broken across a line
    assert normalise("well-known, Vir- ginia") == "well-known, Virginia"  # a hyphen in a word stays
    assert words("Café _italics_ The Federalist No. 78") == ["cafe", "italics", "the", "federalist", "no", "78"]
    assert words("\u201cProper and peculiar\u201d \u2014 it\u2019s") == ["proper", "and", "peculiar", "it", "s"]


def test_occurrences_count_the_phrase_or_any_of_the_words() -> None:
    text = "The Federalist No. 78 is cited. So is No. 78 again, and Federalist No. 51."

    assert occurrences(text, ("no", "78"), LexicalMode.PHRASE) == 2
    assert occurrences(text, ("federalist", "51"), LexicalMode.ANY) == 3
    assert occurrences(text, ("no", "78"), LexicalMode.WORDS) == 5


# --- searching -----------------------------------------------------------------------------------------------


def test_words_any_and_phrase_find_the_matching_units_with_their_provenance(lexical: Lexical) -> None:
    essay, privacy = lexical.document("essay.md", ESSAY), lexical.document("privacy.md", PRIVACY)
    library = collection(lexical, essay, privacy)

    phrase = lexical.lexical.search(library, "Federalist No. 78", LexicalMode.PHRASE)
    both = lexical.lexical.search(library, "proper courts", LexicalMode.WORDS)
    either = lexical.lexical.search(library, "privacy judiciary", LexicalMode.ANY)

    assert [h.unit.text.split("\n")[0] for h in phrase.results] == ["Elsewhere"]
    assert phrase.words == ("federalist", "no", "78") and phrase.results[0].occurrences == 1
    hit = both.results[0]
    assert both.total == 1 and hit.unit == lexical.units.get(essay).units[hit.unit.position]  # the stored unit
    assert hit.unit.section_ids and hit.document.id == essay and hit.rank == 1
    assert either.total == 2 and {h.document.id for h in either.results} == {essay, privacy}


def test_lexical_and_semantic_search_name_the_same_units(lexical: Lexical) -> None:
    privacy = lexical.document("privacy.md", PRIVACY)
    library = collection(lexical, privacy)

    by_words = lexical.lexical.search(library, "personal information").results
    by_meaning = lexical.retrieval.search(library, "privacy", limit=1).results

    assert by_words[0].unit == by_meaning[0].unit  # the same FEU, ID and metadata


def test_every_match_is_counted_and_paged_by_relevance_or_in_document_order(lexical: Lexical) -> None:
    essay = lexical.document("essay.md", ESSAY)
    library = collection(lexical, essay)

    first = lexical.lexical.search(library, "the", limit=2)
    second = lexical.lexical.search(library, "the", limit=2, offset=2)
    ordered = lexical.lexical.search(library, "the", limit=10, order=LexicalOrder.DOCUMENT)

    assert first.total == second.total == 3 and first.more and not second.more
    assert [h.rank for h in second.results] == [3]
    assert {h.unit.id for h in (*first.results, *second.results)} == {h.unit.id for h in ordered.results}
    assert [h.unit.position for h in ordered.results] == [0, 1, 2]
    assert lexical.lexical.search(library, "the", offset=50).results == ()


def test_searches_can_be_kept_to_documents_and_sections(lexical: Lexical) -> None:
    essay, privacy = lexical.document("essay.md", ESSAY), lexical.document("privacy.md", PRIVACY)
    library = collection(lexical, essay, privacy)
    elsewhere = next(u for u in lexical.units.get(essay).units if u.text.startswith("Elsewhere")).section_ids[-1]

    in_privacy = lexical.lexical.search(library, "the", document_ids=[privacy])
    in_section = lexical.lexical.search(library, "the", document_ids=[essay], section_id=elsewhere)

    assert in_privacy.searched == (privacy,) and {h.document.id for h in in_privacy.results} == {privacy}
    assert in_section.total == 1 and in_section.results[0].unit.text.startswith("Elsewhere")
    with pytest.raises(LexicalSearchError, match="needs the section's document"):
        lexical.lexical.search(library, "the", section_id=elsewhere)


def test_documents_without_stored_units_are_reported_not_searched(lexical: Lexical) -> None:
    essay, privacy = lexical.document("essay.md", ESSAY), lexical.document("privacy.md", PRIVACY)
    library = collection(lexical, essay, privacy)
    with lexical.engine.begin() as connection:  # as if ingested before units were stored
        connection.execute(text("DELETE FROM unit_configs WHERE document_id = :d"), {"d": privacy})
        connection.execute(text("DELETE FROM units WHERE document_id = :d"), {"d": privacy})

    found = lexical.lexical.search(library, "the privacy", LexicalMode.ANY)

    assert found.searched == (essay,) and found.unindexed == (privacy,)
    assert {h.document.id for h in found.results} == {essay}


def test_queries_are_words_only_never_fts_syntax(lexical: Lexical) -> None:
    library = collection(lexical, lexical.document("essay.md", ESSAY))

    tricky = lexical.lexical.search(library, 'courts" OR NEAR(judiciary * -')

    assert tricky.words == ("courts", "or", "near", "judiciary") and tricky.total == 0  # all four words: none has
    assert lexical.lexical.search(library, "courts judiciary", LexicalMode.ANY).total == 2


@pytest.mark.parametrize(
    ("arguments", "error"),
    [
        ({"query": " -- "}, "no words"),
        ({"query": "the", "limit": 0}, "limit must be from 1 to 100"),
        ({"query": "the", "offset": -1}, "must not be negative"),
        ({"query": "the", "document_ids": [DocumentId("elsewhere")]}, "not in collection"),
    ],
)
def test_invalid_searches_are_refused(lexical: Lexical, arguments: dict[str, object], error: str) -> None:
    library = collection(lexical, lexical.document("essay.md", ESSAY))

    with pytest.raises(LexicalSearchError, match=error):
        lexical.lexical.search(library, **arguments)  # type: ignore[arg-type]


# --- keeping the index with the units ------------------------------------------------------------------------


def fts_rows(engine: Engine) -> int:
    with engine.connect() as connection:
        return int(connection.execute(text("SELECT count(*) FROM units_fts")).scalar_one())


def test_units_are_indexed_as_they_are_stored_and_not_at_all_if_storing_fails(lexical: Lexical) -> None:
    essay = lexical.document("essay.md", ESSAY)
    assert fts_rows(lexical.engine) == len(lexical.units.get(essay).units)

    class Broken(Fts5LexicalSearch):
        def add(self, connection, units):  # type: ignore[no-untyped-def]
            super().add(connection, units)
            raise RuntimeError("the index failed")

    source = lexical.tmp_path / "privacy.md"
    source.write_text(PRIVACY)
    other = lexical.documents.ingest(str(source), SourceType.FILE)
    lexical.documents.parse(other)
    broken = UnitService(lexical.documents, UnitRepository(lexical.engine, [Broken(lexical.engine)]))
    with pytest.raises(RuntimeError):
        broken.generate(other)

    assert not lexical.units.exists(other) and fts_rows(lexical.engine) == len(lexical.units.get(essay).units)


def test_a_deleted_documents_units_leave_the_index(lexical: Lexical) -> None:
    essay, privacy = lexical.document("essay.md", ESSAY), lexical.document("privacy.md", PRIVACY)
    kept = len(lexical.units.get(privacy).units)

    with lexical.engine.begin() as connection:
        connection.execute(text("DELETE FROM documents WHERE id = :d"), {"d": essay})  # cascades to its units

    assert fts_rows(lexical.engine) == kept
    with lexical.engine.connect() as connection:
        assert (
            connection.execute(text("SELECT count(*) FROM units_fts WHERE document_id = :d"), {"d": essay}).scalar_one()
            == 0
        )


def test_the_migration_indexes_the_units_already_stored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in [n for n in os.environ if n.upper().startswith("YADA_")]:
        monkeypatch.delenv(name)
    url = f"sqlite:///{tmp_path / 'old.db'}"
    monkeypatch.setenv("YADA_DATABASE_URL", url)
    config = Config(PROJECT_ROOT / "alembic.ini")
    command.upgrade(config, "5c1e9a7b2d44")  # units stored, not yet indexed
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO documents (id, storage_id, source_type, location, file_type, created_at) "
                "VALUES ('doc', 's', 'file', 'x.md', 'md', '2026-11-25 00:00:00')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO units (id, document_id, position, text, kind, tokens, section_ids, spans, created_at) "
                "VALUES ('u1', 'doc', 0, 'The signiﬁcance of suf- fering', 'block', 8, '[]', '[]', '2026-11-25')"
            )
        )

    command.upgrade(config, "head")

    with engine.connect() as connection:
        rows = connection.execute(text("SELECT unit_id, text FROM units_fts WHERE units_fts MATCH 'suffering'")).all()
    assert [tuple(r) for r in rows] == [("u1", "The significance of suffering")]
    command.downgrade(config, "5c1e9a7b2d44")
    with engine.connect() as connection:
        assert "units_fts" not in {r[0] for r in connection.execute(text("SELECT name FROM sqlite_master")).all()}
    engine.dispose()


def test_private_use_glyphs_separate_words_as_punctuation_does() -> None:
    assert words("Austerlitztakes place") == ["austerlitz", "takes", "place"]  # War and Peace's em dash
    assert normalise("battleTarutino") == "battle Tarutino"


# --- stemming, fuzzy matching, rebuilding, paging --------------------------------------------------------------

STORY = (
    "# Battle\n\nThe battle of Austerlitz was fought. Prince Andrew connected the events.\n\n"
    "## After\n\nHis connections to the court were many; connecting them was hard.\n\n"
    "## Later\n\nThe Federalist No. 78 again.\n"
)


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("caresses", "caress"),
        ("ponies", "poni"),
        ("agreed", "agre"),
        ("hopping", "hop"),
        ("filing", "file"),
        ("happy", "happi"),
        ("relational", "relat"),
        ("generalizations", "gener"),
        ("oscillators", "oscil"),
        ("replacement", "replac"),
        ("adjustment", "adjust"),
        ("connections", "connect"),
        ("sky", "sky"),
        ("an", "an"),
        ("78", "78"),
        ("état", "état"),
    ],
)
def test_words_are_stemmed_by_porters_algorithm(word: str, expected: str) -> None:
    assert stem(word) == expected


def test_stemming_matches_grammatical_variants_and_exact_matching_does_not(lexical: Lexical) -> None:
    library = collection(lexical, lexical.document("story.md", STORY))

    exact = lexical.lexical.search(library, "connection")
    stemmed = lexical.lexical.search(library, "connection", stemmed=True, order=LexicalOrder.DOCUMENT)
    phrase = lexical.lexical.search(library, "connecting the event", LexicalMode.PHRASE, stemmed=True)

    assert exact.total == 0  # only "connections", "connected", "connecting" are there
    assert stemmed.total == 2 and stemmed.terms == (("connect",),)
    assert [h.occurrences for h in stemmed.results] == [1, 2]  # connected; connections, connecting
    assert phrase.total == 1 and phrase.results[0].occurrences == 1  # "connected the events"


def test_fuzzy_matching_finds_spelling_variants_and_says_which(lexical: Lexical) -> None:
    library = collection(lexical, lexical.document("story.md", STORY))

    typo = lexical.lexical.search(library, "Austerlits", fuzzy=True)
    transposed = lexical.lexical.search(library, "Prnice Andrew", LexicalMode.PHRASE, fuzzy=True)
    both = lexical.lexical.search(library, "conections", stemmed=True, fuzzy=True)

    assert lexical.lexical.search(library, "Austerlits").total == 0  # exact: no
    assert typo.total == 1 and typo.terms == (("austerlits", "austerlitz"),) and typo.results[0].occurrences == 1
    assert transposed.total == 1 and "prince" in transposed.terms[0]
    assert both.total == 2 and "connect" in both.terms[0]  # the stem of a misspelling, near the indexed stem


def test_short_words_and_numbers_are_never_fuzzy(lexical: Lexical) -> None:
    library = collection(lexical, lexical.document("story.md", STORY))

    found = lexical.lexical.search(library, "No. 79 was", LexicalMode.PHRASE, fuzzy=True)

    assert found.terms == (("no",), ("79",), ("was",)) and found.total == 0


def test_the_index_is_rebuilt_from_the_stored_units_alone(lexical: Lexical) -> None:
    library = collection(lexical, lexical.document("story.md", STORY), lexical.document("essay.md", ESSAY))
    before = lexical.lexical.search(library, "the", limit=100, order=LexicalOrder.DOCUMENT)
    with lexical.engine.begin() as connection:  # the index lost, the documents' sources gone
        connection.execute(text("DELETE FROM units_fts"))
        connection.execute(text("DELETE FROM units_fts_stem"))
    shutil.rmtree(lexical.tmp_path / "docs")
    assert lexical.lexical.search(library, "the").total == 0
    lexical.embedder.texts.clear()

    indexed = lexical.lexical.rebuild()
    after = lexical.lexical.search(library, "the", limit=100, order=LexicalOrder.DOCUMENT)

    assert indexed == 6 and after.results == before.results and lexical.embedder.texts == []
    assert lexical.lexical.search(library, "connect", stemmed=True).total == 2  # the stemmed index too
    assert lexical.lexical.rebuild() == 6  # again: the same, nothing doubled
    assert lexical.lexical.search(library, "the", limit=100).total == before.total


@pytest.mark.parametrize("order", list(LexicalOrder))
@pytest.mark.parametrize(("stemmed", "fuzzy"), [(False, False), (True, False), (False, True)])
def test_pages_never_skip_or_repeat_a_unit(lexical: Lexical, order: LexicalOrder, stemmed: bool, fuzzy: bool) -> None:
    same = "".join(f"# Part {n}\n\nThe same words again.\n\n" for n in range(7))  # equal scores everywhere
    library = collection(lexical, lexical.document("a.md", same), lexical.document("b.md", same))
    everything = lexical.lexical.search(library, "same words", limit=100, order=order, stemmed=stemmed, fuzzy=fuzzy)

    for size in (1, 2, 3, 5):
        paged = []
        for offset in range(0, everything.total, size):
            page = lexical.lexical.search(
                library, "same words", limit=size, offset=offset, order=order, stemmed=stemmed, fuzzy=fuzzy
            )
            paged += [h.unit.id for h in page.results]
            assert [h.rank for h in page.results] == list(range(offset + 1, offset + 1 + len(page.results)))
        assert paged == [h.unit.id for h in everything.results] and len(set(paged)) == everything.total == 14


def test_a_deleted_documents_units_leave_both_indexes(lexical: Lexical) -> None:
    story, essay = lexical.document("story.md", STORY), lexical.document("essay.md", ESSAY)

    with lexical.engine.begin() as connection:
        connection.execute(text("DELETE FROM documents WHERE id = :d"), {"d": story})
        counts = [
            connection.execute(text(f"SELECT count(*) FROM {t} WHERE document_id = :d"), {"d": story}).scalar_one()
            for t in ("units_fts", "units_fts_stem")
        ]

    assert counts == [0, 0] and lexical.units.exists(essay)


def test_the_stemming_migration_indexes_the_units_already_stored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in [n for n in os.environ if n.upper().startswith("YADA_")]:
        monkeypatch.delenv(name)
    url = f"sqlite:///{tmp_path / 'old.db'}"
    monkeypatch.setenv("YADA_DATABASE_URL", url)
    config = Config(PROJECT_ROOT / "alembic.ini")
    command.upgrade(config, "8f3d2a6c1b90")  # an exact index, no stems
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO documents (id, storage_id, source_type, location, file_type, created_at) "
                "VALUES ('doc', 's', 'file', 'x.md', 'md', '2026-11-25 00:00:00')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO units (id, document_id, position, text, kind, tokens, section_ids, spans, created_at) "
                "VALUES ('u1', 'doc', 0, 'His connections were many', 'block', 8, '[]', '[]', '2026-11-25')"
            )
        )

    command.upgrade(config, "head")

    with engine.connect() as connection:
        stemmed = connection.execute(text("SELECT unit_id, text FROM units_fts_stem")).all()
        vocab = connection.execute(text("SELECT term FROM units_fts_vocab ORDER BY term")).scalars().all()
    assert [tuple(r) for r in stemmed] == [("u1", "hi connect were mani")] and vocab == [
        "connections",
        "his",
        "many",
        "were",
    ]
    command.downgrade(config, "8f3d2a6c1b90")
    engine.dispose()


def test_every_fuzzy_variant_of_a_word_is_matched_however_many(lexical: Lexical) -> None:
    letters = "abcdefghijklmnopqrstuvwxyz"
    near = " ".join(f"cart{c}" for c in letters)  # 26 words one edit from "cartq"... and from "carts"
    library = collection(lexical, lexical.document("near.md", f"# Near\n\n{near}.\n"))

    found = lexical.lexical.search(library, "carts", fuzzy=True)

    assert set(found.terms[0]) >= {f"cart{c}" for c in letters} and len(found.terms[0]) >= 26
    assert found.total == 1 and found.results[0].occurrences == 26


def test_a_fuzzy_phrase_matches_through_any_combination_of_variants(lexical: Lexical) -> None:
    variants = [[f"{stem}{c}" for c in "abcdefghij"] for stem in ("alph", "brav", "char")]  # 10 per word
    filler = " ".join(" ".join(group) for group in variants)  # every variant, never next to the right ones
    target = "alphj bravj charj"  # the last variant of each: 1,000 combinations, this one the last
    library = collection(lexical, lexical.document("many.md", f"# A\n\n{filler}.\n\n# B\n\nThen {target} at last.\n"))

    found = lexical.lexical.search(library, "alpha bravo charl", LexicalMode.PHRASE, fuzzy=True)

    assert [len(group) for group in found.terms] == [10, 11, 11]  # the word and its variants ("alpha" is one)
    assert found.total == 1 and found.results[0].unit.text.startswith("B") and found.results[0].occurrences == 1
