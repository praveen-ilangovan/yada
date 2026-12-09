// The way back out of a view, above its title: an arrow and where it leads (e.g. "Back to the Library").
import { Link } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'
import type { ReactNode } from 'react'

import { Button } from '@/components/ui/button'

/** A link without the button's padding, so its arrow lines up with the title below it. */
const STYLE = 'h-auto px-0 has-[>svg]:px-0'

interface Props {
  to: '/' | '/collections'
  children: ReactNode
}

export function BackLink({ to, children }: Props) {
  return (
    <Button asChild variant="link" className={STYLE}>
      <Link to={to}>
        <ArrowLeft aria-hidden />
        {children}
      </Link>
    </Button>
  )
}
