# ADR 0005: The γada brand identity

**Date:** 2026-11-30
**Status:** accepted. The brand assets are in `docs/design/brand/`.
Amended the same day: the γ is also the app icon, favicon and brand avatar.

## Context

The design baseline (2026-11-30) decided γ as the symbol and γada as the basis of the wordmark, and left the
typefaces and wordmark treatment open. The γada Type Lab explored sixteen typefaces, then narrowed to three
pairings, each with Jura for ada: Advent Pro γ, Fira Code γ and Noto Serif Display γ. The magnifying-glass motif was
dropped: the identity is purely typographic.

## Decision

The official identity is the Noto Serif Display γ + Jura ada pairing, at these values:

- **Wordmark:** γada.
- **γ:** Noto Serif Display, weight 300.
- **ada:** Jura, weight 400.
- **Scale** 1.0, **baseline shift** 0, **letter spacing** 0, **γ–a gap adjustment** 0.
- **Standalone symbol:** γ.
- **Colour:** monochrome, black on light grounds and white on dark grounds.

The reference is the Type Lab's Noto Serif Display artboard at its default settings. The marks are distributed as
outlined SVG, with PNG renders, generated from the fonts by a script rather than drawn.

### App icon, favicon and avatar (amendment, 2026-11-30)

The standalone γ, unchanged (Noto Serif Display 300), is YADA's app icon, favicon and brand avatar.

- **Tile:** a full-bleed square. Light: black γ on white. Dark: white γ on black. No corner radius is drawn; the
  platform applies its own mask.
- **Placement:** the γ is centred on its bounding box and is 64% of the tile's height. At that size it lies inside
  the tile's inscribed circle, so one tile also serves as the avatar under a circular crop.
- **Favicon:** `favicon.svg` follows the browser's colour scheme (the light tile, or the dark tile under
  `prefers-color-scheme: dark`); `favicon-light.ico` and `favicon-dark.ico` hold 16, 32 and 48 px.
- **Assets:** `docs/design/brand/icon/`, generated from the locked symbol SVG by `tools/build_icons.py`.

## Consequences

- The contrast between a calligraphic serif γ and a geometric ada is the identity; neither letterform is to be
  substituted or redrawn.
- The assets do not need the fonts installed. Regenerating them needs the two fonts, recorded by hash in
  `docs/design/brand/README.md`.
- The γ is not redrawn for small sizes. At 16 px its hairline arm renders faintly; the glyph stays recognisable.
- Still to decide: clear space and minimum size, a symbol and wordmark lockup, the application's interface
  typefaces, and any colour.
