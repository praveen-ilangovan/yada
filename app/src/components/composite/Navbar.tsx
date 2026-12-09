// The application's top bar: the whole width of the viewport, above the sidebar (which begins below it), kept at the
// top while the page scrolls beneath it, with the brand on the left, in line with the sidebar's icons: the wordmark, or
// (`compact`, while the sidebar is collapsed) the γ alone, the same size and on the same baseline as in the wordmark,
// so it does not move. Shared by every view. `start` goes before the brand (e.g. opening the sidebar on a narrow
// screen), `end` right after it (the sidebar's actions while it is expanded); `className` shapes the row they share
// (e.g. its width, to place `end`). Dialogs (z-50) open above it.
//
// NavbarFade continues it below its lower edge, over the view only (not the sidebar): the navbar's background fading
// to transparent over 16px, so content scrolling up fades beneath the navbar rather than meeting a hard edge. It takes
// no room, and at rest covers only the view's top gutter.
import { cn } from 'cn'
import type { ReactNode } from 'react'

import { BrandSymbol, Wordmark } from '@/components/ui/wordmark'

interface NavbarProps {
  start?: ReactNode
  end?: ReactNode
  compact?: boolean
  className?: string
}

export function Navbar({ start, end, compact = false, className }: NavbarProps) {
  return (
    <header className="sticky top-0 z-40 h-16 bg-background">
      <div className={cn('flex h-full items-center gap-2 px-4', className)}>
        {start}
        {compact ? (
          // The wordmark's 32px box, the γ standing at its foot as it does in the wordmark (786 of 933.5 units).
          <span className="flex h-8 items-end">
            <BrandSymbol className="h-[calc(2rem*786/933.5)]" />
          </span>
        ) : (
          <Wordmark className="h-8" />
        )}
        {end}
      </div>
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
