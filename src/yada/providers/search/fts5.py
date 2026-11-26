"""Lexical search with SQLite FTS5, over two indexes of the stored units' text (created by the migrations):

- ``units_fts``: each unit's text as ``lexical.normalise`` gives it, tokenised by ``unicode61`` without diacritics
  (which folds case too): words match exactly;
- ``units_fts_stem``: each unit's terms stemmed (``lexical.terms(text, stemmed=True)``), joined by spaces: words
  match by stem. Stemming is done here, in Python, for what is indexed and what is asked alike, so both agree.

Each has an ``fts5vocab`` table (``units_fts_vocab``, ``units_fts_stem_vocab``) listing its terms, which fuzzy
matching looks words up in. A fuzzy phrase cannot be one FTS5 query (a phrase has no alternatives, and every
combination of its words' variants can be very many): the units containing a variant of every word are found by
FTS5, and the phrase, any variant at each place, is checked in their terms (``lexical.terms``, as indexed). Rows are
added with the units, in the same transaction (``add``), dropped by a trigger
when a document's units are deleted, and can be rebuilt from the stored units alone (``rebuild``). Queries are built
from terms alone (letters and digits), each quoted, so nothing a query says is read as FTS5 syntax.
"""

from collections.abc import Sequence

from sqlalchemy import Connection, Engine, text

from yada.ids import BlockId, DocumentId, UnitId
from yada.lexical import (
    MAX_LIMIT,
    LexicalMatch,
    LexicalMode,
    LexicalOrder,
    LexicalPage,
    LexicalSearchError,
    edit_distance,
    fuzzy_distance,
    normalise,
    occurrences,
    terms,
)
from yada.stemming import stem
from yada.units import DocumentUnits

EXACT, STEMMED = "units_fts", "units_fts_stem"
_INSERT = "INSERT INTO {table} (unit_id, document_id, text) VALUES (:unit_id, :document_id, :text)"


def index_rows(units: Sequence[tuple[str, str, str]]) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """The exact and stemmed index rows of ``(unit ID, document ID, text)`` triples."""
    exact = [{"unit_id": u, "document_id": d, "text": normalise(t)} for u, d, t in units]
    stemmed = [{"unit_id": u, "document_id": d, "text": " ".join(terms(t, stemmed=True))} for u, d, t in units]
    return exact, stemmed


