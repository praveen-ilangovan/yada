// Infinite lists over the API's offset pages (ADR 0008): where the next page starts, and the loaded pages as one list.
import type { PaginatedResponse } from '@yada/core'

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
