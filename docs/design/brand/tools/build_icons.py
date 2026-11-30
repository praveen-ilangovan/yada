# ruff: noqa: RUF001, RUF002, RUF003  (the Greek γ is intentional)
"""Build the γ app icon, favicon and avatar assets from the locked symbol SVG.

The γ is taken unchanged from ../svg/yada-symbol-black.svg (Noto Serif Display 300,
outlined). It is centred on a square tile: black γ on white (light) and white γ on
black (dark). The square is full bleed; platforms apply their own masks (rounded
corners, circles), and the γ sits inside the tile's inscribed circle so a circular
avatar crop never cuts it.

Usage: python build_icons.py <brand_dir>   (the folder holding svg/)
"""

import io
import re
import sys
from pathlib import Path

import resvg_py
from PIL import Image

TILE = 1024  # SVG units per tile side
SYMBOL_HEIGHT = 0.64  # γ height as a fraction of the tile side
GROUNDS = {"light": ("#FFFFFF", "#000000"), "dark": ("#000000", "#FFFFFF")}
PNG_SIZES = [16, 32, 48, 64, 128, 180, 192, 256, 512, 1024]
AVATAR_SIZES = [400, 800]
ICO_SIZES = [16, 32, 48]


def symbol(brand: Path) -> tuple[str, tuple[float, float, float, float]]:
    s = (brand / "svg" / "yada-symbol-black.svg").read_text(encoding="utf-8")
    vb = tuple(float(v) for v in re.search(r'viewBox="([^"]+)"', s).group(1).split())
    d = re.search(r' d="([^"]+)"', s).group(1)
    return d, vb  # type: ignore[return-value]


def tile_svg(d: str, vb: tuple[float, float, float, float], bg: str, ink: str) -> str:
    x, y, w, h = vb
    k = TILE * SYMBOL_HEIGHT / h
    tx = (TILE - w * k) / 2 - x * k
    ty = (TILE - h * k) / 2 - y * k
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {TILE} {TILE}" '
        f'width="{TILE}" height="{TILE}" role="img" aria-label="γ">'
        f"<title>γ</title>"
        f'<rect width="{TILE}" height="{TILE}" fill="{bg}"/>'
        f'<path fill="{ink}" transform="translate({tx:.2f} {ty:.2f}) scale({k:.5f})" d="{d}"/>'
        f"</svg>\n"
    )


def adaptive_favicon(d: str, vb: tuple[float, float, float, float]) -> str:
    """One SVG favicon that follows the browser's colour scheme."""
    light = tile_svg(d, vb, "#FFFFFF", "#000000")
    body = re.search(r"<title>γ</title>(.*)</svg>", light, re.S).group(1)
    body = body.replace('fill="#FFFFFF"', 'class="g"', 1).replace('fill="#000000"', 'class="i"', 1)
    style = (
        "<style>.g{fill:#FFFFFF}.i{fill:#000000}"
        "@media (prefers-color-scheme: dark){.g{fill:#000000}.i{fill:#FFFFFF}}</style>"
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {TILE} {TILE}" role="img" aria-label="γ">'
        f"<title>γ</title>{style}{body}</svg>\n"
    )


def png(svg: str, size: int) -> bytes:
    return bytes(resvg_py.svg_to_bytes(svg_string=svg, width=size, height=size))


def build(brand: Path) -> list[Path]:
    d, vb = symbol(brand)
    out = brand / "icon"
    (out / "png").mkdir(parents=True, exist_ok=True)
    written = []
    for name, (bg, ink) in GROUNDS.items():
        svg = tile_svg(d, vb, bg, ink)
        p = out / f"yada-icon-{name}.svg"
        p.write_text(svg, encoding="utf-8")
        written.append(p)
        for size in PNG_SIZES:
            p = out / "png" / f"yada-icon-{name}-{size}.png"
            p.write_bytes(png(svg, size))
            written.append(p)
        for size in AVATAR_SIZES:
            p = out / "png" / f"yada-avatar-{name}-{size}.png"
            p.write_bytes(png(svg, size))
            written.append(p)
        # favicon.ico: each size rendered from the vector, not downscaled from one bitmap
        images = [Image.open(io.BytesIO(png(svg, s))).convert("RGBA") for s in ICO_SIZES]
        p = out / f"favicon-{name}.ico"
        images[-1].save(p, format="ICO", sizes=[(s, s) for s in ICO_SIZES], append_images=images[:-1])
        written.append(p)
    p = out / "favicon.svg"
    p.write_text(adaptive_favicon(d, vb), encoding="utf-8")
    written.append(p)
    return written


if __name__ == "__main__":
    for path in build(Path(sys.argv[1])):
        print(path)
