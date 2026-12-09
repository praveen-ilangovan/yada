// Where the navbar's contextual region is, for NavbarContext to render into: provided by the shell, which owns both.
import { createContext } from 'react'

export const NavbarSlot = createContext<HTMLElement | null>(null)
