// Whether the screen is narrow, following it as it changes. Below Tailwind's `md` (useIsMobile), the sidebar slides
// over the view instead of sitting beside it; below `xl` (usePanelOverlays), the right-hand panel does too, as there is
// too little room for the view between the two. (shadcn/ui's hook, rewritten to subscribe to the media query directly.)
import { useSyncExternalStore } from 'react'

const MOBILE_BREAKPOINT = 768
const PANEL_BESIDE_BREAKPOINT = 1280

function useMaxWidth(width: number): boolean {
  const query = `(max-width: ${width - 1}px)`
  return useSyncExternalStore(
    (onChange) => {
      const list = window.matchMedia(query)
      list.addEventListener('change', onChange)
      return () => list.removeEventListener('change', onChange)
    },
    () => window.matchMedia(query).matches,
  )
}

export function useIsMobile(): boolean {
  return useMaxWidth(MOBILE_BREAKPOINT)
}

/** Whether the right-hand panel slides over the view (below `xl`) rather than sitting beside it. */
export function usePanelOverlays(): boolean {
  return useMaxWidth(PANEL_BESIDE_BREAKPOINT)
}
