"""Lexical search: the contract every lexical-search provider fulfils, text normalisation, and provider selection.

A ``LexicalSearch`` finds the stored units (FEUs) whose text contains given words: all of them (``WORDS``), any of
them (``ANY``), or all of them in order and adjacent (``PHRASE``). It searches the same units semantic search
compares, by the same IDs, so results of both point at the same passages. It is exhaustive: it reports how many
units match in all (``LexicalPage.total``), a page of them at a time, by relevance or in document order.

Text is matched after normalisation (``normalise``), applied alike to what is indexed and to queries:

- Unicode compatibility forms are folded (NFKC): ligatures (``ﬁ`` -> ``fi``), full-width and other variants;
- soft hyphens and zero-width characters are removed; private-use characters (glyphs a PDF could not name, such
  as War and Peace's em dashes) separate words, as punctuation does;
- a word broken across a line (``suf- fering``, ``suf-\\nfering``: a lowercase letter, a hyphen, a space or line
  break, a lowercase letter) is joined again;
- case and diacritics are ignored, and words are runs of letters and digits (punctuation, including apostrophes,
  quotes, hyphens and underscores, separates words): ``No. 78`` is the words ``no`` and ``78``.

Two optional relaxations, alone or together; without them a word matches only itself:

- **stemming** (``stem``): words match by their Porter stem (``yada.stemming``), so grammatical variants match
  (``connected``, ``connection``, ``connections``); a phrase's words match by stem, in order and adjacent;
- **fuzzy matching** (``fuzzy``): each word also matches the indexed words (stems, when stemming) within a small
  edit distance (``fuzzy_distance``: none for words of 3 letters or fewer or with digits, 1 up to 7 letters, 2 from 8),
  counting a transposition as one edit: all of them, nearest and most common first, however many. The terms each
  word matched are reported (``LexicalPage.terms``). A fuzzy phrase matches any of its words' variants, in order
  and adjacent: every combination, however many.

The index is kept with the units: a provider's ``LexicalIndex`` is given each document's units as they are stored,
in the same transaction, and drops them when they are deleted; it can be rebuilt from the stored units at any time
(``rebuild``), e.g. after normalisation or stemming rules change. No prefixes or wildcards.
"""

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from sqlalchemy import Connection, Engine

from yada.exceptions import YadaException
from yada.ids import BlockId, DocumentId, UnitId
from yada.settings import LexicalSearchProvider, Settings
from yada.stemming import stem
from yada.units import DocumentUnits

MAX_LIMIT = 100
"""The most units one page holds."""

_INVISIBLE = dict.fromkeys(map(ord, "\u00ad\u200b\u200c\u200d\u2060\ufeff"))
_PRIVATE = re.compile("[\ue000-\uf8ff\U000f0000-\U0010ffff]")
"""Private-use characters: glyphs a PDF could not name (War and Peace's em dashes are U+F6DE)."""
_BROKEN = re.compile(r"(?<=[a-z])-(?:[ \t]+\n?|\n)[ \t]*(?=[a-z])")
"""A word broken across a line: a lowercase letter, a hyphen, spaces and at most one line break, a lowercase letter."""
_WORD = re.compile(r"[^\W_]+")


class LexicalSearchError(YadaException):
    """A lexical search could not be made: a query with no words, a limit or offset out of range."""


class StaleLexicalIndexError(LexicalSearchError):
    """The lexical index names a unit that is not stored: the database was changed outside YADA."""


class LexicalMode(StrEnum):
    WORDS = "words"
    """Units containing every word, anywhere in them."""
    ANY = "any"
    """Units containing at least one of the words."""
    PHRASE = "phrase"
    """Units containing the words in order, next to each other."""


class LexicalOrder(StrEnum):
    RELEVANCE = "relevance"
    """Best match first (BM25), then document order."""
    DOCUMENT = "document"
    """Document by document, each in reading order: for going through every occurrence."""


def normalise(text: str) -> str:
    """``text`` as it is indexed and matched: compatibility forms folded, invisible characters removed, words
    broken across lines joined. Case and diacritics are left to matching (see ``words``)."""
    text = _PRIVATE.sub(" ", unicodedata.normalize("NFKC", text).translate(_INVISIBLE))
    return _BROKEN.sub("", text)


