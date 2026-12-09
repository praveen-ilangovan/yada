// A view's main content: the whole width beside the sidebar, inside the page's gutter (16px on a narrow screen, 48px
// from `md` up; the navbar's context keeps to the same gutter), with 24px above (the navbar already says where the view
// is) and 48px below. No width limit of its own: a view that needs one (a reading width) sets
// it. Its sections are spaced by the view (`className`, e.g. `gap-12`). PageLoading stands in for it, empty, until the view's
// first reads are in, so nothing appears only to be replaced a moment later.
import { cn } from 'cn'
import type { ReactNode } from 'react'

export function Page({ className, children }: { className?: string; children: ReactNode }) {
  return <main className={cn('flex w-full flex-col px-4 pt-6 pb-12 md:px-12', className)}>{children}</main>
}

export function PageLoading() {
  return <main className="flex-1" aria-busy="true" />
}
