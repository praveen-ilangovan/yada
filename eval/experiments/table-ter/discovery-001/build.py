"""Builds PROPOSAL.md from PROPOSAL.template.md, the generated representations and questions.json (standard library).

Everything quoted (tables, structural facts, token counts, word overlaps) is copied or computed here, never retyped.
Token counts come from tokens.json, written by count_tokens.py.

Usage (from this folder): python3 build.py
"""

import html
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
TER = HERE.parent
IDS = ["PGS", "T03", "T05"]
STOP = {
    *[
        "a",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "get",
        "how",
        "i",
        "if",
        "in",
        "is",
        "it",
        "its",
        "many",
        "much",
        "of",
        "on",
        "or",
        "so",
    ],
    *[
        "the",
        "there",
        "their",
        "them",
        "this",
        "to",
        "under",
        "what",
        "when",
        "where",
        "which",
        "who",
        "with",
        "my",
        "me",
        "each",
        "one",
        "into",
        "than",
        "then",
    ],
}
LEVEL = " \u203a "
TIMES = "\u00d7"


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 1}


def table_html(tid: str) -> str:
    data = json.loads((TER / "representations" / tid / "reference" / "docling-tabledata.json").read_text())
    rows: dict[int, list[dict]] = {}
    for c in data["table_cells"]:
        rows.setdefault(c["start_row_offset_idx"], []).append(c)
    out = ["<table>"]
    for r in range(data["num_rows"]):
        cells = []
        for c in sorted(rows.get(r, []), key=lambda c: c["start_col_offset_idx"]):
            tag = "th" if c["column_header"] else "td"
            attrs = (f' colspan="{c["col_span"]}"' if c["col_span"] > 1 else "") + (
                f' rowspan="{c["row_span"]}"' if c["row_span"] > 1 else ""
            )
            cells.append(f"<{tag}{attrs}>{'<br>'.join(html.escape(p) for p in c['text'].split(chr(10)))}</{tag}>")
        out.append("<tr>" + "".join(cells) + "</tr>")
    return "\n".join([*out, "</table>"])


def facts(tid: str) -> str:
    run = json.loads((TER / "representations" / tid / "run.json").read_text())
    f, s = run["reading"], run["structure"]
    ident = s["identifier_column"]
    lines = [
        f"- Grid: {f['rows']} rows {TIMES} {f['grid_columns']} columns, {f['cells']} cells; "
        f"header rows {f['header_rows_marked']}.",
        f"- Column spans (row, column, span): {f['column_spans'] or 'none'}; row spans: {f['row_spans'] or 'none'}.",
        f"- Multi-paragraph cells: {len(f['multi_paragraph_cells'])}; empty cells: {len(f['empty_cells'])}.",
        "- Header paths: " + "; ".join(LEVEL.join(p) for p in s["header_paths"]) + ".",
        f"- E's identifier column: {ident} ({LEVEL.join(s['header_paths'][ident]) if ident is not None else 'none'}).",
    ]
    return "\n".join(lines)


def main() -> None:
    q = json.loads((HERE / "questions.json").read_text())
    tokens = json.loads((HERE / "tokens.json").read_text())
    texts = {t: (TER / "representations" / t / "D.txt").read_text() for t in IDS}
    vocab = {t: words(texts[t]) for t in IDS}

    def fmt(v: object) -> str:
        return "all" if v == "all" else ", ".join(v)  # type: ignore[arg-type]

    rows = []
    for x in q["questions"]:
        shared = {t: sorted(words(x["text"]) & vocab[t]) for t in IDS}
        overlap = "; ".join(f"{t}: {', '.join(shared[t]) or '—'}" for t in IDS)
        rows.append(
            f"| {x['id']} | {x['intention']} | {x['text']} | {x['table']} | rows: {fmt(x['rows'])}<br>columns: "
            f"{fmt(x['columns'])} | {x['why']} | {overlap} |"
        )
    neg = [f"| {x['id']} | {x['intention']} | {x['text']} | {x['why']} |" for x in q["optional_negative_controls"]]
    tok_rows = []
    for key, v in tokens["counts"].items():
        tok_rows.append(f"| {key} | {v['chars']:,} | {v['tokens']:,} | {v['tokens'] / tokens['num_ctx']:.0%} |")
    fill = {
        **{f"TABLE_{t}": table_html(t) for t in IDS},
        **{f"FACTS_{t}": facts(t) for t in IDS},
        **{f"D_{t}": texts[t] for t in IDS},
        **{f"E_{t}": (TER / "representations" / t / "E.txt").read_text() for t in IDS},
        "T03_CAPTIONED_D_HEAD": "\n".join((TER / "representations/T03/captioned/D.txt").read_text().splitlines()[:4]),
        "T03_CAPTIONED_TAIL": (TER / "representations/T03/captioned/D.txt").read_text().splitlines()[-1],
        "QUESTIONS": "\n".join(rows),
        "NEGATIVE": "\n".join(neg),
        "TOKENS": "\n".join(tok_rows),
        "TOKEN_SETUP": tokens["setup"],
    }
    text = (HERE / "PROPOSAL.template.md").read_text()
    for k, v in fill.items():
        text = text.replace("{{" + k + "}}", v)
    if "{{" in text:
        raise SystemExit(f"unfilled: {re.findall(r'{{[A-Z_0-9]+}}', text)}")
    (HERE / "PROPOSAL.md").write_text(text)
    print("PROPOSAL.md", len(text))


if __name__ == "__main__":
    main()