def words(text: str) -> list[str]:
    """The words of ``text`` as they are matched: normalised, without diacritics, case-folded."""
    folded = "".join(c for c in unicodedata.normalize("NFKD", normalise(text)) if not unicodedata.combining(c))
    return [word.casefold() for word in _WORD.findall(folded)]


def terms(text: str, stemmed: bool = False) -> list[str]:
    """The terms ``text`` is indexed by: its words (``words``), stemmed when ``stemmed``."""
    found = words(text)
    return [stem(word) for word in found] if stemmed else found


def occurrences(text: str, query: Sequence[str | Sequence[str]], mode: LexicalMode, stemmed: bool = False) -> int:
    """How many times ``query`` occurs in ``text``: the phrase, or any of the words. Each element of ``query`` is a
    term, or the terms that one word matches (its fuzzy variants); terms are stemmed when ``stemmed``."""
    groups = [frozenset([item]) if isinstance(item, str) else frozenset(item) for item in query]
    found = terms(text, stemmed)
    if mode is LexicalMode.PHRASE:
        n = len(groups)
        return sum(1 for i in range(len(found) - n + 1) if all(found[i + j] in group for j, group in enumerate(groups)))
    wanted = frozenset().union(*groups)
    return sum(1 for term in found if term in wanted)


def fuzzy_distance(term: str) -> int:
    """How many edits a term may be from what it matches fuzzily: none for short words and words with digits."""
    if len(term) <= 3 or any(c.isdigit() for c in term):
        return 0
    return 1 if len(term) <= 7 else 2


def edit_distance(a: str, b: str, limit: int) -> int:
    """The edit distance between ``a`` and ``b`` (insertions, deletions, substitutions and transpositions of
    adjacent letters, each one edit), or ``limit + 1`` if it exceeds ``limit``."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    previous2: list[int] = []
    previous = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        current = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            current[j] = min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                current[j] = min(current[j], previous2[j - 2] + 1)
        if min(current) > limit:
            return limit + 1
        previous2, previous = previous, current
    return previous[-1] if previous[-1] <= limit else limit + 1


@dataclass(frozen=True, slots=True)
class LexicalMatch:
    """A matching unit and its relevance (BM25: higher is more relevant, comparable within one search only)."""

    document_id: DocumentId
    unit_id: UnitId
    position: int
    score: float


@dataclass(frozen=True, slots=True)
class LexicalPage:
    total: int
    """How many units match in all, in scope."""
    matches: tuple[LexicalMatch, ...]
    terms: tuple[tuple[str, ...], ...] = ()
    """For each word of the query, the indexed terms it matched: itself (stemmed, when stemming), and with fuzzy
    matching its variants, nearest first."""


class LexicalIndex(Protocol):
    """Keeps the units' text searchable."""

    def add(self, connection: Connection, units: DocumentUnits) -> None:
        """Index a document's units, in the caller's transaction (they are stored in it)."""
        ...

    def rebuild(self, connection: Connection) -> int:
        """Index every stored unit afresh, in the caller's transaction, from the stored units alone (no documents,
        no embeddings). Returns how many units are indexed."""
        ...


class LexicalSearch(LexicalIndex, Protocol):
    """Finds the stored units whose text contains given words."""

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
        """Units of ``document_ids`` (of section ``section_id`` only, when given) whose text contains ``query``'s
        words (as ``words`` gives them) in ``mode``, by stem and fuzzily when asked: ``limit`` of them from
        ``offset``, in ``order``, how many match in all, and the terms each word matched. Pages are deterministic:
        every match has one place in the order (ties are broken by document order, then position), so pages
        neither skip nor repeat a unit while the index is unchanged. Raises ``LexicalSearchError``."""
        ...


def create_lexical_search(settings: Settings, engine: Engine) -> LexicalSearch:
    """The lexical-search provider selected by ``settings.lexical_search_provider``."""
    if settings.lexical_search_provider is LexicalSearchProvider.FTS5:
        # Imported here: providers depend on this module for the contract above.
        from yada.providers.search.fts5 import Fts5LexicalSearch

        return Fts5LexicalSearch(engine)
    raise LexicalSearchError(
        f"lexical search provider {settings.lexical_search_provider.value!r} is not implemented yet"
    )
