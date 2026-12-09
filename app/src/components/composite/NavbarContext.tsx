// What the view shows in the navbar's contextual region (beside the application's own controls, above the view): where
// it is (a breadcrumb or its title) and, on the right, what belongs with it. The view renders it wherever it likes; it
// appears in the navbar (a portal), stays current as the view re-renders, and goes when the view does.
import { useContext, type ReactNode } from 'react'
import { createPortal } from 'react-dom'

import { NavbarSlot } from '@/components/composite/navbar-slot'

export function NavbarContext({ children }: { children: ReactNode }) {
  const slot = useContext(NavbarSlot)
  return slot ? createPortal(children, slot) : null
}
