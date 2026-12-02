// A view's main content: centred at the page's width, with the page's gutter and its 48px above and below. Its
// sections are spaced by the view (`className`, e.g. `gap-12`). PageLoading stands in for it, empty, until the view's
// first reads are in, so nothing appears only to be replaced a moment later.
import { cn } from 'cn'
import type { ReactNode } from 'react'

export function Page({ className, children }: { className?: string; children: ReactNode }) {
  return <main className={cn('mx-auto flex w-full max-w-page flex-col px-4 py-12', className)}>{children}</main>
}

export function PageLoading() {
  return <main className="flex-1" aria-busy="true" />
}
