"""Render the outlined SVGs to transparent PNGs at fixed heights, plus a check sheet."""

import re
import sys
from pathlib import Path

import resvg_py

svg_dir, png_dir = Path(sys.argv[1]), Path(sys.argv[2])
png_dir.mkdir(parents=True, exist_ok=True)
HEIGHTS = {"wordmark": [64, 128, 256, 512], "symbol": [64, 128, 256, 512, 1024]}
for svg in sorted(svg_dir.glob("*.svg")):
    kind = svg.stem.split("-")[1]
    for h in HEIGHTS[kind]:
        data = resvg_py.svg_to_bytes(svg_string=svg.read_text(), height=h)
        (png_dir / f"{svg.stem}-{h}.png").write_bytes(bytes(data))


# check sheet: each mark on its intended ground
def on(svg, bg, pad=0.25):
    s = svg.read_text()
    x, y, w, h = map(float, re.search(r'viewBox="([^"]+)"', s).group(1).split())
    p = h * pad
    inner = re.search(r"(<path.*?/>)", s).group(1)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x - p} {y - p} {w + 2 * p} {h + 2 * p}">'
        f'<rect x="{x - p}" y="{y - p}" width="{w + 2 * p}" height="{h + 2 * p}" fill="{bg}"/>{inner}</svg>'
    )


GROUNDS = [
    ("wordmark-black", "#FFFFFF"),
    ("wordmark-white", "#000000"),
    ("symbol-black", "#FFFFFF"),
    ("symbol-white", "#000000"),
]
for name, bg in GROUNDS:
    data = resvg_py.svg_to_bytes(svg_string=on(svg_dir / f"yada-{name}.svg", bg), height=400)
    (png_dir.parent / f"check-{name}.png").write_bytes(bytes(data))
