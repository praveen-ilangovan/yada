# γada brand identity

**Status:** locked on 2026-11-30. See [ADR 0005](../../adr/0005-brand-identity.md).

<p>
<img src="svg/yada-wordmark-black.svg" alt="γada wordmark, black" height="96">
&nbsp;&nbsp;&nbsp;
<img src="svg/yada-symbol-black.svg" alt="γ symbol, black" height="96">
</p>

## Specification

| Element | Value |
|---|---|
| Wordmark | **γada** |
| γ | Noto Serif Display, weight 300 (width 100, the default) |
| ada | Jura, weight 400 |
| γ scale relative to ada | 1.0 |
| γ baseline shift | 0 |
| Letter spacing of ada | 0 |
| γ–a gap adjustment | 0 (the γ's own advance width, nothing added) |
| Standalone symbol | γ, as set in the wordmark |
| Colour | Monochrome. Black `#000000` on light grounds, white `#FFFFFF` on dark grounds |

The reference rendering is the "Noto Serif Display γ + Jura ada" artboard of the γada Type Lab at its default settings.

## Assets

All marks are outlined: the glyphs are converted to paths, so no font needs to be installed. The background is transparent and the artwork is cropped tight to the ink.

| File | Use |
|---|---|
| `svg/yada-wordmark-black.svg` | Wordmark on light grounds |
| `svg/yada-wordmark-white.svg` | Wordmark on dark grounds |
| `svg/yada-symbol-black.svg` | Symbol on light grounds |
| `svg/yada-symbol-white.svg` | Symbol on dark grounds |
| `png/yada-wordmark-{black,white}-{64,128,256,512}.png` | Wordmark PNGs; the number is the height in pixels |
| `png/yada-symbol-{black,white}-{64,128,256,512,1024}.png` | Symbol PNGs; the number is the height in pixels |

SVG is the master. Use the PNGs only where SVG is not accepted.

## Not yet defined

These need a decision before they are produced:

- clear space and minimum size;
- a square symbol container, for an app icon, favicon or avatar;
- a lockup of the symbol beside the wordmark, if one is wanted;
- the typefaces for the application interface (the brand fonts are not automatically the UI fonts).

## Rebuilding the assets

The assets are generated, not drawn, by `tools/build_brand_assets.py` (SVG) and `tools/render_png.py` (PNG). The first shapes the text with HarfBuzz, as a browser sets it, and converts the glyphs to outlines.

```sh
# Source fonts: the variable fonts from github.com/google/fonts
#   ofl/notoserifdisplay/NotoSerifDisplay[wdth,wght].ttf
#   ofl/jura/Jura[wght].ttf
uv run --no-project --with fonttools --with uharfbuzz \
  python tools/build_brand_assets.py NotoSerifDisplay.ttf Jura.ttf svg
uv run --no-project --with resvg-py python tools/render_png.py svg png
```

The fonts used on 2026-11-30 had these SHA-256 hashes:

- `NotoSerifDisplay[wdth,wght].ttf`: `4b661adcf6a5d38bf5befdc4d976e8a7238a4aeb57e62c1c1a67775380a09df9`
- `Jura[wght].ttf`: `188b415d44810d68b4d6b4a8c281f864184c2b8edc5e88e6357c89f7b44075bf`

`render_png.py` also writes `check-*.png` sheets (each mark on its intended ground) one folder above its output, for review. They are not assets.

## Licences

Both typefaces are under the SIL Open Font License 1.1. Artwork made with them, including outlined logos, is not itself subject to the licence. The font files are not stored in this repository.
