"""What YADA extracts today for each rendered table: its own parsers and content readers, used read-only.

For each document the production parser (``yada.parsers.create_parser``) builds the block tree and the production
content reader (``yada.content.create_content_reader``) returns each block's content, exactly as the agent's reading
tools would receive it. Nothing is stored: no database, no Library, no benchmark data. The PDF parser loads the
PP-DocLayoutV3 weights from YADA's local models directory (never downloaded here); if they or the ``layout`` runtime are
missing, PDF extraction is reported as unavailable instead.

Output per document: every block (type, depth, page range, the first characters of its content) and the content of
every TABLE block, so the dataset records not only the table text but where the caption, notes and context went.
"""

from __future__ import annotations

import io
from typing import Any

from yada.content import create_content_reader
from yada.models import Block, BlockType, FileType
from yada.parsers import ParsedBlock, create_parser

DOC_ID = "tablesemanticsdoc0001"  # 21 characters, like a real id; never stored


def _flatten(blocks: list[ParsedBlock], depth: int = 0) -> list[tuple[int, ParsedBlock]]:
    out: list[tuple[int, ParsedBlock]] = []
    for b in blocks:
        out.append((depth, b))
        out += _flatten(b.children, depth + 1)
    return out


_PARSERS: dict[FileType, Any] = {}


def _parser(file_type: FileType) -> Any:
    if file_type not in _PARSERS:
        _PARSERS[file_type] = create_parser(file_type)
    return _PARSERS[file_type]


def extract(data: bytes, file_type: FileType) -> dict[str, Any]:
    parsed = _parser(file_type).parse(io.BytesIO(data))
    flat = _flatten(parsed.blocks)
    blocks = [
        Block(document_id=DOC_ID, type=b.type, position=i, source_location=b.source_location)
        for i, (_, b) in enumerate(flat)
    ]
    reader = create_content_reader(file_type)
    readable = [blk for blk in blocks if blk.type in (BlockType.SECTION, BlockType.BODY, BlockType.TABLE)]
    contents = {c.block_id: c for c in reader.read(io.BytesIO(data), readable)}
    listing = []
    tables = []
    for (depth, pb), blk in zip(flat, blocks, strict=True):
        content = contents.get(blk.id)
        text: str | None = None
        media = None
        if content is not None and content.data is not None:
            media = content.media_type
            text = content.data.decode("utf-8") if isinstance(content.data, bytes) else content.data
        loc = pb.source_location
        pages = [loc.get("start_page"), loc.get("end_page")] if "start_page" in loc else None
        listing.append(
            {
                "type": pb.type.value,
                "depth": depth,
                "pages": pages,
                "preview": (text or "")[:100].replace("\n", " / "),
            }
        )
        if pb.type is BlockType.TABLE:
            tables.append({"media_type": media, "pages": pages, "source_location": loc, "content": text or ""})
    return {"provenance": parsed.provenance, "blocks": listing, "tables": tables}
