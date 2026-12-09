// A compact group of documents with one status (Processing, Failed): a heading that says how many there are and
// expands the group, collapsed until then. Given its title, count and contents; it knows nothing of what they are.
// Its page may control whether it is expanded (`open`, `onOpenChange`); otherwise it keeps that itself.
import { ChevronRight } from 'lucide-react'
import type { ReactNode } from 'react'

import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { HeadingCount } from '@/components/ui/heading-count'

interface Props {
  title: string
  count: number
  children: ReactNode
  open?: boolean
  onOpenChange?: (open: boolean) => void
}

export function DocumentGroup({ title, count, children, open, onOpenChange }: Props) {
  return (
    <Collapsible open={open} onOpenChange={onOpenChange}>
      <h3>
        {/* Keyboard focus is a thin outline around the heading, not a ring. */}
        <CollapsibleTrigger className="group flex items-center gap-1.5 rounded-sm font-display text-base font-bold focus-visible:outline-1 focus-visible:outline-offset-4">
          <ChevronRight
            aria-hidden
            className="size-4 transition-transform group-data-[state=open]:rotate-90 motion-reduce:transition-none"
          />
          <span>
            {title}
            <HeadingCount count={count} />
          </span>
        </CollapsibleTrigger>
      </h3>
      <CollapsibleContent>
        {/* 16px from the heading to its documents; the space after the group is the stack's (LibraryPage). */}
        <div className="pt-4">{children}</div>
      </CollapsibleContent>
    </Collapsible>
  )
}
