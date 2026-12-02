// The view's top bar: full width of the view (beside the sidebar), kept at the top of the viewport while the page
// scrolls beneath it, with the wordmark on the left, inside the same gutter as the view's content (Page), so the two
// line up. Its 64px are all content (the
// border is extra), so the centred wordmark sits on whole pixels. Shared by every view. `start` goes before the
// wordmark (e.g. opening the sidebar on a narrow screen). Dialogs (z-50) open above it.
import type { ReactNode } from 'react'

import { Wordmark } from '@/components/ui/wordmark'

export function Navbar({ start }: { start?: ReactNode }) {
  return (
    <header className="sticky top-0 z-40 box-content h-16 border-b border-border bg-background">
      <div className="flex h-full items-center gap-2 px-4 md:px-12">
        {start}
        <Wordmark className="h-8" />
      </div>
    </header>
  )
}
