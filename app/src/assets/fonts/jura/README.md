# Jura

γada's Display typeface (ADR 0005 names Jura as the wordmark's "ada"), self-hosted so the app needs no network to show
it.

- **File:** `Jura-Variable.woff2`, a variable font with one weight axis (`wght`, 300–700), covering Latin, Greek and
  Cyrillic.
- **Copyright:** 2019 The Jura Project Authors (<https://github.com/ossobuffo/jura>).
- **Licence:** SIL Open Font License 1.1, in `OFL.txt` beside this file. The licence travels with the font file.
- **Source:** `ofl/jura/Jura[wght].ttf` in the Google Fonts repository (<https://github.com/google/fonts>), commit
  `4e4afd57a6` (upstream commit `f9df75d92c93324e74e5ec0df6d91c8ee4b84b5a`). The TTF's SHA-256 is
  `188b415d44810d68b4d6b4a8c281f864184c2b8edc5e88e6357c89f7b44075bf`.
- **Conversion:** compressed to WOFF2 with fontTools (`fonttools ttLib.woff2 compress`), unchanged otherwise: no
  subsetting, no renaming. The WOFF2's SHA-256 is `3716982e8cb6538ad1b0102d00018b32f308a157295149894fb86861eb8cb577`.

The `@font-face` rule, its fallback and how it loads are in `app/src/index.css`.
