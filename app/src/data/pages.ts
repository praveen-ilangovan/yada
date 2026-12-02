// Infinite lists over the API's offset pages (ADR 0008): where the next page starts, the loaded pages as one list, and
// what a view needs to know of such a list (its state), the same for every list.
import { errorMessage, type PaginatedResponse } from '@yada/core'
import type { InfiniteData, UseInfiniteQueryResult } from '@tanstack/react-query'

/** Where the page after `page` starts, or `undefined` when `page` is the last. */
export function nextOffset(page: PaginatedResponse<unknown>): number | undefined {
  const next = page.offset + page.limit
  return next < page.total ? next : undefined
}

/**
 * The loaded pages' items in order, each item once: an item inserted or removed between two pages' reads shifts the
 * offsets, so one may appear on both (refreshing reads every loaded page again, which brings back one that was
 * skipped).
 */
export function itemsOf<T extends { id: string }>(pages: PaginatedResponse<T>[]): T[] {
  const seen = new Set<string>()
  const items: T[] = []
  for (const item of pages.flatMap((page) => page.items)) {
    if (seen.has(item.id)) continue
    seen.add(item.id)
    items.push(item)
  }
  return items
}

/** An infinite list as a view sees it: what is loaded, how many there are, and loading more. */
export interface ListState<T> {
  /** The loaded items, in the list's order; null until the first page has loaded. */
  items: T[] | null
  /** How many there are in all (or match the list's filters): the API's total, not how many are loaded. */
  total: number
  /**
   * Whether more can be loaded now, and loading the next page: not while the list is being read (e.g. again, after a
   * change), since fetching the next page would cancel that; once it has been read, it is offered again, so a list
   * scrolled to its end in the meantime still loads more.
   */
  hasMore: boolean
  loadMore: () => void
  /** Whether the next page is being loaded. */
  loadingMore: boolean
  /** Whether what is shown is the previous list's, while this one (e.g. a new search) is first read. */
  outdated: boolean
  /** Why the list could not be read (the API may not be running). */
  loadError: string | null
}

/** The state of an infinite query over the API's pages. */
export function listState<T extends { id: string }>(
  query: UseInfiniteQueryResult<InfiniteData<PaginatedResponse<T>>>,
): ListState<T> {
  const pages = query.data?.pages
  return {
    items: pages ? itemsOf(pages) : null,
    total: pages?.[0]?.total ?? 0,
    hasMore: query.hasNextPage && !query.isFetching,
    loadMore: () => {
      if (!query.isFetching) void query.fetchNextPage()
    },
    loadingMore: query.isFetchingNextPage,
    outdated: query.isPlaceholderData,
    loadError: query.error ? errorMessage(query.error) : null,
  }
}