class Fts5LexicalSearch:
    """Searches, and keeps, the ``units_fts`` and ``units_fts_stem`` indexes."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def add(self, connection: Connection, units: DocumentUnits) -> None:
        if not units.units:
            return
        exact, stemmed = index_rows([(u.id, u.document_id, u.text) for u in units.units])
        connection.execute(text(_INSERT.format(table=EXACT)), exact)
        connection.execute(text(_INSERT.format(table=STEMMED)), stemmed)

    def rebuild(self, connection: Connection) -> int:
        return rebuild(connection)

    def search(
        self,
        query: Sequence[str],
        mode: LexicalMode,
        document_ids: Sequence[DocumentId],
        limit: int,
        offset: int = 0,
        section_id: BlockId | None = None,
        order: LexicalOrder = LexicalOrder.RELEVANCE,
        stemmed: bool = False,
        fuzzy: bool = False,
    ) -> LexicalPage:
        if not query:
            raise LexicalSearchError("the query has no words to look for")
        if not 1 <= limit <= MAX_LIMIT:
            raise LexicalSearchError(f"the result limit must be from 1 to {MAX_LIMIT}, not {limit}")
        if offset < 0:
            raise LexicalSearchError(f"the offset must not be negative, not {offset}")
        mode = LexicalMode(mode)
        table = STEMMED if stemmed else EXACT
        wanted = [stem(word) for word in query] if stemmed else list(query)
        with self._engine.connect() as connection:
            groups = [self._variants(connection, table, term) if fuzzy else (term,) for term in wanted]
            if not document_ids:
                return LexicalPage(0, (), tuple(groups))
            checked = mode is LexicalMode.PHRASE and any(len(group) > 1 for group in groups)
            # a phrase with alternatives: units with a variant of every word, the phrase checked below
            params: dict[str, object] = {"match": _match(groups, LexicalMode.WORDS if checked else mode)}
            names = []
            for n, document_id in enumerate(dict.fromkeys(document_ids)):
                params[f"d{n}"] = document_id
                names.append(f":d{n}")
            where = f"{table} MATCH :match AND u.document_id IN ({', '.join(names)})"
            if section_id is not None:
                where += " AND EXISTS (SELECT 1 FROM json_each(u.section_ids) WHERE json_each.value = :section)"
                params["section"] = section_id
            source = f"FROM {table} JOIN units u ON u.id = {table}.unit_id WHERE {where}"
            in_order = "CASE u.document_id " + " ".join(f"WHEN {name} THEN {n}" for n, name in enumerate(names))
            in_order += " END"
            # Every unit has one place: (document, position) is unique, and u.id settles anything else.
            tail = f"{in_order}, u.position, u.id"
            ranking = f"bm25({table}), {tail}" if order is LexicalOrder.RELEVANCE else tail
            if checked:
                candidates = connection.execute(
                    text(f"SELECT u.document_id, u.id, u.position, bm25({table}), u.text {source} ORDER BY {ranking}"),
                    params,
                ).all()
                found = [tuple(row[:4]) for row in candidates if occurrences(row[4], groups, mode, stemmed)]
                total, rows = len(found), found[offset : offset + limit]
            else:
                total = connection.execute(text(f"SELECT count(*) {source}"), params).scalar_one()
                rows = [
                    tuple(row)
                    for row in connection.execute(
                        text(
                            f"SELECT u.document_id, u.id, u.position, bm25({table}) {source} "
                            f"ORDER BY {ranking} LIMIT :limit OFFSET :offset"
                        ),
                        {**params, "limit": limit, "offset": offset},
                    ).all()
                ]
        matches = tuple(LexicalMatch(DocumentId(d), UnitId(u), p, -float(score)) for d, u, p, score in rows)
        return LexicalPage(int(total), matches, tuple(groups))

    @staticmethod
    def _variants(connection: Connection, table: str, term: str) -> tuple[str, ...]:
        """``term`` and every indexed term within its fuzzy distance, nearest and most common first."""
        limit = fuzzy_distance(term)
        if limit == 0:
            return (term,)
        rows = connection.execute(
            text(f"SELECT term, doc FROM {table}_vocab WHERE length(term) BETWEEN :low AND :high"),
            {"low": len(term) - limit, "high": len(term) + limit},
        ).all()
        near = []
        for candidate, documents in rows:
            distance = edit_distance(term, candidate, limit)
            if distance <= limit and candidate != term:
                near.append((distance, -documents, candidate))
        return (term, *(candidate for _, _, candidate in sorted(near)))


def rebuild(connection: Connection) -> int:
    """Index every stored unit afresh (both indexes), in ``connection``'s transaction, and compact the indexes.
    Returns how many."""
    stored = [(u, d, t) for u, d, t in connection.execute(text("SELECT id, document_id, text FROM units")).all()]
    connection.execute(text(f"DELETE FROM {EXACT}"))
    connection.execute(text(f"DELETE FROM {STEMMED}"))
    if stored:
        exact, stemmed = index_rows(stored)
        connection.execute(text(_INSERT.format(table=EXACT)), exact)
        connection.execute(text(_INSERT.format(table=STEMMED)), stemmed)
    for table in (EXACT, STEMMED):  # merge the index's segments, dropping what the deletes left behind
        connection.execute(text(f"INSERT INTO {table} ({table}) VALUES ('optimize')"))
    return len(stored)


def _match(groups: Sequence[Sequence[str]], mode: LexicalMode) -> str:
    """The FTS5 query for the words' term groups (letters and digits only, so quoting them is enough)."""
    if mode is LexicalMode.PHRASE:  # one term per word (a phrase with alternatives is checked by the caller)
        return '"' + " ".join(group[0] for group in groups) + '"'
    if mode is LexicalMode.ANY:
        return " OR ".join(f'"{term}"' for group in groups for term in group)
    return " AND ".join("(" + " OR ".join(f'"{term}"' for term in group) + ")" for group in groups)
