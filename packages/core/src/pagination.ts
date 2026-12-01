// Pagination, the same for every list the API gives (ADR 0008): ask for a page by offset and limit; get its items,
// the total number of matching items, and the page asked for.

export interface PaginationParams {
  /** How many matching items to skip (0 when omitted). */
  offset?: number
  /** How many items to return (50 when omitted, at most 200). */
  limit?: number
}

export interface PaginatedResponse<T> {
  items: T[]
  /** How many items match in all, before pagination. */
  total: number
  offset: number
  limit: number
}

/** The API's page size when none is asked for, and the largest it accepts. */
export const DEFAULT_PAGE_SIZE = 50
export const MAX_PAGE_SIZE = 200

/**
 * Where to go when `page` is empty because its offset lies at or beyond the end (e.g. its last item was deleted):
 * the start of the last page. Null when the page is fine where it is (it has items, or there are none at all).
 */
export function offsetOfLastPage(page: PaginatedResponse<unknown>): number | null {
  if (page.items.length > 0 || page.total === 0 || page.offset < page.total) return null
  return Math.floor((page.total - 1) / page.limit) * page.limit
}
