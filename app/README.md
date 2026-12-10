# γada app

YADA's web app: React, TypeScript and Vite, styled with Tailwind CSS and shadcn/ui on Radix (ADR 0007). It uploads
documents and follows their processing, organises them in collections, searches both, and previews documents
(ADR 0006). Its styling is provisional until the visual design is decided.

- **Design values** (`src/index.css`): every colour, font, spacing unit, radius, shadow and layout dimension, in one
  `@theme` block. Components use them only through Tailwind utilities (`bg-background`, `max-w-page`, …), never
  hardcoded values. One theme.
- **UI primitives** (`src/components/ui/`): shadcn/ui components, copied in and owned. Add one only when it is
  needed: `pnpm dlx shadcn@4.23.1 add <component>` from `app/`. Then remove its `dark:` classes (one theme), and
  replace any arbitrary values or palette colours with tokens.
- **Components** (`src/components/`) follow the [frontend guidelines](../docs/design/frontend-guidelines.md): each has one
  responsibility and gets its data and callbacks through props. They never use the API client.
- **Data** (`src/data/`, `src/hooks/`): what the API holds is read through one TanStack Query cache, with the query
  keys and the invalidation policies in `src/data/`, and one hook per list or action in `src/hooks/` (ADR 0012). Lists
  are infinite over the API's pages (ADR 0008); one processing refresh, for the whole app, follows ingestion while
  anything is processing. Views are routes (TanStack Router, `src/router.ts`), and each view's search is in its URL.
- **`@yada/core`** ([`packages/core/`](../packages/core/README.md)) has the API client, the generated API types and
  the domain logic. Nothing about documents is decided here that core can decide.

The app belongs to the pnpm workspace at the repository root (one lockfile, `pnpm-lock.yaml`), with pnpm pinned to
11.29.0 in the root `package.json`. Run everything with `make app` from the root; on its own, the development server
proxies `/api` to the API at 127.0.0.1:8174.

```sh
pnpm install                     # at the root: install the workspace from pnpm-lock.yaml
pnpm --filter yada-app dev       # development server at http://localhost:5174/ (fixed port)
pnpm --filter yada-app build     # type-check and build to dist/
pnpm --filter yada-app lint      # oxlint; prints nothing when there is nothing to report
```

pnpm 12 needs a newer Corepack than 0.34; the pin stays on 11 until that is upgraded.

## Brand assets

The brand assets are copies of the locked assets in [`docs/design/brand/`](../docs/design/brand/README.md) (ADR 0005). Change them there and copy them here; never edit the copies.

| Here | Source |
|---|---|
| `src/assets/brand/yada-wordmark-black.svg`, `src/assets/brand/yada-symbol-black.svg` (their shapes only: painted with `--color-wordmark`) | `docs/design/brand/svg/` |
| `public/favicon.svg` | `docs/design/brand/icon/favicon.svg` |
| `public/favicon.ico` | `docs/design/brand/icon/favicon-light.ico` |
| `public/apple-touch-icon.png` | `docs/design/brand/icon/png/yada-icon-light-180.png` |
