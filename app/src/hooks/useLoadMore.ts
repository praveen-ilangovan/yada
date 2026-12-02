// Infinite scrolling: calls `loadMore` when the element it is given (a sentinel after a list) comes near the
// viewport, while `enabled`. Calls it again after each load while the sentinel stays near, so a short page fills the
// view. It knows nothing of what is loaded.
import { useEffect, useRef, useState } from 'react'

/** How near the viewport the sentinel must come, so the next page is usually there before it is reached. */
const AHEAD = '400px'

/** Returns a ref callback for the sentinel. */
export function useLoadMore(enabled: boolean, loadMore: () => void): (element: HTMLElement | null) => void {
  const [sentinel, setSentinel] = useState<HTMLElement | null>(null)
  const latest = useRef(loadMore)

  useEffect(() => {
    latest.current = loadMore
  })

  useEffect(() => {
    if (!sentinel || !enabled) return
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) latest.current()
      },
      { rootMargin: AHEAD },
    )
    observer.observe(sentinel)
    return () => observer.disconnect()
  }, [sentinel, enabled])

  return setSentinel
}
