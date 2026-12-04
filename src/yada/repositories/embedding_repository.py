"""Database operations for embeddings: documents' unit vectors and the specs they were made with.

Vectors are stored as little-endian 32-bit floats (4 bytes a dimension), the precision embedding
models compute in: a vector read back is its 32-bit value, whatever precision it was given in.
Each spec is stored once (``embedding_specs``), and its vectors refer to it by ID.
"""

import math
import struct
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import Engine, func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from yada.embeddings import DocumentEmbeddings, EmbeddingSpec, UnitEmbedding
from yada.exceptions import YadaException
from yada.ids import DocumentId, SpecId, UnitId
from yada.models import EmbeddingSpecRecord, UnitEmbeddingRecord


class EmbeddingsNotFoundError(YadaException):
    """No embeddings of the document are stored under the requested spec."""


class EmbeddingsAlreadyStoredError(YadaException):
    """The document's embeddings under this spec are already stored. Stored embeddings are never replaced."""


class StoredEmbeddingsError(YadaException):
    """Stored embeddings do not match their spec (e.g. a vector of the wrong length): the database was changed."""


@dataclass(frozen=True, slots=True)
class PackedVectors:
    """Stored vectors as stored: each little-endian 32-bit floats, ``dimensions`` of them (``4 * dimensions`` bytes)."""

    dimensions: int
    keys: tuple[tuple[DocumentId, UnitId, int], ...]
    """Each vector's document, unit and position among its document's units, in the order of ``vectors``."""
    vectors: tuple[bytes, ...]


