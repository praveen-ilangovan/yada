// A page of the collections, and creating them. Read when the page is shown, after a creation and when asked to
// (`refresh`); never polled, as nothing changes them in the background.
import { createCollection, DEFAULT_PAGE_SIZE, listCollections, offsetOfLastPage, type Collection } from '@yada/core'
import { useCallback, useEffect, useState } from 'react'
import { client } from '../client.ts'

export interface CollectionsState {
  /** The current page's collections, newest first; null until the first page has loaded. */
  collections: Collection[] | null
  /** How many collections there are in all. */
  total: number
  offset: number
  limit: number
  /** Show the page starting at `offset`. */
  goTo: (offset: number) => void
  /** Read the current page again (e.g. after deleting a document changed the collections' counts). */
  refresh: () => void
  /** Why the collections could not be read (the API may not be running). */
  loadError: string | null
  /** Create an empty collection named `name`, then show the first page, where it is (newest first). */
  create: (name: string) => Promise<void>
}

export function useCollections(limit: number = DEFAULT_PAGE_SIZE): CollectionsState {
  const [offset, setOffset] = useState(0)
  const [reads, setReads] = useState(0) // bumped by refresh, to read the same page again
  const [collections, setCollections] = useState<Collection[] | null>(null)
  const [total, setTotal] = useState(0)
  const [loadError, setLoadError] = useState<string | null>(null)

  useEffect(() => {
    // A response for a page that is no longer the one asked for (or a read replaced by a later one) is ignored.
    let current = true
    listCollections(client, { offset, limit })
      .then((page) => {
        if (!current) return
        const last = offsetOfLastPage(page)
        if (last !== null) {
          setOffset(last)
          return
        }
        setCollections(page.items)
        setTotal(page.total)
        setLoadError(null)
      })
      .catch((error: unknown) => {
        if (current) setLoadError(error instanceof Error ? error.message : String(error))
      })
    return () => {
      current = false
    }
  }, [offset, limit, reads])

  const goTo = useCallback((next: number) => setOffset(Math.max(0, next)), [])
  const refresh = useCallback(() => setReads((count) => count + 1), [])

  const create = useCallback(
    async (name: string) => {
      await createCollection(client, name)
      setOffset(0)
      refresh()
    },
    [refresh],
  )

  return { collections, total, offset, limit, goTo, refresh, loadError, create }
}
