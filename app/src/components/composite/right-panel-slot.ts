// Where the shell's right-hand panel is, for RightPanel to render into beside the view: provided by the shell.
import { createContext } from 'react'

export const RightPanelSlot = createContext<HTMLElement | null>(null)
