// The way back out of a view, above its title: an arrow and where it leads (e.g. "Back to the Library"). With
// `preferHistory`, it goes back to wherever the view was opened from ("Back"), and leads to `to` only when the view
// was opened directly.
import { Link, useCanGoBack, useRouter } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'
import type { ReactNode } from 'react'

import { Button } from '@/components/ui/button'

/** A link without the button's padding, so its arrow lines up with the title below it. */
const STYLE = 'h-auto px-0 has-[>svg]:px-0'

interface Props {
  to: '/' | '/collections'
  children: ReactNode
  preferHistory?: boolean
}

export function BackLink({ to, children, preferHistory = false }: Props) {
  const router = useRouter()
  const canGoBack = useCanGoBack()
  if (preferHistory && canGoBack) {
    return (
      <Button type="button" variant="link" className={STYLE} onClick={() => router.history.back()}>
        <ArrowLeft aria-hidden />
        Back
      </Button>
    )
  }
  return (
    <Button asChild variant="link" className={STYLE}>
      <Link to={to}>
        <ArrowLeft aria-hidden />
        {children}
      </Link>
    </Button>
  )
}
