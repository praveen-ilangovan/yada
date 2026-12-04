// Keeping the end of a conversation in view while it grows, the way a chat does: when `change` changes (something was
// added), the window scrolls to the end, but only if the reader was already there (within a short distance); a reader
// who has scrolled up to read is left where they are. `follow()` scrolls to the end now, and keeps following (after
// asking a question, say). The view is not moved when it first shows.
import { useCallback, useEffect, useLayoutEffect, useRef } from 'react'

/** How close to the end, in pixels, still counts as at the end. */
const NEAR = 64

function atEnd(): boolean {
  const page = globalThis.document.documentElement
  return globalThis.innerHeight + globalThis.scrollY >= page.scrollHeight - NEAR
}

function toEnd(): void {
  globalThis.scrollTo({ top: globalThis.document.documentElement.scrollHeight })
}

export function useFollowEnd(change: unknown): () => void {
  const following = useRef(false)
  const shown = useRef(false)

  useEffect(() => {
    const update = () => {
      following.current = atEnd()
    }
    globalThis.addEventListener('scroll', update, { passive: true })
    return () => globalThis.removeEventListener('scroll', update)
  }, [])

  useLayoutEffect(() => {
    if (!shown.current) {
      shown.current = true
      return
    }
    if (following.current) toEnd()
  }, [change])

  return useCallback(() => {
    following.current = true
    toEnd()
  }, [])
}
