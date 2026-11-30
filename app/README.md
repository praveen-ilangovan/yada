# γada app

A minimal React + TypeScript + Vite scaffold: the starting point for exploring YADA's interface design. It shows the locked wordmark on a white or black ground, following the system's light or dark setting. There is no backend integration and no application functionality yet.

The package manager is pnpm, pinned to 11.29.0 in `package.json` (`packageManager`). With Corepack enabled (`corepack enable`), `pnpm` in this folder runs that version.

```sh
pnpm install     # install from pnpm-lock.yaml
pnpm dev         # development server at http://localhost:5174/ (fixed port)
pnpm build       # type-check and build to dist/
pnpm lint        # oxlint; prints nothing when there is nothing to report
```

pnpm 12 needs a newer Corepack than 0.34; the pin stays on 11 until that is upgraded.

## Brand assets

The brand assets are copies of the locked assets in [`docs/design/brand/`](../docs/design/brand/README.md) (ADR 0005). Change them there and copy them here; never edit the copies.

| Here | Source |
|---|---|
| `src/assets/brand/yada-wordmark-{black,white}.svg` | `docs/design/brand/svg/` |
| `public/favicon.svg` | `docs/design/brand/icon/favicon.svg` |
| `public/favicon.ico` | `docs/design/brand/icon/favicon-light.ico` |
| `public/apple-touch-icon.png` | `docs/design/brand/icon/png/yada-icon-light-180.png` |
