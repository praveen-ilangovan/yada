// The application's top bar: the whole width of the viewport, above the sidebar (which begins below it), kept at the
// top while the page scrolls beneath it. Two regions, with no line between them:
// - the application's: the brand on the left (the wordmark, or the γ alone when `compact`, the same size and on the
//   same baseline, so it does not move) and `actions` on its right; as wide as `appClassName` makes it (e.g. the
//   sidebar's width), so the context starts where the view's content does;
// - the context: the rest of the width, inside the view's own gutter (Page's), where the view says where it is and what
//   belongs with it (`contextRef` is where NavbarContext renders).
// On a narrow screen the regions share one row: the brand, the context, then the actions at the right edge.
// Dialogs (z-50) open above it.
//
// NavbarFade continues it below its lower edge, over the view only (not the sidebar): the navbar's background fading
// to transparent over 16px, so content scrolling up fades beneath the navbar rather than meeting a hard edge. It takes
// no room, and at rest covers only the view's top gutter.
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
    <header className="sticky top-0 z-40 flex h-16 items-center bg-background">
      <div className={cn('flex h-full shrink-0 items-center gap-2 max-md:contents', appClassName)}>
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
        {actions && <div className="ms-auto flex shrink-0 items-center gap-2 pe-2 max-md:order-last">{actions}</div>}
      </div>
      <div ref={contextRef} className="flex h-full min-w-0 flex-1 items-center gap-6 px-4 md:px-12" />
    </header>
  )
}

export function NavbarFade() {
  return (
    <div
      aria-hidden
      className="pointer-events-none sticky top-16 z-30 -mb-4 h-4 shrink-0 bg-linear-to-b from-background to-transparent"
    />
  )
}
