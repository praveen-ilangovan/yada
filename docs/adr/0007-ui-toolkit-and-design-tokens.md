# ADR 0007: UI toolkit — Tailwind CSS, shadcn/ui on Radix, and central design tokens

**Date:** 2026-12-01
**Status:** accepted. Agreed by Praveen and Mike before the visual design begins.

## Context

The web app (ADR 0006) had a few plain CSS classes and no component library. Before the visual design, it needs a
UI toolkit. That toolkit must keep the visual identity under our control and make it possible to change the
identity from one place, without editing components.

## Decision

- **Tailwind CSS v4**, through `@tailwindcss/vite`. It is configured in CSS (`app/src/index.css`), with no
  configuration file and no PostCSS.
- **shadcn/ui on Radix.**
  - The shadcn CLI copies each component's source into `app/src/components/ui/`. We own that source and may edit
    it, and nothing there knows YADA's domain.
  - Radix provides the behaviour and accessibility; the styling is ours.
  - Components are added only when needed, with `pnpm dlx shadcn@<version> add <component>` from `app/`. The CLI is
    not a dependency.
  - Button is the first component.
- **Structure:**
  - `components/ui/` holds the shadcn primitives.
  - `components/` holds the app's components, which are built from `ui/` and the hooks.
  - Every React component stays in `app/`, and `packages/core` is unchanged.
  - The `@/` path alias for `src/` is set in `tsconfig.app.json` and `vite.config.ts`. The CLI reads it from
    `tsconfig.json`.
- **Design values in one place.** `app/src/index.css` defines every visual constant in one `@theme` block:
  colours, font families, the spacing unit, radii, shadows and layout dimensions, the wordmark's colour among them.
  - Components use these values only through the utilities generated from them, such as `bg-background`,
    `text-muted-foreground`, `rounded-md`, `p-4` and `max-w-page`. They contain no hardcoded colours and no
    arbitrary measurements.
  - Tailwind's default palette and shadows are cleared, so no other colours or shadows exist.
  - The type scale is Tailwind's, and can be overridden in the same block.
  - Colour tokens use shadcn/ui's names, so its components work unchanged.
- **One theme.** There is no light/dark switching, no detection of the system's appearance, and no theme logic.
  The `dark:` classes that shadcn components bring are removed when a component is added, rather than kept and
  disabled.
- **The wordmark follows the tokens.** The brand asset (ADR 0005) is unchanged and is used as a CSS mask
  (`mask-wordmark`, in `index.css`), painted with the `--color-wordmark` token. Its shape and proportions are the
  asset's: `--aspect-wordmark` is its viewBox ratio.
- **Provisional values.** The values are the monochrome grounds of the brand identity (ADR 0005): a white ground
  and black ink, with the other colours derived from them. They will be replaced when the visual design is decided.
- **Dependencies:**
  - `tailwindcss` and `@tailwindcss/vite`;
  - `class-variance-authority`, for component variants;
  - `cn`, shadcn's class-name merge, which the current shadcn components import (instead of `clsx` and
    `tailwind-merge`, with no local helper);
  - `radix-ui`;
  - `lucide-react`, for icons (added with DocumentUploader, the app's first reusable component).

  Animation utilities are deferred until they are needed.

## Consequences

- Changing the visual identity means editing `app/src/index.css` only.
- Bringing in a shadcn component means reviewing its classes: removing its `dark:` classes, and replacing arbitrary
  values and palette colours with tokens. For Button, `ring-[3px]` became `ring-3`, and `text-white` became
  `text-destructive-foreground`.
- The app keeps one wordmark file, the black one; only its shape is used. The white copy was removed.
- Supporting a second theme later means redefining the colour tokens under a selector. Components do not change.
