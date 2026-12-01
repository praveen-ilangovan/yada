import { describe, expect, it } from 'vitest'
import { offsetOfLastPage, type PaginatedResponse } from '../pagination.ts'

const page = (count: number, total: number, offset: number, limit = 10): PaginatedResponse<number> => ({
  items: Array.from({ length: count }, (_, index) => index),
  total,
  offset,
  limit,
})

describe('pagination', () => {
  it('stays on a page that has items, and on the first page of an empty list', () => {
    expect(offsetOfLastPage(page(3, 23, 20))).toBeNull()
    expect(offsetOfLastPage(page(0, 0, 0))).toBeNull()
  })

  it('moves an empty page beyond the end to the start of the last page', () => {
    expect(offsetOfLastPage(page(0, 20, 20))).toBe(10) // its last item was deleted: 20 left, pages of 10
    expect(offsetOfLastPage(page(0, 21, 30))).toBe(20)
    expect(offsetOfLastPage(page(0, 5, 10))).toBe(0)
  })
})
