"""Renders the descriptor audit (``REPORT.md``) as a review page: ``<out>/index.html`` plus ``<out>/images/``.

The page carries the report's text unchanged (rendered from Markdown with markdown-it, YADA's own Markdown library);
section 6's long artefacts sit in collapsible blocks, complete. Styling follows YADA's Graphite palette and type.

Usage (from the repository root):
    uv run python eval/experiments/table-raw-baseline/audit/descriptors/build_page.py <out-dir>
"""

import html
import re
import shutil
import sys
from pathlib import Path

from markdown_it import MarkdownIt

HERE = Path(__file__).resolve().parent

STYLE = """
<title>BERT Descriptor Audit</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Jura:wght@500;600&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
/* Layout: a sticky contents rail beside one reading column; artefacts collapse, tables scroll in place. */
:root {
  --bg: #f4f3f0; --surface: #ffffff; --muted: #e9e7e2; --fg: #1f1f1e; --fg-2: #55534f;
  --line: #d6d3cc; --mark: #fde68a; --mark-line: #b45309;
  --font-display: 'Jura', system-ui, sans-serif;
  --font-body: 'IBM Plex Sans', system-ui, -apple-system, sans-serif;
  --font-mono: 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg: #303030; --surface: #3a3a3a; --muted: #424242; --fg: #e8e6e1; --fg-2: #b0b0b0;
  --line: #484848; --mark: #fde68a; --mark-line: #d97706; color-scheme: dark } }
:root[data-theme="dark"] {
  --bg: #303030; --surface: #3a3a3a; --muted: #424242; --fg: #e8e6e1; --fg-2: #b0b0b0;
  --line: #484848; --mark: #fde68a; --mark-line: #d97706; color-scheme: dark }
body { background: var(--bg); color: var(--fg); font: 15px/1.6 var(--font-body); }
.wrap { display: grid; grid-template-columns: 15rem minmax(0, 1fr); gap: 2.5rem; max-width: 78rem; margin: 0 auto;
  padding-block: 2rem 4rem; padding-left: max(16px, env(safe-area-inset-left, 0px));
  padding-right: max(16px, env(safe-area-inset-right, 0px)); }
nav { position: sticky; top: calc(env(safe-area-inset-top, 0px) + 1rem); align-self: start; max-height: calc(100vh - 2rem);
  overflow-y: auto; font-size: 13px; border-right: 1px solid var(--line); padding-right: 1rem; }
nav .eyebrow { font-family: var(--font-display); letter-spacing: .08em; text-transform: uppercase; color: var(--fg-2); font-size: 12px; }
nav a { display: block; color: var(--fg-2); text-decoration: none; padding: .2rem 0; }
nav a.l3 { padding-left: .8rem; font-size: 12.5px; }
nav a:hover, nav a:focus-visible { color: var(--fg); }
main { min-width: 0; max-width: 54rem; }
h1, h2, h3 { font-family: var(--font-display); font-weight: 600; text-wrap: balance; line-height: 1.25; }
h1 { font-size: 2rem; margin: 0 0 .5rem; }
h2 { font-size: 1.45rem; margin: 2.75rem 0 .75rem; padding-top: 1rem; border-top: 1px solid var(--line); }
h3 { font-size: 1.15rem; margin: 2rem 0 .5rem; }
h4 { font-size: 1rem; margin: 1.25rem 0 .5rem; }
p, li { max-width: 68ch; }
a { color: inherit; }
strong { font-weight: 600; }
code { font-family: var(--font-mono); font-size: .88em; background: var(--muted); padding: .05em .3em; border-radius: 3px; }
pre { background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: .85rem 1rem; overflow-x: auto;
  font: 12.5px/1.55 var(--font-mono); white-space: pre-wrap; word-break: break-word; }
pre code { background: none; padding: 0; font-size: inherit; }
.tbl { overflow-x: auto; margin: .75rem 0 1.25rem; }
table { border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; min-width: 100%; }
th, td { border-bottom: 1px solid var(--line); padding: .35rem .6rem; text-align: left; vertical-align: top; }
th { font-weight: 600; color: var(--fg-2); background: var(--muted); }
td strong { background: var(--mark); color: #1f1f1e; padding: 0 .2em; border-radius: 2px; }
img { max-width: 100%; height: auto; background: #fff; border: 1px solid var(--line); border-radius: 4px; }
details { border: 1px solid var(--line); border-radius: 6px; margin: .6rem 0; background: var(--surface); }
summary { cursor: pointer; padding: .55rem .9rem; font-weight: 500; }
summary:focus-visible { outline: 2px solid var(--mark-line); outline-offset: 2px; }
details > .body { padding: 0 .9rem .6rem; }
.lede { color: var(--fg-2); max-width: 68ch; }
@media (max-width: 860px) { .wrap { grid-template-columns: minmax(0, 1fr); } nav { display: none; } }
@media (prefers-reduced-motion: reduce) { * { scroll-behavior: auto !important; } }
</style>
"""  # noqa: E501 (CSS written verbatim to the page; wrapping would change the output)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"<[^>]+>", "", text).lower()).strip("-")[:60]


def render(md: MarkdownIt, text: str) -> str:
    out = md.render(text)
    return re.sub(r"<table>", '<div class="tbl"><table>', out).replace("</table>", "</table></div>")


def main() -> None:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(HERE / "images", out / "images", dirs_exist_ok=True)
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    report = (HERE / "REPORT.md").read_text(encoding="utf-8")
    head, _, artefacts = report.partition("\n## 6. Artefacts, in full, per table\n")
    parts = [render(md, head)]
    # Section 6: per table, analysis and retrieval stay open; each "####" artefact becomes a collapsible block.
    six = "## 6. Artefacts, in full, per table\n" + artefacts
    for chunk in re.split(r"(?m)^(?=### 6\.\d )", six):
        pieces = re.split(r"(?m)^#### (.+)$", chunk)
        parts.append(render(md, pieces[0]))
        for title, body in zip(pieces[1::2], pieces[2::2], strict=True):
            parts.append(
                f'<details><summary>{html.escape(title)}</summary><div class="body">{render(md, body)}</div></details>'
            )
    body = "\n".join(parts)
    toc = []

    def anchor(m: re.Match) -> str:
        level, inner = m.group(1), m.group(2)
        ident = slug(inner)
        if level in ("2", "3") and not inner.startswith(("Methodology", "Results", "Summary")):
            toc.append(f'<a class="l{level}" href="#{ident}">{re.sub(r"<[^>]+>", "", inner)}</a>')
        return f'<h{level} id="{ident}">{inner}</h{level}>'

    body = re.sub(r"<h([1-4])>(.*?)</h\1>", anchor, body)
    page = (
        STYLE
        + '<div class="wrap"><nav aria-label="Contents"><p class="eyebrow">Contents</p>'
        + "".join(toc)
        + "</nav><main>"
        + body
        + "</main></div>"
    )
    (out / "index.html").write_text(page, encoding="utf-8")
    print(f"wrote {out / 'index.html'} ({len(page)} characters)")


if __name__ == "__main__":
    main()
