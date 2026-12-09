// Where a view is, as a quiet trail in the navbar's context (e.g. Library / Collections / all): each step before the
// last leads there, muted; the last, the view itself, is current, in the foreground, and gives way (truncates) first
// when the row is short. With `heading`, the current step is the view's title (its h1); its content may be more than a
// name (a collection's name with its rename).
import { Link } from '@tanstack/react-router'
import { cn } from 'cn'
import type { ReactNode } from 'react'

interface Step {
  label: string
  to: '/' | '/collections'
}

interface Props {
  /** The steps leading to the view, each to where it leads. */
  steps?: Step[]
  /** The view itself. */
  children: ReactNode
  heading?: boolean
}

export function Breadcrumb({ steps = [], children, heading = false }: Props) {
  const Current = heading ? 'h1' : 'div'
  return (
    <nav aria-label="Breadcrumb" className="min-w-0 flex-1">
      <ol className="flex min-w-0 items-center gap-x-1.5 font-display text-xl font-semibold text-muted-foreground">
        {steps.map((step) => (
          <li key={step.label} className="flex shrink-0 items-center gap-x-1.5">
            <Link
              to={step.to}
              className="rounded-sm transition-colors hover:text-foreground focus-visible:outline-1 focus-visible:outline-offset-2"
            >
              {step.label}
            </Link>
            <span aria-hidden className="text-muted-foreground/60">
              /
            </span>
          </li>
        ))}
        <li aria-current="page" className="flex min-w-0 flex-1 items-center">
          <Current className={cn('min-w-0 flex-1 text-foreground', heading && 'truncate')}>{children}</Current>
        </li>
      </ol>
    </nav>
  )
}
