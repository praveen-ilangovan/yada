# IBM Plex Mono

γada's Technical typeface (code, filenames, model and tool identifiers, file-type badges), self-hosted so the app needs
no network to show it.

- **Files:** six static styles, each loaded only when the page uses it: Regular (400), Italic (400), Medium (500),
  SemiBold (600), Bold (700) and Bold Italic (700).
- **Copyright:** 2017 IBM Corp., with Reserved Font Name "Plex".
- **Licence:** SIL Open Font License 1.1, in `OFL.txt` beside these files. The licence travels with the font files.
- **Source:** `ofl/ibmplexmono/IBMPlexMono-<Style>.ttf` in the Google Fonts repository
  (<https://github.com/google/fonts>), commit `431022a4ee` (upstream <https://github.com/googlefonts/plex>, a fork of
  <https://github.com/IBM/plex>, commit `9ab3b5b3b96325fb20f365ee0804adca92024cbf`).
- **Conversion:** each compressed to WOFF2 with fontTools (`fonttools ttLib.woff2 compress`), unchanged otherwise: no
  subsetting, no renaming (the Reserved Font Name stays with the unmodified fonts).

| Style | TTF SHA-256 | WOFF2 SHA-256 |
|---|---|---|
| Regular | `6a3412f058c7d8dfd9170c41e85ade48e5156ecb89356110ca57a0a27734af46` | `13b16cd770a73f60304510221c3e7186d396ba6ca5d64c52b5c6fb983d0e900a` |
| Italic | `3362fc791b0652193328b862c1c5f23a789bc7288b1617fa63302f88689a2a34` | `ee9d5440c380188b64e98ebbfe6b6aa45f3299573e39f86f97456290320772b8` |
| Medium | `a9b4c49bb299e05b5f6c481e7fb5e78943d2793249a0c8874ab574a2d1ea6755` | `0498bcb48294756b5ac9062290e1639e907b1ec69b5dc2e8cfdec3fab58e0bc8` |
| SemiBold | `d3c38e55c78f5b0f28009fddba4834ec503278936a5986032424c9bd2d23aa46` | `5148e1fccb46851e8a7dcc489ff7d3d5e54717ee72e2865c2fa225e3fc4744e8` |
| Bold | `ac27abd6450a64dd94467580a02fe6235156d5b92f2926ebbc8e7489df64e0be` | `9f9e5597981645d576b209a25021c5221e8644a4580581f44e8b4ef954d95d03` |
| BoldItalic | `af4e05a761e98c1adf064c48a6352c9bec1a6ad70982cd2a544149323391f98e` | `ea6bad6fa3077ee1a65ba470d5c7bda931a52f91f1f5a26b800ccd5401462d3d` |

The `@font-face` rules, their fallback and how they load are in `app/src/index.css`.