class EmbeddingRepository:
    """Reads and writes documents' embeddings.

    Each operation runs in its own session and transaction, like the other repositories: it
    commits on success and rolls back on failure.
    """

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def save(self, embeddings: DocumentEmbeddings) -> None:
        """Store a document's embeddings, and their spec if it is new: all of them, or nothing if this raises.

        Raises ``EmbeddingsAlreadyStoredError`` if the document already has embeddings under the spec.
        """
        spec, dimensions = embeddings.spec, embeddings.spec.model.dimensions
        rows = [
            UnitEmbeddingRecord(
                spec_id=spec.id,
                unit_id=unit.unit_id,
                document_id=embeddings.document_id,
                position=unit.position,
                vector=_pack(unit.vector, dimensions),
            )
            for unit in embeddings.units
        ]
        try:
            with Session(self._engine) as session, session.begin():
                if self._count(session, embeddings.document_id, spec.id):
                    raise EmbeddingsAlreadyStoredError(
                        f"document {embeddings.document_id!r} already has embeddings under spec {spec.id!r}"
                    )
                if session.get(EmbeddingSpecRecord, spec.id) is None:
                    session.add(EmbeddingSpecRecord(id=spec.id, spec=spec.to_dict()))
                    session.flush()  # the spec before the vectors that refer to it
                session.add_all(rows)
        except IntegrityError as error:  # e.g. stored concurrently
            raise EmbeddingsAlreadyStoredError(
                f"document {embeddings.document_id!r}'s embeddings under spec {spec.id!r} could not be stored: "
                f"{error.orig}"
            ) from error

    def get(self, document_id: DocumentId, spec_id: SpecId) -> DocumentEmbeddings:
        """Document ``document_id``'s embeddings under spec ``spec_id``, in document order.

        Raises ``EmbeddingsNotFoundError`` if there are none, ``StoredEmbeddingsError`` if they
        do not match their spec.
        """
        with Session(self._engine) as session:
            record = session.get(EmbeddingSpecRecord, spec_id)
            rows = session.exec(
                select(UnitEmbeddingRecord)
                .where(UnitEmbeddingRecord.document_id == document_id, UnitEmbeddingRecord.spec_id == spec_id)
                .order_by(col(UnitEmbeddingRecord.position))
            ).all()
        if record is None or not rows:
            raise EmbeddingsNotFoundError(f"document {document_id!r} has no embeddings under spec {spec_id!r}")
        spec = _spec(record)
        if [row.position for row in rows] != list(range(len(rows))):
            raise StoredEmbeddingsError(f"document {document_id!r}'s stored units under {spec_id!r} have gaps")
        units = tuple(
            UnitEmbedding(row.unit_id, row.position, _unpack(row.vector, spec.model.dimensions)) for row in rows
        )
        return DocumentEmbeddings(document_id, spec, units)

    def packed_vectors(self, spec_id: SpecId, document_ids: Sequence[DocumentId]) -> PackedVectors:
        """Every vector stored under spec ``spec_id`` for ``document_ids``, as stored (packed, not decoded), each with
        its document, unit and position, in document then unit order. Read in one query; raises
        ``EmbeddingsNotFoundError`` for an unknown spec and ``StoredEmbeddingsError`` for a vector that does not match
        it."""
        with Session(self._engine) as session:
            record = session.get(EmbeddingSpecRecord, spec_id)
            if record is None:
                raise EmbeddingsNotFoundError(f"no embeddings are stored under spec {spec_id!r}")
            rows = session.exec(
                select(UnitEmbeddingRecord)
                .where(
                    UnitEmbeddingRecord.spec_id == spec_id,
                    col(UnitEmbeddingRecord.document_id).in_(list(document_ids)),
                )
                .order_by(col(UnitEmbeddingRecord.document_id), col(UnitEmbeddingRecord.position))
            ).all()
        dimensions = _spec(record).model.dimensions
        for row in rows:
            _check_size(row.vector, dimensions)
        return PackedVectors(
            dimensions,
            tuple((DocumentId(row.document_id), UnitId(row.unit_id), row.position) for row in rows),
            tuple(row.vector for row in rows),
        )

    def exists(self, document_id: DocumentId, spec_id: SpecId) -> bool:
        """Whether document ``document_id`` has embeddings stored under spec ``spec_id``."""
        with Session(self._engine) as session:
            return self._count(session, document_id, spec_id) > 0

    def exists_for_document(self, document_id: DocumentId) -> bool:
        """Whether document ``document_id`` has embeddings stored under any spec."""
        with Session(self._engine) as session:
            query = select(UnitEmbeddingRecord.unit_id).where(UnitEmbeddingRecord.document_id == document_id)
            return session.exec(query.limit(1)).first() is not None

    def embedded_among(self, document_ids: Sequence[DocumentId]) -> set[DocumentId]:
        """Which of ``document_ids`` have embeddings stored under any spec, in one query."""
        if not document_ids:
            return set()
        query = (
            select(UnitEmbeddingRecord.document_id)
            .where(col(UnitEmbeddingRecord.document_id).in_(document_ids))
            .distinct()
        )
        with Session(self._engine) as session:
            return {DocumentId(document_id) for document_id in session.exec(query).all()}

    def specs_for_document(self, document_id: DocumentId) -> list[EmbeddingSpec]:
        """The specs document ``document_id`` has embeddings under, oldest first."""
        with Session(self._engine) as session:
            records = session.exec(
                select(EmbeddingSpecRecord)
                .where(
                    col(EmbeddingSpecRecord.id).in_(
                        select(UnitEmbeddingRecord.spec_id).where(UnitEmbeddingRecord.document_id == document_id)
                    )
                )
                .order_by(col(EmbeddingSpecRecord.created_at), col(EmbeddingSpecRecord.id))
            ).all()
        return [_spec(record) for record in records]

    @staticmethod
    def _count(session: Session, document_id: DocumentId, spec_id: SpecId) -> int:
        query = select(func.count()).where(
            UnitEmbeddingRecord.document_id == document_id, UnitEmbeddingRecord.spec_id == spec_id
        )
        return session.exec(query).one()


def _spec(record: EmbeddingSpecRecord) -> EmbeddingSpec:
    try:
        spec = EmbeddingSpec.from_dict(record.spec)
    except ValueError as error:
        raise StoredEmbeddingsError(f"stored spec {record.id!r} is unreadable: {error}") from error
    if spec.id != record.id:
        raise StoredEmbeddingsError(f"stored spec {record.id!r} does not match its ID")
    return spec


def _pack(vector: Sequence[float], dimensions: int) -> bytes:
    if len(vector) != dimensions:
        raise ValueError(f"a vector of {len(vector)} dimensions, not the spec's {dimensions}")
    try:
        packed = struct.pack(f"<{dimensions}f", *vector)
    except (struct.error, OverflowError) as error:
        raise ValueError(f"a vector cannot be stored as 32-bit floats: {error}") from error
    if not all(math.isfinite(x) for x in struct.unpack(f"<{dimensions}f", packed)):
        raise ValueError("a vector has a value that is not finite as a 32-bit float")
    return packed


def _unpack(data: bytes, dimensions: int) -> tuple[float, ...]:
    _check_size(data, dimensions)
    return struct.unpack(f"<{dimensions}f", data)


def _check_size(data: bytes, dimensions: int) -> None:
    if len(data) != 4 * dimensions:
        raise StoredEmbeddingsError(f"a stored vector of {len(data)} bytes, not {dimensions} 32-bit floats")
