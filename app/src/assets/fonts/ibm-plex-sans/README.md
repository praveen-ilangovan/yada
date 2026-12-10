# IBM Plex Sans

γada's experimental Interface typeface, self-hosted so the app needs no network to show it.

- **File:** `IBMPlexSans-Variable.woff2`, a variable font with a weight axis (`wght`, 100–700; the app uses 400, 500 and
  600) and a width axis (`wdth`, 75–100; the app uses the default, 100). Upright only.
- **Copyright:** 2017 IBM Corp., with Reserved Font Name "Plex".
- **Licence:** SIL Open Font License 1.1, in `OFL.txt` beside this file. The licence travels with the font file.
- **Source:** `ofl/ibmplexsans/IBMPlexSans[wdth,wght].ttf` in the Google Fonts repository
  (<https://github.com/google/fonts>), commit `0b58fb3700` (upstream <https://github.com/googlefonts/plex>, a fork of
  <https://github.com/IBM/plex>, commit `3e312890b3b9e47378b30dedfe4196a42151243c`). The TTF's SHA-256 is
  `3b031aa4216174205bd8471f88a49b91f093169e9e87bd5262242bc5967fe2e3`.
- **Conversion:** compressed to WOFF2 with fontTools (`fonttools ttLib.woff2 compress`), unchanged otherwise: no
  subsetting, no instancing, no renaming. The font is not reduced to the weights the app uses, because a modified font
  may not keep the Reserved Font Name. The WOFF2's SHA-256 is
  `4aea8c49bb04155bced7cdea9ed0ed86b5a45da94b2ca54065ac9cb4098efcdb`.

The `@font-face` rule, its fallback and how it loads are in `app/src/index.css`.
