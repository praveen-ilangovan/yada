"""Render a logical table as a Markdown document: heading, context, caption, GFM pipe table, notes, context.

GFM pipe tables cannot express merged cells or more than one header row, so (as the table's ``markdown_losses`` record):
multi-row headers are flattened into one row of header paths joined with a space, and a spanned cell's text is written
in its anchor position only, the covered positions left empty.
"""

from __future__ import annotations

from model import Table


def _escape(text: str) -> str:
    return text.replace("|", "\\|")


def pipe_table(table: Table) -> list[str]:
    """The GFM pipe table lines (also used by the representations)."""
    header = [" ".join(path) for path in table.header_paths()]
    hgrid = table.header_grid()
    # keep footnote markers that sit on header cells
    for c in range(table.n_cols):
        for r in range(len(hgrid)):
            cell, is_anchor, _, _ = hgrid[r][c]
            if is_anchor and cell.notes:
                header[c] += f" [{','.join(cell.notes)}]"
    lines = ["| " + " | ".join(_escape(x) for x in header) + " |"]
    aligns = ["---:" if col.kind == "number" else "---" for col in table.columns]
    lines.append("| " + " | ".join(aligns) + " |")
    for r, row in enumerate(table.body_grid()):
        texts = [_escape(cell.display) if anchor else "" for cell, anchor, _, _ in row]
        if table.body_rows[r].role in ("group", "subtotal", "total") and texts[0]:
            texts[0] = f"**{texts[0]}**"
        lines.append("| " + " | ".join(texts) + " |")
    return lines


def notes_lines(table: Table) -> list[str]:
    out = []
    for note in table.footnotes:
        out.append(f"[{note.marker}] {note.text}" if note.marker else note.text)
    return out


def render(table: Table) -> str:
    parts: list[str] = [f"# {table.heading}", ""]
    for paragraph in table.context_before:
        parts += [paragraph, ""]
    caption = table.caption
    if caption and table.caption_position == "above":
        parts += [f"**{caption}**", ""]
    parts += pipe_table(table)
    parts.append("")
    if caption and table.caption_position == "below":
        parts += [f"**{caption}**", ""]
    for line in notes_lines(table):
        parts += [line, ""]
    for paragraph in table.context_after:
        parts += [paragraph, ""]
    return "\n".join(parts).rstrip("\n") + "\n"
