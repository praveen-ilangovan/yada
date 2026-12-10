# Source Serif 4

γada's experimental Reading typeface (generated answers and rendered Markdown), self-hosted so the app needs no network
to show it.

- **Files:** `SourceSerif4-Variable.woff2` (upright) and `SourceSerif4-Italic-Variable.woff2` (italic), variable fonts
  with a weight axis (`wght`, 200–900) and an optical size axis (`opsz`, 8–60, applied automatically from the font
  size), so bold, semibold and italic text are the font's own, never synthesised.
- **Copyright:** 2014 The Source Serif 4 Project Authors (<https://github.com/adobe-fonts/source-serif>).
- **Licence:** SIL Open Font License 1.1, in `OFL.txt` beside these files. The licence travels with the font files.
- **Source:** `ofl/sourceserif4/SourceSerif4[opsz,wght].ttf` and `SourceSerif4-Italic[opsz,wght].ttf` in the Google
  Fonts repository (<https://github.com/google/fonts>), commit `b1748ccf96` (upstream
  <https://github.com/adobe-fonts/source-serif>, commit `b3980ade53bb3d023a0006076d05349236b309b1`).
- **Conversion:** compressed to WOFF2 with fontTools (`fonttools ttLib.woff2 compress`), unchanged otherwise: no
  subsetting, no instancing, no renaming.

| File | TTF SHA-256 | WOFF2 SHA-256 |
|---|---|---|
| Upright | `97b2d4da6e3cb494b5a1e66ae176914d852ccabef49e0c02c0df25f3e39aca0b` | `4453d73855919eb67a8291bf2bad07782ecaf8af0e4e363d58948ff993209d51` |
| Italic | `15fbc7e4679489a501998c3669272637a6646388ef7e4bd77eebb5bf967a1f42` | `a5e93099350c2768f7939fa51503641c961550830fb2a02083f5cf11adf227b5` |

The `@font-face` rules, their fallback and how they load are in `app/src/index.css`.
