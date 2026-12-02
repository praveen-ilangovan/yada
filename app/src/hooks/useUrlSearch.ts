// A view's search by name, kept in its URL (`?q=`, typed by the route's validateSearch): what is searched for, and the
// field's text, applied once typing pauses (at once when cleared). The URL is replaced, not added to, so Back leaves
// the view rather than stepping through searches.
import { useNavigate, useSearch } from '@tanstack/react-router'

import { useDebouncedSearch, type DebouncedSearch } from '@/hooks/useDebouncedSearch'
import type { SearchParams } from '@/router'

export interface UrlSearch {
  /** The search in the URL, as typed. */
  q: string
  /** Whether there is one (not blank). */
  searching: boolean
  /** The name filter for the view's lists: the search, when there is one. */
  name: string | undefined
  /** The field's text, and changing it. */
  field: DebouncedSearch
}

export function useUrlSearch(): UrlSearch {
  const { q = '' }: SearchParams = useSearch({ strict: false })
  const navigate = useNavigate()
  const searching = q.trim() !== ''
  const field = useDebouncedSearch(q, (text) => {
    void navigate({ to: '.', search: text === '' ? {} : { q: text }, replace: true })
  })
  return { q, searching, name: searching ? q : undefined, field }
}
