// A search typed into a field and applied after a pause: the field shows what is typed at once, and `apply` (e.g.
// putting it in the URL) follows 300ms after the last keystroke, so a word is one search, not one per letter.
// Clearing applies at once. A search still waiting is dropped when `cancel` is called or the view goes away.
import { useEffect, useRef, useState } from 'react'

/** How long typing must pause before the search is applied, in milliseconds. */
export const SEARCH_DELAY = 300

export interface DebouncedSearch {
  /** What the field shows: what has been typed. */
  text: string
  /** The field changed: show it, and apply it after the pause (at once when cleared). */
  change: (text: string) => void
  /** Clear the field and the search at once, dropping any waiting search (e.g. its panel closes). */
  clear: () => void
  /** Whether what is typed is not yet the search applied. */
  pending: boolean
}

/** `applied` is the search in effect (e.g. from the URL); `apply` puts a new one in effect. */
export function useDebouncedSearch(applied: string, apply: (text: string) => void): DebouncedSearch {
  const [text, setText] = useState(applied)
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  const latest = useRef(apply)

  useEffect(() => {
    latest.current = apply
  })
  useEffect(() => () => clearTimeout(timer.current), []) // the view goes away: nothing more is applied

  const change = (next: string) => {
    setText(next)
    clearTimeout(timer.current)
    if (next === '') latest.current('')
    else timer.current = setTimeout(() => latest.current(next), SEARCH_DELAY)
  }

  return { text, change, clear: () => change(''), pending: text !== applied }
}
