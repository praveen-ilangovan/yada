# ruff: noqa: RUF001, RUF002, RUF003  (the Greek γ and the en dash are intentional)
"""Build YADA's brand assets as outlined SVG (and PNG renders).

Specification (locked 2026-11-30):
  γ   Noto Serif Display, weight 300 (width 100)
  ada Jura, weight 400
  scale 1.0, baseline shift 0, letter spacing 0, γ–a gap 0
  monochrome: black ink for light grounds, white ink for dark grounds

The text is shaped with HarfBuzz, as a browser would set it, then converted to
outlines so the assets do not depend on installed fonts.

Usage: python build_brand_assets.py <NotoSerifDisplay.ttf> <Jura.ttf> <out_dir>
"""

import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

EM = 1000  # output units per em; the wordmark is set at 1000 units
INKS = {"black": "#000000", "white": "#FFFFFF"}


def instance(path, coords):
    font = TTFont(path)
    inst = instancer.instantiateVariableFont(font, coords)
    tmp = Path(path).with_suffix(f".{'-'.join(f'{k}{v}' for k, v in coords.items())}.ttf")
    inst.save(tmp)
    return TTFont(tmp), tmp.read_bytes()


def shape(font_bytes, text):
    face = hb.Face(font_bytes)
    font = hb.Font(face)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": True})
    return [
        (info.codepoint, pos.x_advance, pos.x_offset, pos.y_offset)
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions, strict=True)
    ], face.upem


def outline(ttfont, runs, upem, x0, path_pen, bounds_pen):
    """Draw shaped glyphs at pen x0 (output units); return the new pen x."""
    gs = ttfont.getGlyphSet()
    order = ttfont.getGlyphOrder()
    k = EM / upem
    x = x0
    for gid, adv, xo, yo in runs:
        name = order[gid]
        # font units → output units, y flipped for SVG
        t = (k, 0, 0, -k, x + xo * k, -yo * k)
        gs[name].draw(TransformPen(path_pen, t))
        gs[name].draw(TransformPen(bounds_pen, t))
        x += adv * k
    return x


def build(noto_path, jura_path, out):
    out.mkdir(parents=True, exist_ok=True)
    noto, noto_b = instance(noto_path, {"wght": 300, "wdth": 100})
    jura, jura_b = instance(jura_path, {"wght": 400})

    pieces = {}

    # Wordmark: γ then ada, same size, shared baseline, no added gap or tracking.
    pen, bp = SVGPathPen(None), BoundsPen(None)
    g_runs, g_upem = shape(noto_b, "γ")
    x = outline(noto, g_runs, g_upem, 0, pen, bp)
    a_runs, a_upem = shape(jura_b, "ada")
    outline(jura, a_runs, a_upem, x, pen, bp)
    pieces["wordmark"] = (pen.getCommands(), bp.bounds)

    # Symbol: γ alone.
    pen, bp = SVGPathPen(None), BoundsPen(None)
    outline(noto, g_runs, g_upem, 0, pen, bp)
    pieces["symbol"] = (pen.getCommands(), bp.bounds)

    written = []
    for kind, (d, (xmin, ymin, xmax, ymax)) in pieces.items():
        w, h = xmax - xmin, ymax - ymin
        vb = f"{xmin:.2f} {ymin:.2f} {w:.2f} {h:.2f}"
        for ink, hexv in INKS.items():
            title = "γada" if kind == "wordmark" else "γ"
            svg = (
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" '
                f'width="{w:.0f}" height="{h:.0f}" role="img" aria-label="{title}">'
                f"<title>{title}</title>"
                f'<path fill="{hexv}" d="{d}"/></svg>\n'
            )
            p = out / f"yada-{kind}-{ink}.svg"
            p.write_text(svg, encoding="utf-8")
            written.append(p)
    return written


if __name__ == "__main__":
    for p in build(sys.argv[1], sys.argv[2], Path(sys.argv[3])):
        print(p)
