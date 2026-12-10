"""BlockRepository and the block structure the database guarantees."""

from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError

from yada.ids import BlockId, DocumentId, new_id
from yada.models import Block, BlockType, Document, FileType, SourceType
from yada.repositories.block_repository import BlockNotFoundError, BlockRepository
from yada.repositories.document_repository import DocumentRepository


def add_document(engine: Engine) -> DocumentId:
    document = Document(storage_id=new_id(), source_type=SourceType.FILE, location="/notes.md", file_type=FileType.MD)
    return DocumentRepository(engine).create(document).id


def block(document_id: DocumentId, position: int, parent_id: BlockId | None = None, **values: Any) -> Block:
    fields: dict[str, Any] = {"type": BlockType.BODY, **values}
    return Block(document_id=document_id, parent_id=parent_id, position=position, **fields)


def test_block_tree_round_trips(engine: Engine) -> None:
    repository = BlockRepository(engine)
    document_id, other_document_id = add_document(engine), add_document(engine)
    section = block(
        document_id,
        0,
        type=BlockType.SECTION,
        source_location={"lines": [1, 4]},
        assets=[{"storage_id": "b"}, {"storage_id": "a"}],
    )
    first, second = block(document_id, 0, section.id), block(document_id, 1, section.id)
    # Positions are per parent: these reuse position 0 without conflict.
    elsewhere = [block(document_id, 1), block(other_document_id, 0)]

    repository.create_all([section, first, second, *elsewhere])

    stored = repository.get(section.id)
    assert stored.model_dump() == section.model_dump()
    assert stored.source_location == {"lines": [1, 4]}
    assert stored.assets == [{"storage_id": "b"}, {"storage_id": "a"}]  # in order
    assert repository.get(first.id).assets == []
    assert repository.get(second.id).parent_id == section.id


@pytest.mark.parametrize(
    "case",
    [
        "unknown-document",
        "unknown-parent",
        "parent-in-another-document",
        "duplicate-sibling-position",
        "duplicate-top-level-position",
        "negative-position",
        "heading-on-a-block-not-a-section",
    ],
)
def test_database_rejects_invalid_structure(engine: Engine, case: str) -> None:
    repository = BlockRepository(engine)
    document_id, other_document_id = add_document(engine), add_document(engine)
    section = block(document_id, 0, type=BlockType.SECTION)
    repository.create_all([section, block(document_id, 0, section.id)])

    invalid = {
        "unknown-document": block(DocumentId("nonexistent"), 0),
        "unknown-parent": block(document_id, 0, BlockId("nonexistent")),
        "parent-in-another-document": block(
            other_document_id, 1, section.id
        ),  # free position: only the document differs
        "duplicate-sibling-position": block(document_id, 0, section.id),
        "duplicate-top-level-position": block(document_id, 0),
        "negative-position": block(document_id, -1),
        "heading-on-a-block-not-a-section": block(document_id, 1, section.id, heading="Not a section"),
    }[case]

    with pytest.raises(IntegrityError):
        repository.create_all([invalid])


def test_a_section_keeps_its_heading_which_may_be_empty_or_unknown(engine: Engine) -> None:
    repository = BlockRepository(engine)
    document_id = add_document(engine)
    titled = block(document_id, 0, type=BlockType.SECTION, heading="Results\nand  discussion")
    empty = block(document_id, 1, type=BlockType.SECTION, heading="")
    unknown = block(document_id, 2, type=BlockType.SECTION)

    repository.create_all([titled, empty, unknown, block(document_id, 0, titled.id)])

    assert repository.get(titled.id).heading == "Results\nand  discussion"  # as projected: kept as it is
    assert repository.get(empty.id).heading == ""
    assert repository.get(unknown.id).heading is None


def test_failed_create_all_saves_nothing(engine: Engine) -> None:
    repository = BlockRepository(engine)
    document_id = add_document(engine)
    valid = block(document_id, 0)

    with pytest.raises(IntegrityError):
        repository.create_all([valid, block(document_id, 1, BlockId("nonexistent"))])

    with pytest.raises(BlockNotFoundError):
        repository.get(valid.id)


def test_many_blocks_and_documents_are_queried_in_chunks_with_nothing_left_out(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    from yada.repositories import block_repository

    monkeypatch.setattr(block_repository, "IN_CHUNK", 2)  # SQLite binds a bounded number of parameters per query
    repository = BlockRepository(engine)
    documents = [add_document(engine) for _ in range(3)]
    blocks = [block(d, n, type=t) for d in documents for n, t in enumerate((BlockType.BODY, BlockType.TABLE))]
    repository.create_all(blocks)

    found = repository.get_many([b.id for b in blocks] + [BlockId("nowhere")])
    counts = repository.type_counts(documents)

    assert set(found) == {b.id for b in blocks}  # across three chunks of two
    assert counts == {document: {BlockType.BODY: 1, BlockType.TABLE: 1} for document in documents}
    assert repository.type_counts([]) == {} and repository.get_many([]) == {}
