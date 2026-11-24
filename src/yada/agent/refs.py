"""Reference keys: the short names the agent's model uses for what it has been shown.

The model never handles YADA's IDs or reading cursors. Each document, section and passage a tool
shows it gets a key: ``D1`` a document, ``H1`` a section (its heading), ``S1`` a passage (a search
hit, which is an FEU, or a block that was read). A key always means the same thing within a
session, the same thing always has the same key, and every key resolves to YADA's identities
(document, blocks, unit) and the source pages, so a citation can be traced to its source.

The registry also keeps reading cursors, by section key and page, so the model reads on by asking
for the next page and never sees a cursor.

Keys are assigned in the order things are shown, so the registry is rebuilt exactly by applying
its recorded changes (``RefChanges``) in order: that is how it survives restarts.
"""

import re
from dataclasses import dataclass, field
from enum import StrEnum

from yada.ids import BlockId, DocumentId, UnitId

CITATION = re.compile(r"\[([DHS]\d+(?:\s*[,;]\s*[DHS]\d+)*)\]")
"""A citation in an answer: ``[S3]``, or several in one bracket, ``[S3, S7]``. Only passages (``S``) are
evidence; a shown document or section key in brackets is a reference, not evidence, and not invalid."""
KEY = re.compile(r"\b[DHS]\d+\b")


class RefKind(StrEnum):
    DOCUMENT = "D"
    SECTION = "H"
    PASSAGE = "S"


@dataclass(frozen=True, slots=True)
class Ref:
    """What a key names."""

    key: str
    kind: RefKind
    document_id: DocumentId
    label: str
    """How it was shown: a document's name, a section's heading, a passage's place."""
    block_ids: tuple[BlockId, ...] = ()
    """A section's block; a passage's blocks (a block that was read, or an FEU's blocks)."""
    unit_id: UnitId | None = None
    """A passage that is a search hit: its FEU."""
    pages: tuple[int, ...] = ()
    """The 0-based source pages, where the format has pages."""
    section_id: BlockId | None = None
    """A passage's nearest enclosing section, if any."""

    @property
    def identity(self) -> tuple[str, str]:
        """What it names: the same identity always has the same key."""
        if self.kind is RefKind.DOCUMENT:
            return (self.kind.value, self.document_id)
        if self.unit_id is not None:
            return (self.kind.value, self.unit_id)
        return (self.kind.value, ",".join(self.block_ids))


@dataclass(frozen=True, slots=True)
class Cursor:
    """Where page ``page`` of the read of section ``key`` starts."""

    key: str
    page: int
    cursor: str


@dataclass(frozen=True, slots=True)
class RefChanges:
    """Keys and cursors added to a registry, in order: replayed by ``References.apply``."""

    refs: tuple[Ref, ...] = ()
    cursors: tuple[Cursor, ...] = ()

    def __bool__(self) -> bool:
        return bool(self.refs or self.cursors)


@dataclass(slots=True)
class References:
    """A session's keys and reading cursors."""

    _refs: dict[str, Ref] = field(default_factory=dict)
    _keys: dict[tuple[str, str], str] = field(default_factory=dict)
    _cursors: dict[tuple[str, int], str] = field(default_factory=dict)
    _counts: dict[RefKind, int] = field(default_factory=lambda: dict.fromkeys(RefKind, 0))
    _new_refs: list[Ref] = field(default_factory=list)
    _new_cursors: list[Cursor] = field(default_factory=list)
    _replaced_cursors: list[str | None] = field(default_factory=list)

    def add(
        self,
        kind: RefKind,
        document_id: DocumentId,
        label: str,
        block_ids: tuple[BlockId, ...] = (),
        unit_id: UnitId | None = None,
        pages: tuple[int, ...] = (),
        section_id: BlockId | None = None,
    ) -> Ref:
        """The ref for this document, section or passage: the existing one, or a new one with the next key."""
        candidate = Ref("", kind, document_id, label, block_ids, unit_id, pages, section_id)
        existing = self._keys.get(candidate.identity)
        if existing is not None:
            return self._refs[existing]
        self._counts[kind] += 1
        ref = Ref(f"{kind.value}{self._counts[kind]}", kind, document_id, label, block_ids, unit_id, pages, section_id)
        self._store(ref)
        self._new_refs.append(ref)
        return ref

    def get(self, key: str) -> Ref | None:
        return self._refs.get(key)

    def key_of(self, kind: RefKind, identity: str) -> str | None:
        """The key of a document (its ID), section (its block ID) or passage (its unit or block IDs), if it has one."""
        return self._keys.get((kind.value, identity))

    def cursor(self, key: str, page: int) -> str | None:
        return self._cursors.get((key, page))

    def set_cursor(self, key: str, page: int, cursor: str) -> None:
        previous = self._cursors.get((key, page))
        if previous != cursor:
            self._cursors[(key, page)] = cursor
            self._new_cursors.append(Cursor(key, page, cursor))
            self._replaced_cursors.append(previous)

    def take_changes(self) -> RefChanges:
        """What was added since the last call: to record, so it can be replayed."""
        changes = RefChanges(tuple(self._new_refs), tuple(self._new_cursors))
        self._new_refs.clear()
        self._new_cursors.clear()
        self._replaced_cursors.clear()
        return changes

    def discard_changes(self) -> None:
        """Undo what was added since the last ``take_changes``: it was not recorded, so must not exist."""
        for ref in reversed(self._new_refs):
            del self._refs[ref.key]
            del self._keys[ref.identity]
        for cursor, previous in zip(reversed(self._new_cursors), reversed(self._replaced_cursors), strict=True):
            if previous is None:
                del self._cursors[(cursor.key, cursor.page)]
            else:
                self._cursors[(cursor.key, cursor.page)] = previous
        self._new_refs.clear()
        self._new_cursors.clear()
        self._replaced_cursors.clear()
        for kind in RefKind:
            self._counts[kind] = max((int(k[1:]) for k, r in self._refs.items() if r.kind is kind), default=0)

    def apply(self, changes: RefChanges) -> None:
        """Add recorded changes (replaying them: they are not new changes)."""
        for ref in changes.refs:
            existing = self._refs.get(ref.key)
            if existing is not None and existing != ref:
                raise ValueError(f"recorded key {ref.key} names something else already")
            self._store(ref)
        for cursor in changes.cursors:
            self._cursors[(cursor.key, cursor.page)] = cursor.cursor

    def citations(self, text: str) -> tuple[tuple[Ref, ...], tuple[str, ...]]:
        """The passages ``text`` cites (``[S#]``), in order of first citation, and the bracketed keys that
        name nothing shown in this session. (Shown ``D``/``H`` keys are neither.)"""
        cited: list[Ref] = []
        unknown: list[str] = []
        for group in CITATION.findall(text):
            for key in re.split(r"\s*[,;]\s*", group):
                ref = self._refs.get(key)
                if ref is None:
                    if key not in unknown:
                        unknown.append(key)
                elif ref.kind is RefKind.PASSAGE and ref not in cited:
                    cited.append(ref)
        return tuple(cited), tuple(unknown)

    def _store(self, ref: Ref) -> None:
        self._refs[ref.key] = ref
        self._keys[ref.identity] = ref.key
        number = int(ref.key[1:])
        self._counts[ref.kind] = max(self._counts[ref.kind], number)
