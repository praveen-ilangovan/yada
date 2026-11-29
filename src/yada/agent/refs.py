"""Reference keys: the short names the agent's model uses for what it has been shown.

The model never handles YADA's IDs or reading cursors. Each document, section and passage a tool
shows it gets a key: ``D1`` a document, ``H1`` a section (its heading), ``S1`` a passage (an FEU or a
block). A key is a session-scoped alias of one entity, and holds only that entity's ID: a key always
means the same entity within a session, and the same entity always has the same key, whichever tool
showed it. What is known about the entity (its document, label, pages, section) is resolved from the
entity itself, never copied here.

The registry also keeps reading cursors, by section key and page, so the model reads on by asking
for the next page and never sees a cursor.

Keys are assigned in the order things are shown, so the registry is rebuilt exactly by applying
its recorded changes (``RefChanges``) in order: that is how it survives restarts.
"""

from dataclasses import dataclass, field
from enum import StrEnum


class RefKind(StrEnum):
    DOCUMENT = "D"
    SECTION = "H"
    PASSAGE = "S"


class Entity(StrEnum):
    """What kind of entity a key names."""

    DOCUMENT = "document"
    BLOCK = "block"
    """A section's block (``H``), or a passage that is a block (``S``)."""
    UNIT = "unit"
    """A passage that is an FEU (``S``)."""


@dataclass(frozen=True, slots=True)
class Ref:
    """What a key names: the entity, by its ID."""

    key: str
    kind: RefKind
    entity: Entity
    id: str
    """The entity's ID: a document, block or unit (FEU) ID."""

    @property
    def identity(self) -> tuple[str, str]:
        """What it names: the same identity always has the same key."""
        return (self.kind.value, self.id)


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

    def add(self, kind: RefKind, entity: Entity, id: str) -> Ref:
        """The ref for this entity: the existing one, or a new one with the next key."""
        existing = self._keys.get((kind.value, id))
        if existing is not None:
            return self._refs[existing]
        self._counts[kind] += 1
        ref = Ref(f"{kind.value}{self._counts[kind]}", kind, entity, id)
        self._store(ref)
        self._new_refs.append(ref)
        return ref

    def get(self, key: str) -> Ref | None:
        return self._refs.get(key)

    def keys(self, kind: RefKind) -> list[str]:
        """The keys of this kind, in the order given."""
        return [key for key, ref in self._refs.items() if ref.kind is kind]

    def key_of(self, kind: RefKind, identity: str) -> str | None:
        """The key of a document (its ID), section (its block ID) or passage (its unit or block ID), if it has one."""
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

    def _store(self, ref: Ref) -> None:
        self._refs[ref.key] = ref
        self._keys[ref.identity] = ref.key
        number = int(ref.key[1:])
        self._counts[ref.kind] = max(self._counts[ref.kind], number)
