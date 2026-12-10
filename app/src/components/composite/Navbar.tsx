// The application's top bar: the whole width of the viewport, above the sidebar (which begins below it), kept at the
// top while the page scrolls beneath it. Two regions, with no line between them:
// - the application's: the brand on the left (the wordmark, or the γ alone when `compact`, the same size and on the
//   same baseline, so it does not move) and `actions` on its right; as wide as `appClassName` makes it (e.g. the
//   sidebar's width), so the context starts where the view's content does;
// - the context: the rest of the width, inside the view's own gutter (Page's), where the view says where it is and what
//   belongs with it (`contextRef` is where NavbarContext renders).
// On a narrow screen the regions take a row each: the brand and the actions, then the context below them. Its height
// is --navbar-height (index.css), which what sits below it (the sidebar, the panel) begins at.
// Dialogs (z-50) open above it.
//
// A surface of its own, raised above what scrolls beneath it: a solid ground and a soft shadow cast downwards, no rule.
import { cn } from 'cn'
import type { ReactNode, Ref } from 'react'

import { BrandSymbol, Wordmark } from '@/components/ui/wordmark'

interface NavbarProps {
  actions?: ReactNode
  compact?: boolean
  appClassName?: string
  contextRef?: Ref<HTMLDivElement>
}

export function Navbar({ actions, compact = false, appClassName, contextRef }: NavbarProps) {
  return (
    <header className="sticky top-0 z-40 flex h-(--navbar-height) items-center bg-navbar shadow-navbar max-md:flex-col max-md:items-stretch">
      <div className={cn('flex h-full shrink-0 items-center gap-2 max-md:h-16', appClassName)}>
        <div className="shrink-0 ps-4">
          {compact ? (
            // The wordmark's 32px box, the γ standing at its foot as it does in the wordmark (786 of 933.5 units).
            <span className="flex h-8 items-end">
              <BrandSymbol className="h-[calc(2rem*786/933.5)]" />
            </span>
          ) : (
            <Wordmark className="h-8" />
          )}
        </div>
        {/* 16px from the region's right edge to the icons, as the wordmark is 16px from its left. */}
        {actions && <div className="ms-auto flex shrink-0 items-center gap-2 pe-2">{actions}</div>}
      </div>
      <div ref={contextRef} className="flex h-full min-w-0 flex-1 items-center gap-4 px-4 max-md:pb-2 md:gap-6 md:px-12" />
    </header>
  )
}
